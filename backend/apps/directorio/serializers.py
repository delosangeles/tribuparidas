from rest_framework import serializers

from apps.access.services import can

from .models import Contact, ContactCategory
from .phone import normalize_phone


def public_author(user):
    """«Marta R.»: nombre y la inicial del apellido."""
    if user is None:
        return "La tribu"
    last = (user.last_name or "").strip()
    return f"{user.first_name} {last[:1]}.".strip() if user.first_name else (last or "La tribu")


def team_can(user, action):
    return can(user, "directorio", action)


class CategorySerializer(serializers.ModelSerializer):
    contacts_count = serializers.IntegerField(read_only=True, default=0)

    class Meta:
        model = ContactCategory
        fields = ["id", "name", "slug", "order", "is_active", "contacts_count"]
        read_only_fields = ["slug"]


class ContactSerializer(serializers.ModelSerializer):
    category_name = serializers.CharField(source="category.name", read_only=True)
    category_slug = serializers.CharField(source="category.slug", read_only=True)
    recommendations_count = serializers.IntegerField(read_only=True, default=0)
    recommended_by_me = serializers.BooleanField(read_only=True, default=False)
    added_by_name = serializers.SerializerMethodField()
    is_mine = serializers.SerializerMethodField()

    class Meta:
        model = Contact
        fields = [
            "id", "name", "phone", "category", "category_name", "category_slug", "service", "city", "notes", "status",
            "review_note", "recommendations_count", "recommended_by_me", "added_by_name", "is_mine", "created_at",
        ]
        read_only_fields = ["status", "review_note"]
        validators = []  # el repetido se valida abajo, con un mensaje útil

    def get_added_by_name(self, obj):
        return public_author(obj.added_by)

    def get_is_mine(self, obj):
        user = self.context["request"].user
        return user.is_authenticated and obj.added_by_id == user.id

    def validate_name(self, value):
        value = " ".join(value.split())
        if len(value) < 2:
            raise serializers.ValidationError("Escribe el nombre.")
        return value

    def validate_category(self, value):
        if not value.is_active and not (self.instance and self.instance.category_id == value.id):
            raise serializers.ValidationError("Esa categoría ya no está disponible.")
        return value

    def validate(self, attrs):
        if "phone" in attrs or not self.instance:
            attrs["phone"], attrs["phone_digits"] = normalize_phone(attrs.get("phone"))
            twin = Contact.objects.exclude(status=Contact.Status.REJECTED).filter(phone_digits=attrs["phone_digits"])
            if self.instance:
                twin = twin.exclude(pk=self.instance.pk)
            found = twin.first()
            if found:
                waiting = found.status == Contact.Status.PENDING
                raise serializers.ValidationError(
                    {"phone": "Ese número ya fue enviado y está por revisar." if waiting else f"Ese número ya está en el directorio como «{found.name}»: búscalo y recomiéndalo."}
                )
        return attrs


class BulkItemSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=120)
    phone = serializers.CharField(max_length=40)
    service = serializers.CharField(max_length=150, required=False, allow_blank=True, default="")
