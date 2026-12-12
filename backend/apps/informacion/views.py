"""Información de interés.

- /api/info/…        usuarias aprobadas: leer lo publicado, enviar y gestionar lo propio.
- /api/admin/info/…  equipo (admin y madrinas con el módulo «informacion»).
"""

from django.db.models import Count, Q
from django.utils import timezone
from rest_framework import mixins, permissions, serializers, status, viewsets
from rest_framework.decorators import action
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.response import Response
from rest_framework.throttling import UserRateThrottle

from apps.core.public_window import MemberOrPublicRead
from apps.core.models import log_activity

from .models import InfoCategory, InfoPost
from .serializers import CategorySerializer, PostSerializer, team_can
from .services import InformacionAdminPermission, InformacionModuleLive

MAX_PENDING = 5


class PostThrottle(UserRateThrottle):
    scope = "info_post"


def with_relations(queryset):
    return queryset.select_related("category", "author").prefetch_related("images")


def visible_now(queryset):
    """Lo que ve la tribu: publicado y sin vencer."""
    today = timezone.localdate()
    return queryset.filter(status=InfoPost.Status.PUBLISHED).filter(Q(expires_on__isnull=True) | Q(expires_on__gte=today))


def search(queryset, params):
    if params.get("category"):
        queryset = queryset.filter(category__slug=params["category"])
    for word in (params.get("q") or "").split()[:5]:
        queryset = queryset.filter(Q(title__icontains=word) | Q(description__icontains=word) | Q(location__icontains=word))
    return queryset


class CategoryViewSet(mixins.ListModelMixin, viewsets.GenericViewSet):
    """Categorías con cuántas publicaciones vigentes tiene cada una."""

    permission_classes = [MemberOrPublicRead, InformacionModuleLive]
    serializer_class = CategorySerializer
    pagination_class = None
    filter_backends = []

    def get_queryset(self):
        today = timezone.localdate()
        live = Q(posts__status=InfoPost.Status.PUBLISHED) & (Q(posts__expires_on__isnull=True) | Q(posts__expires_on__gte=today))
        return InfoCategory.objects.filter(is_active=True).annotate(posts_count=Count("posts", filter=live, distinct=True))


class PostViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, mixins.CreateModelMixin, mixins.UpdateModelMixin, mixins.DestroyModelMixin, viewsets.GenericViewSet):
    permission_classes = [MemberOrPublicRead, InformacionModuleLive]
    serializer_class = PostSerializer
    parser_classes = [MultiPartParser, FormParser, JSONParser]
    filter_backends = []
    http_method_names = ["get", "post", "patch", "delete", "head", "options"]

    def get_throttles(self):
        return [PostThrottle()] if self.action == "create" and not team_can(self.request.user, "add") else []

    def get_queryset(self):
        user = self.request.user
        queryset = with_relations(InfoPost.objects.all())
        if self.action == "list":
            return search(visible_now(queryset), self.request.query_params)
        if self.action == "mine":
            return queryset.filter(author=user)
        # Detalle: lo publicado y vigente, y siempre lo propio.
        if not user.is_authenticated:
            return visible_now(queryset)
        return queryset.filter(Q(pk__in=visible_now(InfoPost.objects.all()).values("pk")) | Q(author=user))

    def get_object(self):
        post = super().get_object()
        if self.action in ("update", "partial_update", "destroy") and post.author_id != self.request.user.id:
            raise serializers.ValidationError({"detail": "Solo puedes cambiar tus propias publicaciones."})
        return post

    def perform_create(self, serializer):
        user = self.request.user
        direct = team_can(user, "add")
        if not direct and InfoPost.objects.filter(author=user, status=InfoPost.Status.PENDING).count() >= MAX_PENDING:
            raise serializers.ValidationError({"detail": "Ya tienes varias publicaciones por revisar. Espera la respuesta del equipo."})
        extra = {"status": InfoPost.Status.PUBLISHED, "reviewed_by": user, "reviewed_at": timezone.now()} if direct else {}
        serializer.save(author=user, **extra)

    def perform_update(self, serializer):
        user = self.request.user
        extra = {}
        # Cambiar algo de una publicación ya revisada la devuelve a revisión (salvo al equipo).
        if not team_can(user, "approve"):
            extra = {"status": InfoPost.Status.PENDING, "review_note": "", "reviewed_by": None, "reviewed_at": None}
        serializer.save(**extra)

    @action(detail=False, methods=["get"])
    def mine(self, request):
        page = self.paginate_queryset(self.get_queryset())
        return self.get_paginated_response(self.get_serializer(page, many=True).data)


class AdminCategoryViewSet(viewsets.ModelViewSet):
    permission_classes = [InformacionAdminPermission]
    serializer_class = CategorySerializer
    pagination_class = None
    filter_backends = []
    queryset = InfoCategory.objects.annotate(posts_count=Count("posts", distinct=True))

    def get_permissions(self):
        return super().get_permissions()

    def perform_destroy(self, instance):
        if instance.posts.exists():
            raise serializers.ValidationError({"detail": "Tiene publicaciones: desactívala en vez de eliminarla."})
        instance.delete()


class AdminPostViewSet(viewsets.ModelViewSet):
    """Todas las publicaciones, con revisión. Crear es publicar directo."""

    permission_classes = [InformacionAdminPermission]
    serializer_class = PostSerializer
    parser_classes = [MultiPartParser, FormParser, JSONParser]
    filter_backends = []
    http_method_names = ["get", "post", "patch", "delete", "head", "options"]

    def get_queryset(self):
        queryset = search(with_relations(InfoPost.objects.all()), self.request.query_params)
        if self.request.query_params.get("status"):
            queryset = queryset.filter(status=self.request.query_params["status"])
        return queryset

    def perform_create(self, serializer):
        post = serializer.save(author=self.request.user, status=InfoPost.Status.PUBLISHED, reviewed_by=self.request.user, reviewed_at=timezone.now())
        log_activity(self.request.user, "info_created", f"{self.request.user.email} publicó «{post.title}» en Información de interés.", target=post)

    def perform_destroy(self, instance):
        log_activity(self.request.user, "info_deleted", f"{self.request.user.email} eliminó «{instance.title}» de Información de interés.")
        instance.delete()

    def _review(self, request, new_status, note=""):
        post = self.get_object()
        post.status, post.review_note = new_status, note
        post.reviewed_by, post.reviewed_at = request.user, timezone.now()
        post.save(update_fields=["status", "review_note", "reviewed_by", "reviewed_at", "updated_at"])
        verb = "aprobó" if new_status == InfoPost.Status.PUBLISHED else "rechazó"
        log_activity(request.user, f"info_{new_status}", f"{request.user.email} {verb} «{post.title}» en Información de interés.", target=post)
        return Response(self.get_serializer(post).data)

    @action(detail=True, methods=["post"])
    def approve(self, request, pk=None):
        return self._review(request, InfoPost.Status.PUBLISHED)

    @action(detail=True, methods=["post"])
    def reject(self, request, pk=None):
        note = str(request.data.get("note") or "").strip()
        if not note:
            return Response({"note": "Explica por qué se rechaza: la autora lo verá."}, status=status.HTTP_400_BAD_REQUEST)
        return self._review(request, InfoPost.Status.REJECTED, note[:200])

    @action(detail=False, methods=["get"])
    def summary(self, request):
        counts = dict(InfoPost.objects.values_list("status").annotate(total=Count("id")))
        return Response({status_key: counts.get(status_key, 0) for status_key in InfoPost.Status.values})
