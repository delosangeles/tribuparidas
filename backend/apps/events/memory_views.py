"""«Recuerdos»: eventos ya realizados con su reseña y galería. Lo público es de
lectura; las usuarias con sesión envían su reseña y fotos, que el equipo (o la
madrina del evento) aprueba antes de publicarse."""

from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction
from django.db.models import Count, Prefetch, Q
from django.db.models.functions import Coalesce
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import permissions, serializers, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import NotAuthenticated, NotFound, PermissionDenied
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.access.services import module_permission

from .models import Event, EventLike, EventMemory, EventPhoto
from .photos import clean_photo
from .public_views import WriteThrottleMixin, can_preview
from .services import is_events_module_live
from .views import scope_to_events

MAX_PHOTOS_PER_MEMORY = 6
MAX_PENDING_PER_PERSON = 3

Status = EventMemory.Status


def public_photos():
    """Del equipo, o de una reseña ya aprobada."""
    return Q(memory__isnull=True) | Q(memory__status=Status.APPROVED)


def photo_payload(photo, request):
    return {"id": photo.id, "url": request.build_absolute_uri(photo.image.url), "caption": photo.caption}


def author_name(user):
    """En público solo nombre e inicial del apellido."""
    first = (user.first_name or "").strip() or "Una mamá de la tribu"
    last = (user.last_name or "").strip()
    return f"{first} {last[0]}." if last else first


def is_tribe_member(user):
    """Quién ve lo privado: la misma regla que las noticias privadas (usuaria
    aprobada con cuenta de la página; ni visitantes ni cuentas solo portal)."""
    if not user.is_authenticated:
        return False
    return user.is_staff or (user.is_approved and user.account_type != "portal")


def can_see_private(user, event):
    return event.memories_visibility == Event.Visibility.PUBLIC or is_tribe_member(user) or can_preview(user, event)


def published_events():
    """Marcados para «Recuerdos» y ya realizados."""
    return Event.objects.annotate(final_day=Coalesce("ends_on", "starts_on")).filter(show_memories=True, final_day__lte=timezone.localdate())


class EventMemoriesListView(APIView):
    """GET /api/events/memories/"""

    permission_classes = [permissions.AllowAny]

    def get(self, request):
        live = is_events_module_live()
        events = published_events().prefetch_related(
            Prefetch("photos", queryset=EventPhoto.objects.filter(public_photos()).order_by("memory_id", "id"), to_attr="visible")
        )
        events = [event for event in events if can_see_private(request.user, event)]
        if not live:
            events = [event for event in events if can_preview(request.user, event)]
            if not events:
                raise NotFound("Esta sección todavía no está disponible.")
        rows = []
        likes = dict(EventLike.objects.filter(event__in=[e.id for e in events]).values_list("event_id").annotate(total=Count("id")).order_by())
        for event in events:
            team = [p for p in event.visible if p.memory_id is None]
            cover = (team or event.visible or [None])[0]
            rows.append({
                "name": event.name, "slug": event.slug, "starts_on": event.starts_on, "ends_on": event.ends_on,
                "location": event.location, "photos_count": len(event.visible),
                "likes_count": likes.get(event.id, 0), "visibility": event.memories_visibility,
                "cover": request.build_absolute_uri(cover.image.url) if cover else None,
            })
        return Response({"events": rows, "preview": not live})


def visible_memory_event(request, slug):
    """El evento si quien pregunta puede ver su recuerdo; si no, 404 o 403."""
    event = get_object_or_404(Event, slug=slug)
    preview = can_preview(request.user, event)
    published = event.show_memories and event.has_happened
    if not preview and not (published and is_events_module_live()):
        raise NotFound("Esta página todavía no está disponible.")
    if not can_see_private(request.user, event):
        raise PermissionDenied("Este recuerdo es privado: solo lo ve la tribu. Inicia sesión con tu cuenta aprobada.")
    return event, published


class EventLikeView(APIView):
    """POST/DELETE /api/events/<slug>/like/ — «me gusta» al recuerdo."""

    permission_classes = [permissions.IsAuthenticated]

    def _respond(self, request, slug, like):
        event, _ = visible_memory_event(request, slug)
        if like:
            EventLike.objects.get_or_create(event=event, user=request.user)
        else:
            EventLike.objects.filter(event=event, user=request.user).delete()
        return Response({"likes_count": event.likes.count(), "liked": like})

    def post(self, request, slug):
        return self._respond(request, slug, True)

    def delete(self, request, slug):
        return self._respond(request, slug, False)


