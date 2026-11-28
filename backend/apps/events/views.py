from django.db.models import Count, Q
from rest_framework import permissions, serializers, viewsets

from .models import Event


class AdminEventSerializer(serializers.ModelSerializer):
    participants_count = serializers.IntegerField(read_only=True)
    linked_count = serializers.IntegerField(read_only=True)

    class Meta:
        model = Event
        fields = ["id", "name", "kind", "short_label", "label", "starts_on", "ends_on", "location", "participants_count", "linked_count"]


class AdminEventViewSet(viewsets.ReadOnlyModelViewSet):
    """/api/admin/events/ — solo lectura por ahora (para filtrar la lista de
    emprendimientos). El alta y los inscritos se cargan por el admin de Django
    o con `importar_inscritos_evento`, hasta que exista el módulo completo."""

    permission_classes = [permissions.IsAdminUser]
    serializer_class = AdminEventSerializer
    pagination_class = None

    def get_queryset(self):
        return Event.objects.annotate(
            participants_count=Count("participants"),
            linked_count=Count("participants", filter=Q(participants__business__isnull=False)),
        )
