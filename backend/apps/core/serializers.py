import re

from rest_framework import serializers

from .models import ActivityLog, FeatureFlag, PageView, MonthlyReport
from .public_window import PUBLIC_WINDOW_FLAGS, public_window_open


class ActivityLogSerializer(serializers.ModelSerializer):
    actor_email = serializers.CharField(source="actor.email", read_only=True, default=None)
    actor_name = serializers.CharField(source="actor.get_full_name", read_only=True, default=None)
    target_type = serializers.CharField(source="content_type.model", read_only=True, default=None)

    class Meta:
        model = ActivityLog
        fields = [
            "id",
            "actor_email",
            "actor_name",
            "action",
            "description",
            "target_type",
            "object_id",
            "created_at",
        ]


class PageViewCreateSerializer(serializers.ModelSerializer):
    class Meta:
        model = PageView
        fields = ["session_id", "path"]

    def validate_path(self, value):
        """Los enlaces privados (?token=…) nunca se guardan en la analítica."""
        return strip_private_params(value)


# Páginas donde lo que hay después del «?» es lo que la persona busca (nombres, teléfonos…):
# se cuenta la visita a la página, nunca la búsqueda.
PATHS_WITHOUT_QUERY = ("/directorio-contactos", "/informacion")


def strip_private_params(path):
    base = path.split("?", 1)[0].split("#", 1)[0]
    if any(base == prefix or base.startswith(f"{prefix}/") for prefix in PATHS_WITHOUT_QUERY):
        return base
    path = re.sub(r"([?&])token=[^&#]*&?", r"\1", path)
    return path.rstrip("?&")


class FeatureFlagSerializer(serializers.ModelSerializer):
    is_active = serializers.BooleanField(read_only=True)
    is_public = serializers.SerializerMethodField()

    def get_is_public(self, flag):
        return flag.key in PUBLIC_WINDOW_FLAGS and flag.is_active and public_window_open()

    class Meta:
        model = FeatureFlag
        fields = [
            "key",
            "label",
            "activate_at",
            "is_forced_active",
            "is_active",
            "is_public",
            "updated_at",
        ]
        read_only_fields = ["key", "label", "is_active", "updated_at"]


class MonthlyReportSerializer(serializers.ModelSerializer):
    class Meta:
        model = MonthlyReport
        fields = ["id", "year", "month", "generated_at", "data"]
        read_only_fields = fields
