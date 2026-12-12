from django.core.exceptions import ValidationError as DjangoValidationError
from django.utils import timezone
from rest_framework import serializers

from apps.access.services import can
from apps.core.validators import validate_image_file
from apps.events.registration import clean_phone

from .models import MAX_IMAGES, InfoCategory, InfoImage, InfoPost


def public_author(user):
    """«Marta R.»: nombre y la inicial del apellido."""
    if user is None:
        return "La tribu"
    last = (user.last_name or "").strip()
    return f"{user.first_name} {last[:1]}.".strip() if user.first_name else (last or "La tribu")


class CategorySerializer(serializers.ModelSerializer):
    posts_count = serializers.IntegerField(read_only=True, default=0)

    class Meta:
        model = InfoCategory
        fields = ["id", "name", "slug", "description", "order", "is_active", "posts_count"]
        read_only_fields = ["slug"]


class ImageSerializer(serializers.ModelSerializer):
    class Meta:
        model = InfoImage
        fields = ["id", "image"]


class PostSerializer(serializers.ModelSerializer):
    category_name = serializers.CharField(source="category.name", read_only=True)
    category_slug = serializers.CharField(source="category.slug", read_only=True)
    images = ImageSerializer(many=True, read_only=True)
    new_images = serializers.ListField(child=serializers.ImageField(validators=[validate_image_file]), write_only=True, required=False)
    remove_images = serializers.ListField(child=serializers.IntegerField(), write_only=True, required=False)
    author_name = serializers.SerializerMethodField()
    is_mine = serializers.SerializerMethodField()
    is_expired = serializers.SerializerMethodField()

    class Meta:
        model = InfoPost
        fields = [
            "id", "category", "category_name", "category_slug", "title", "description", "location", "price_text",
            "contact_name", "contact_whatsapp", "link", "expires_on", "status", "review_note", "images", "new_images",
            "remove_images", "author_name", "is_mine", "is_expired", "created_at", "updated_at",
        ]
        read_only_fields = ["status", "review_note"]

    def get_author_name(self, obj):
        return public_author(obj.author)

    def get_is_mine(self, obj):
        user = self.context["request"].user
        return user.is_authenticated and obj.author_id == user.id

    def get_is_expired(self, obj):
        return bool(obj.expires_on and obj.expires_on < timezone.localdate())

    def validate_category(self, value):
        if not value.is_active and not (self.instance and self.instance.category_id == value.id):
            raise serializers.ValidationError("Esa categoría ya no está disponible.")
        return value

    def validate_title(self, value):
        value = " ".join(value.split())
        if len(value) < 4:
            raise serializers.ValidationError("Escribe un título más descriptivo.")
        return value

    def validate_contact_whatsapp(self, value):
        if not value.strip():
            return ""
        try:
            return clean_phone(value)
        except DjangoValidationError as error:
            raise serializers.ValidationError(error.messages[0]) from error

    def validate_expires_on(self, value):
        if value and value < timezone.localdate():
            raise serializers.ValidationError("La fecha de vencimiento ya pasó.")
        return value

    def validate(self, attrs):
        kept = 0
        if self.instance:
            gone = set(attrs.get("remove_images", []))
            kept = sum(1 for image in self.instance.images.all() if image.id not in gone)
        if kept + len(attrs.get("new_images", [])) > MAX_IMAGES:
            raise serializers.ValidationError({"new_images": f"Máximo {MAX_IMAGES} fotos por publicación."})
        return attrs

    def _save_images(self, post, new_images, remove_ids):
        if remove_ids:
            post.images.filter(id__in=remove_ids).delete()
        start = post.images.count()
        for offset, image in enumerate(new_images):
            InfoImage.objects.create(post=post, image=image, order=start + offset)

    def create(self, validated_data):
        new_images = validated_data.pop("new_images", [])
        validated_data.pop("remove_images", None)
        post = super().create(validated_data)
        self._save_images(post, new_images, [])
        return post

    def update(self, instance, validated_data):
        new_images = validated_data.pop("new_images", [])
        remove_ids = validated_data.pop("remove_images", [])
        post = super().update(instance, validated_data)
        self._save_images(post, new_images, remove_ids)
        return post


def team_can(user, action):
    return can(user, "informacion", action)
