from datetime import timedelta

from django.db.models import Exists, OuterRef, Prefetch, Q
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import permissions, serializers, status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from apps.core.models import log_activity
from apps.events.models import EventParticipant
from apps.portal.models import BusinessOwner

MAX_IMAGES_PER_BUSINESS = 4

from .models import Business, BusinessImage
from .permissions import IsBusinessOwner
from .serializers import (
    AdminBusinessWriteSerializer,
    BusinessDetailSerializer,
    BusinessImageSerializer,
    BusinessListSerializer,
    BusinessWriteSerializer,
)


class BusinessPublicViewSet(viewsets.ReadOnlyModelViewSet):
    """GET /api/businesses/ y /api/businesses/{slug}/ — solo negocios aprobados.
    Lectura abierta: cualquier visitante ve el detalle completo, contacto incluido."""

    permission_classes = [permissions.AllowAny]
    lookup_field = "slug"
    filterset_fields = ["category__slug", "city", "department"]
    search_fields = ["name", "description", "city"]
    ordering_fields = ["average_rating", "created_at", "name"]

    def get_queryset(self):
        return (
            Business.objects.filter(status=Business.Status.APPROVED)
            .select_related("category", "benefit")
            .prefetch_related("images")
        )

    def get_serializer_class(self):
        if self.action == "list":
            return BusinessListSerializer
        return BusinessDetailSerializer


class MyBusinessViewSet(viewsets.ModelViewSet):
    """/api/my/businesses/ — CRUD de los emprendimientos del usuario autenticado."""

    permission_classes = [permissions.IsAuthenticated, IsBusinessOwner]
    ordering_fields = ["created_at", "name"]

    def get_queryset(self):
        return (
            Business.objects.filter(owner=self.request.user)
            .select_related("category")
            .prefetch_related("images")
        )

    def get_serializer_class(self):
        if self.action in ("create", "update", "partial_update"):
            return BusinessWriteSerializer
        return BusinessDetailSerializer

    def perform_create(self, serializer):
        serializer.save(owner=self.request.user, status=Business.Status.PENDING)


class MyBusinessImageViewSet(viewsets.ModelViewSet):
    """/api/my/businesses/{business_id}/images/ — galería del emprendimiento propio."""

    serializer_class = BusinessImageSerializer
    permission_classes = [permissions.IsAuthenticated]
    http_method_names = ["get", "post", "delete", "patch", "head", "options"]

    def get_business(self):
        return get_object_or_404(Business, pk=self.kwargs["business_pk"], owner=self.request.user)

    def get_queryset(self):
        return BusinessImage.objects.filter(business=self.get_business())

    def perform_create(self, serializer):
        business = self.get_business()
        if business.images.count() >= MAX_IMAGES_PER_BUSINESS:
            raise serializers.ValidationError(
                {"image": f"Máximo {MAX_IMAGES_PER_BUSINESS} imágenes por emprendimiento."}
            )
        serializer.save(business=business)


# La etiqueta del evento se sigue mostrando unos días después de terminado.
EVENT_TAG_DAYS_AFTER = 30


class AdminBusinessRowSerializer(BusinessDetailSerializer):
    """Fila del listado admin: agrega si tiene dueña y en qué eventos recientes participa."""

    has_owner = serializers.BooleanField(read_only=True)
    events = serializers.SerializerMethodField()

    class Meta(BusinessDetailSerializer.Meta):
        fields = BusinessDetailSerializer.Meta.fields + ["has_owner", "events"]

    def get_events(self, obj):
        seen = {}
        for participation in getattr(obj, "recent_participations", []):
            seen[participation.event_id] = {"id": participation.event_id, "label": participation.event.label, "name": participation.event.name}
        return list(seen.values())


class AdminBusinessViewSet(viewsets.ModelViewSet):
    """/api/admin/businesses/ — moderación, alta directa y edición de cualquier emprendimiento."""

    permission_classes = [permissions.IsAdminUser]
    filterset_fields = ["status", "category__slug", "city"]
    search_fields = ["name", "owner__email", "city"]
    ordering_fields = ["created_at", "name", "status"]
    queryset = Business.objects.all().select_related("category", "owner")
    http_method_names = ["get", "post", "patch", "delete", "head", "options"]

    def get_queryset(self):
        # has_owner: tiene al menos una dueña en el portal (rol owner).
        # Filtros extra: ?has_owner=true|false y ?event=<id> (participa en ese evento).
        qs = super().get_queryset().annotate(
            has_owner=Exists(BusinessOwner.objects.filter(business=OuterRef("pk"), role=BusinessOwner.Role.OWNER))
        )
        has_owner = self.request.query_params.get("has_owner")
        if has_owner in ("true", "false"):
            qs = qs.filter(has_owner=has_owner == "true")
        event = self.request.query_params.get("event")
        if event and event.isdigit():
            qs = qs.filter(event_participations__event_id=int(event)).distinct()
        if self.action == "list":
            recent = timezone.localdate() - timedelta(days=EVENT_TAG_DAYS_AFTER)
            qs = qs.prefetch_related(
                Prefetch(
                    "event_participations",
                    queryset=EventParticipant.objects.select_related("event").filter(
                        Q(event__ends_on__gte=recent) | Q(event__ends_on__isnull=True, event__starts_on__gte=recent)
                    ),
                    to_attr="recent_participations",
                )
            )
        return qs

    def get_serializer_class(self):
        if self.action in ("create", "update", "partial_update"):
            return AdminBusinessWriteSerializer
        if self.action == "list":
            return AdminBusinessRowSerializer
        return BusinessDetailSerializer

    def perform_create(self, serializer):
        # El admin queda como dueño (puede administrarlo luego desde su propio
        # panel); si más adelante la emprendedora real se registra, se puede
        # transferir el emprendimiento manualmente. El estado lo decide el
        # admin en el formulario (por defecto "aprobado" desde el frontend).
        business = serializer.save(owner=self.request.user)
        log_activity(
            self.request.user,
            "business_created_by_admin",
            f"{self.request.user.email} creó el emprendimiento «{business.name}» desde el panel admin.",
            target=business,
        )

    def perform_update(self, serializer):
        business = serializer.save()
        log_activity(
            self.request.user,
            "business_updated_by_admin",
            f"{self.request.user.email} editó el emprendimiento «{business.name}» desde el panel admin.",
            target=business,
        )

    def perform_destroy(self, instance):
        # Borrado definitivo: se van con él imágenes, beneficio, accesos del
        # portal, visitas, descuentos, reseñas y preguntas. El registro de
        # actividad se guarda antes, con el nombre, para que quede rastro.
        log_activity(
            self.request.user,
            "business_deleted_by_admin",
            f"{self.request.user.email} eliminó el emprendimiento «{instance.name}» (id {instance.pk}).",
            target=instance,
        )
        instance.delete()

    @action(detail=True, methods=["patch"])
    def approve(self, request, pk=None):
        business = self.get_object()
        business.status = Business.Status.APPROVED
        business.save(update_fields=["status", "updated_at"])
        log_activity(request.user, "business_approved", f"{request.user.email} aprobó «{business.name}».", target=business)
        return Response(BusinessDetailSerializer(business).data, status=status.HTTP_200_OK)

    @action(detail=True, methods=["patch"])
    def reject(self, request, pk=None):
        business = self.get_object()
        business.status = Business.Status.REJECTED
        business.save(update_fields=["status", "updated_at"])
        log_activity(request.user, "business_rejected", f"{request.user.email} rechazó «{business.name}».", target=business)
        return Response(BusinessDetailSerializer(business).data, status=status.HTTP_200_OK)
