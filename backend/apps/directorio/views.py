"""Directorio de contactos.

- /api/directory/…        usuarias aprobadas: buscar, enviar, recomendar y gestionar lo propio.
- /api/admin/directory/…  equipo (admin y madrinas con el módulo «directorio»).
"""

import re

from django.db import IntegrityError, transaction
from django.db.models import Count, Exists, OuterRef, Q, Value
from django.utils import timezone
from rest_framework import mixins, permissions, serializers, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import NotFound
from rest_framework.response import Response
from rest_framework.throttling import UserRateThrottle
from rest_framework.views import APIView

from apps.alimentacion.text import normalize_text
from apps.core.models import log_activity
from apps.core.public_window import MemberOrPublicRead

from .models import Contact, ContactCategory, Recommendation, SearchMiss
from .phone import normalize_phone
from .serializers import BulkItemSerializer, CategorySerializer, ContactSerializer, team_can
from .services import DirectorioAdminPermission, DirectorioModuleLive

MAX_PENDING = 10
ORDERINGS = {"recomendados": ("-recommendations_count", "name", "id"), "nombre": ("name", "id"), "reciente": ("-created_at", "-id")}


class ContactThrottle(UserRateThrottle):
    scope = "directory_post"


def annotated(queryset, user):
    return queryset.select_related("category", "added_by").annotate(
        recommendations_count=Count("recommendations", distinct=True),
        recommended_by_me=Exists(Recommendation.objects.filter(contact=OuterRef("pk"), user=user)) if user.is_authenticated else Value(False),
    )


def search(queryset, params):
    """Cada palabra debe aparecer (sin tildes, en cualquier parte: «domicil» encuentra «domiciliario»);
    si lo escrito parece un número, también se busca por teléfono."""
    for word in normalize_text(params.get("q")).split()[:6]:
        digits = re.sub(r"\D", "", word)
        match = Q(search_text__contains=word)
        if len(digits) >= 3 and len(digits) == len(word.replace("+", "")):
            match |= Q(phone_digits__contains=digits)
        queryset = queryset.filter(match)
    if params.get("category"):
        queryset = queryset.filter(category__slug=params["category"])
    if params.get("city"):
        queryset = queryset.filter(city__iexact=params["city"])
    return queryset


def published(queryset):
    return queryset.filter(status=Contact.Status.PUBLISHED)


class FacetsView(APIView):
    """Categorías (con cuántos contactos tiene cada una para la búsqueda actual) y ciudades."""

    permission_classes = [MemberOrPublicRead, DirectorioModuleLive]

    def get(self, request):
        base = published(Contact.objects.all())
        params = request.query_params
        counted = search(base, {"q": params.get("q"), "city": params.get("city")})
        counts = dict(counted.values_list("category_id").annotate(total=Count("id")).order_by())
        categories = [
            {"id": c.id, "name": c.name, "slug": c.slug, "contacts_count": counts.get(c.id, 0)}
            for c in ContactCategory.objects.filter(is_active=True)
        ]
        cities = (
            base.exclude(city="").values_list("city", flat=True).distinct().order_by("city")
        )
        seen, unique = set(), []
        for city in cities:
            if city.lower() not in seen:
                seen.add(city.lower())
                unique.append(city)
        return Response({"categories": categories, "cities": unique, "total": sum(counts.values())})


class ContactViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, mixins.CreateModelMixin, mixins.UpdateModelMixin, mixins.DestroyModelMixin, viewsets.GenericViewSet):
    permission_classes = [MemberOrPublicRead, DirectorioModuleLive]
    serializer_class = ContactSerializer
    filter_backends = []
    http_method_names = ["get", "post", "patch", "delete", "head", "options"]

    def get_throttles(self):
        return [ContactThrottle()] if self.action == "create" and not team_can(self.request.user, "add") else []

    def get_queryset(self):
        user = self.request.user
        queryset = annotated(Contact.objects.all(), user)
        if self.action == "list":
            ordering = ORDERINGS.get(self.request.query_params.get("orden"), ORDERINGS["recomendados"])
            return search(published(queryset), self.request.query_params).order_by(*ordering)
        if self.action == "mine":
            return queryset.filter(added_by=user).order_by("-created_at")
        if self.action in ("update", "partial_update", "destroy"):
            return queryset.filter(added_by=user)
        if not user.is_authenticated:
            return published(queryset)
        return queryset.filter(Q(status=Contact.Status.PUBLISHED) | Q(added_by=user))

    def list(self, request, *args, **kwargs):
        response = super().list(request, *args, **kwargs)
        self._remember_miss(request, response.data.get("count", 1))
        return response

    @staticmethod
    def _remember_miss(request, count):
        """Lo buscado sin resultados se anota (sin quién ni números de teléfono) para saber qué falta."""
        term = " ".join(normalize_text(request.query_params.get("q")).split())[:60]
        digits = sum(ch.isdigit() for ch in term)
        if count == 0 and request.query_params.get("page") in (None, "", "1") and len(term) >= 3 and digits < 6:
            SearchMiss.objects.create(term=term)

    def perform_create(self, serializer):
        user = self.request.user
        direct = team_can(user, "add")
        if not direct and Contact.objects.filter(added_by=user, status=Contact.Status.PENDING).count() >= MAX_PENDING:
            raise serializers.ValidationError({"detail": "Ya tienes varios contactos por revisar. Espera la respuesta del equipo."})
        extra = {"status": Contact.Status.PUBLISHED, "reviewed_by": user, "reviewed_at": timezone.now()} if direct else {}
        try:
            with transaction.atomic():
                contact = serializer.save(added_by=user, **extra)
                if not direct:  # quien lo envía lo recomienda
                    Recommendation.objects.create(contact=contact, user=user)
        except IntegrityError as error:  # otra persona envió el mismo número al mismo tiempo
            raise serializers.ValidationError({"phone": "Ese número acaba de ser enviado."}) from error

    def perform_update(self, serializer):
        extra = {}
        # Cambiar algo de un contacto ya revisado lo devuelve a revisión (salvo al equipo).
        if not team_can(self.request.user, "approve"):
            extra = {"status": Contact.Status.PENDING, "review_note": "", "reviewed_by": None, "reviewed_at": None}
        serializer.save(**extra)

    @action(detail=False, methods=["get"])
    def mine(self, request):
        page = self.paginate_queryset(self.get_queryset())
        return self.get_paginated_response(self.get_serializer(page, many=True).data)

    @action(detail=True, methods=["post", "delete"])
    def recommend(self, request, pk=None):
        contact = self.get_object()
        if contact.status != Contact.Status.PUBLISHED:
            raise NotFound()
        if request.method == "POST":
            Recommendation.objects.get_or_create(contact=contact, user=request.user)
        else:
            Recommendation.objects.filter(contact=contact, user=request.user).delete()
        return Response(self.get_serializer(self.get_queryset().get(pk=contact.pk)).data)


class AdminCategoryViewSet(viewsets.ModelViewSet):
    permission_classes = [DirectorioAdminPermission]
    serializer_class = CategorySerializer
    pagination_class = None
    filter_backends = []
    queryset = ContactCategory.objects.annotate(contacts_count=Count("contacts", distinct=True))

    def perform_destroy(self, instance):
        if instance.contacts.exists():
            raise serializers.ValidationError({"detail": "Tiene contactos: desactívala en vez de eliminarla."})
        instance.delete()


