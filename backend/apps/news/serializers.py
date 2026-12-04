from rest_framework import serializers

from apps.events.public_views import can_preview
from apps.events.services import is_events_module_live

from .models import News


class NewsSerializer(serializers.ModelSerializer):
    created_by_name = serializers.SerializerMethodField(read_only=True)
    event_slug = serializers.SerializerMethodField(read_only=True)

    class Meta:
        model = News
        fields = [
            "id",
            "title",
            "description",
            "image_desktop",
            "image_mobile",
            "link",
            "event",
            "event_slug",
            "published_at",
            "expires_at",
            "order",
            "is_active",
            "visibility",
            "created_by",
            "created_by_name",
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "id",
            "created_by",
            "created_by_name",
            "created_at",
            "updated_at",
        ]

    def get_event_slug(self, obj):
        """Solo cuando el formulario se puede abrir (módulo lanzado, o quien lo administra)."""
        if not obj.event_id:
            return None
        request = self.context.get("request")
        if is_events_module_live() or (request and can_preview(request.user, obj.event)):
            return obj.event.slug
        return None

    def get_created_by_name(self, obj):
        user = obj.created_by

        full_name = f"{user.first_name} {user.last_name}".strip()

        return full_name or user.email