class EventMemoriesView(WriteThrottleMixin, APIView):
    """GET/POST /api/events/<slug>/memories/"""

    throttle_scope = "event_memory"
    parser_classes = [MultiPartParser, FormParser, JSONParser]

    def get(self, request, slug):
        event, published = visible_memory_event(request, slug)
        approved = event.memories.filter(status=Status.APPROVED).select_related("user").prefetch_related("photos")
        user = request.user if request.user.is_authenticated else None
        return Response({
            "event": {
                "name": event.name, "slug": event.slug, "starts_on": event.starts_on, "ends_on": event.ends_on,
                "location": event.location, "recap": event.recap, "visibility": event.memories_visibility,
            },
            "photos": [photo_payload(p, request) for p in event.photos.filter(memory__isnull=True)],
            "memories": [
                {
                    "id": m.id, "author": author_name(m.user), "text": m.text, "created_at": m.created_at,
                    "photos": [photo_payload(p, request) for p in m.photos.all()],
                }
                for m in approved
            ],
            "can_submit": bool(user) and event.has_happened,
            "my_pending": event.memories.filter(user=user, status=Status.PENDING).count() if user else 0,
            "max_photos": MAX_PHOTOS_PER_MEMORY,
            "likes_count": event.likes.count(),
            "liked": bool(user) and event.likes.filter(user=user).exists(),
            "preview": not (published and is_events_module_live()),
        })

    def post(self, request, slug):
        if not request.user.is_authenticated:
            raise NotAuthenticated("Inicia sesión para compartir tu recuerdo.")
        event, _ = visible_memory_event(request, slug)
        if not event.has_happened:
            raise serializers.ValidationError({"detail": "Este evento todavía no se ha realizado."})
        text = str(request.data.get("text", "")).strip()
        uploads = request.FILES.getlist("photos")
        if not text and not uploads:
            raise serializers.ValidationError({"detail": "Escribe tu reseña o agrega al menos una foto."})
        if len(text) > 2000:
            raise serializers.ValidationError({"text": "Máximo 2000 caracteres."})
        if len(uploads) > MAX_PHOTOS_PER_MEMORY:
            raise serializers.ValidationError({"photos": f"Máximo {MAX_PHOTOS_PER_MEMORY} fotos por envío."})
        try:
            photos = [clean_photo(upload) for upload in uploads]
        except DjangoValidationError as error:
            raise serializers.ValidationError({"photos": error.messages[0]}) from error
        with transaction.atomic():
            Event.objects.select_for_update().get(pk=event.pk)
            if event.memories.filter(user=request.user, status=Status.PENDING).count() >= MAX_PENDING_PER_PERSON:
                raise serializers.ValidationError({"detail": "Ya tienes envíos esperando revisión. Cuando los revisemos podrás mandar más."})
            memory = EventMemory.objects.create(event=event, user=request.user, text=text)
            for photo in photos:
                EventPhoto.objects.create(event=event, memory=memory, image=photo)
        return Response({"detail": "¡Gracias! Tu recuerdo se publicará cuando el equipo lo apruebe."}, status=status.HTTP_201_CREATED)


# ---------------------------------------------------------------------------
# Panel: galería del equipo y moderación
# ---------------------------------------------------------------------------

PhotosPermission = module_permission(
    "eventos", {"list": "view", "retrieve": "view", "create": "edit", "partial_update": "edit", "destroy": "edit"}
)
MemoriesPermission = module_permission(
    "eventos", {"list": "view", "retrieve": "view", "approve": "approve", "reject": "approve", "destroy": "delete"}
)


class AdminEventPhotoSerializer(serializers.ModelSerializer):
    image = serializers.FileField()

    class Meta:
        model = EventPhoto
        fields = ["id", "event", "image", "caption"]

    def validate_event(self, value):
        if self.instance and value != self.instance.event:
            raise serializers.ValidationError("No se puede mover una foto a otro evento.")
        if not scope_to_events(Event.objects.filter(pk=value.pk), self.context["request"].user, "id").exists():
            raise serializers.ValidationError("No tienes acceso a ese evento.")
        return value

    def validate_image(self, value):
        if self.instance:
            raise serializers.ValidationError("Para cambiar la foto, elimínala y sube otra.")
        try:
            return clean_photo(value)
        except DjangoValidationError as error:
            raise serializers.ValidationError(error.messages[0]) from error


class AdminEventPhotoViewSet(viewsets.ModelViewSet):
    """/api/admin/event-photos/?event=<id> — galería que publica el equipo."""

    permission_classes = [PhotosPermission]
    serializer_class = AdminEventPhotoSerializer
    parser_classes = [MultiPartParser, FormParser, JSONParser]
    pagination_class = None
    http_method_names = ["get", "post", "patch", "delete", "head", "options"]

    def get_queryset(self):
        queryset = scope_to_events(EventPhoto.objects.filter(memory__isnull=True), self.request.user, "event_id")
        event = self.request.query_params.get("event")
        return queryset.filter(event_id=event) if event else queryset


class AdminMemorySerializer(serializers.ModelSerializer):
    author = serializers.SerializerMethodField()
    photos = serializers.SerializerMethodField()

    class Meta:
        model = EventMemory
        fields = ["id", "event", "author", "text", "status", "photos", "created_at"]

    def get_author(self, obj):
        return obj.user.get_full_name().strip() or obj.user.email

    def get_photos(self, obj):
        return [photo_payload(p, self.context["request"]) for p in obj.photos.all()]


class AdminMemoryViewSet(
    viewsets.mixins.ListModelMixin, viewsets.mixins.RetrieveModelMixin, viewsets.mixins.DestroyModelMixin, viewsets.GenericViewSet
):
    """/api/admin/event-memories/?event=<id>&status= — reseñas enviadas por usuarias."""

    permission_classes = [MemoriesPermission]
    serializer_class = AdminMemorySerializer

    def get_queryset(self):
        queryset = scope_to_events(EventMemory.objects.select_related("user").prefetch_related("photos"), self.request.user, "event_id")
        for key, lookup in (("event", "event_id"), ("status", "status")):
            value = self.request.query_params.get(key)
            if value:
                queryset = queryset.filter(**{lookup: value})
        return queryset

    def _review(self, request, new_status):
        memory = self.get_object()
        memory.status = new_status
        memory.reviewed_by = request.user
        memory.reviewed_at = timezone.now()
        memory.save()
        return Response(self.get_serializer(memory).data)

    @action(detail=True, methods=["post"])
    def approve(self, request, pk=None):
        return self._review(request, Status.APPROVED)

    @action(detail=True, methods=["post"])
    def reject(self, request, pk=None):
        return self._review(request, Status.REJECTED)