class AdminContactViewSet(viewsets.ModelViewSet):
    """Todos los contactos, con revisión. Crear es publicar directo."""

    permission_classes = [DirectorioAdminPermission]
    serializer_class = ContactSerializer
    filter_backends = []
    http_method_names = ["get", "post", "patch", "delete", "head", "options"]

    def get_queryset(self):
        queryset = search(annotated(Contact.objects.all(), self.request.user), self.request.query_params)
        if self.request.query_params.get("status"):
            queryset = queryset.filter(status=self.request.query_params["status"])
        return queryset.order_by("-created_at", "-id")

    def perform_create(self, serializer):
        contact = serializer.save(added_by=self.request.user, status=Contact.Status.PUBLISHED, reviewed_by=self.request.user, reviewed_at=timezone.now())
        log_activity(self.request.user, "directory_created", f"{self.request.user.email} agregó a «{contact.name}» al directorio.", target=contact)

    def perform_destroy(self, instance):
        log_activity(self.request.user, "directory_deleted", f"{self.request.user.email} eliminó a «{instance.name}» del directorio.")
        instance.delete()

    def _review(self, request, new_status, note=""):
        contact = self.get_object()
        contact.status, contact.review_note = new_status, note
        contact.reviewed_by, contact.reviewed_at = request.user, timezone.now()
        contact.save(update_fields=["status", "review_note", "reviewed_by", "reviewed_at", "updated_at"])
        verb = "aprobó" if new_status == Contact.Status.PUBLISHED else "rechazó"
        log_activity(request.user, f"directory_{new_status}", f"{request.user.email} {verb} a «{contact.name}» en el directorio.", target=contact)
        return Response(self.get_serializer(self.get_queryset().get(pk=contact.pk)).data)

    @action(detail=True, methods=["post"])
    def approve(self, request, pk=None):
        try:
            return self._review(request, Contact.Status.PUBLISHED)
        except IntegrityError:
            return Response({"detail": "Ese número ya está en el directorio."}, status=status.HTTP_400_BAD_REQUEST)

    @action(detail=True, methods=["post"])
    def reject(self, request, pk=None):
        note = str(request.data.get("note") or "").strip()
        if not note:
            return Response({"note": "Explica por qué se rechaza: quien lo envió lo verá."}, status=status.HTTP_400_BAD_REQUEST)
        return self._review(request, Contact.Status.REJECTED, note[:200])

    @action(detail=False, methods=["get"])
    def summary(self, request):
        counts = dict(Contact.objects.values_list("status").annotate(total=Count("id")))
        return Response({key: counts.get(key, 0) for key in Contact.Status.values})

    @action(detail=False, methods=["post"])
    def bulk(self, request):
        """Carga una lista (de un chat de WhatsApp, por ejemplo): {category, city?, contacts: [{name, phone, service?}]}.
        Lo que ya está o no parece un número no se carga y se devuelve explicado."""
        category = ContactCategory.objects.filter(pk=request.data.get("category"), is_active=True).first()
        if category is None:
            return Response({"category": "Elige una categoría."}, status=status.HTTP_400_BAD_REQUEST)
        items = BulkItemSerializer(data=request.data.get("contacts") or [], many=True)
        items.is_valid(raise_exception=True)
        if not items.validated_data or len(items.validated_data) > 200:
            return Response({"contacts": "Envía entre 1 y 200 contactos."}, status=status.HTTP_400_BAD_REQUEST)
        city = str(request.data.get("city") or "").strip()[:100]
        created, skipped = 0, []
        for item in items.validated_data:
            try:
                pretty, digits = normalize_phone(item["phone"])
            except serializers.ValidationError as error:
                skipped.append({"name": item["name"], "reason": str(error.detail[0])})
                continue
            if Contact.objects.exclude(status=Contact.Status.REJECTED).filter(phone_digits=digits).exists():
                skipped.append({"name": item["name"], "reason": "Ya está en el directorio."})
                continue
            try:
                with transaction.atomic():
                    Contact.objects.create(
                        name=" ".join(item["name"].split()), phone=pretty, phone_digits=digits, category=category, service=item["service"],
                        city=city, status=Contact.Status.PUBLISHED, added_by=request.user, reviewed_by=request.user, reviewed_at=timezone.now(),
                    )
                created += 1
            except IntegrityError:
                skipped.append({"name": item["name"], "reason": "Ya está en el directorio."})
        log_activity(request.user, "directory_bulk", f"{request.user.email} cargó {created} contactos al directorio.")
        return Response({"created": created, "skipped": skipped}, status=status.HTTP_201_CREATED)
