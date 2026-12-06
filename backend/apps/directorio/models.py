"""Directorio de contactos de la tribu: quién hace domicilios, alquila sillas y
mesas, tiene motocarro… Lo envía cualquier usuaria aprobada y el equipo lo
aprueba; las demás usuarias pueden marcar «yo también lo recomiendo».
Solo lo ven usuarias aprobadas; antes del lanzamiento (flag `directorio_module`)
solo el equipo del módulo.
"""

from django.conf import settings
from django.db import models
from django.db.models import Q
from django.utils.text import slugify

from apps.alimentacion.text import normalize_text
from apps.core.models import TimeStampedModel


class ContactCategory(TimeStampedModel):
    name = models.CharField(max_length=80, unique=True)
    slug = models.SlugField(max_length=90, unique=True, blank=True)
    order = models.PositiveIntegerField(default=0)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["order", "name"]
        verbose_name_plural = "categorías"

    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        if not self.slug:
            base = slugify(self.name)[:80] or "categoria"
            slug, n = base, 2
            while ContactCategory.objects.filter(slug=slug).exclude(pk=self.pk).exists():
                slug, n = f"{base}-{n}", n + 1
            self.slug = slug
        super().save(*args, **kwargs)
        if self.pk:  # el nombre de la categoría también se busca
            for contact in self.contacts.all():
                contact.save(update_fields=["search_text"])


class Contact(TimeStampedModel):
    class Status(models.TextChoices):
        PENDING = "pending", "Por revisar"
        PUBLISHED = "published", "Publicado"
        REJECTED = "rejected", "Rechazado"

    name = models.CharField(max_length=120)
    phone = models.CharField(max_length=30)
    # Solo dígitos con indicativo (573001112233): sirve para no repetir y para buscar por número.
    phone_digits = models.CharField(max_length=16, db_index=True)
    category = models.ForeignKey(ContactCategory, on_delete=models.PROTECT, related_name="contacts")
    service = models.CharField("Qué ofrece", max_length=150, blank=True)
    city = models.CharField("Ciudad o zona", max_length=100, blank=True)
    notes = models.TextField("Notas", max_length=500, blank=True)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.PENDING)
    review_note = models.CharField(max_length=200, blank=True)
    added_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="directory_contacts")
    reviewed_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+")
    reviewed_at = models.DateTimeField(null=True, blank=True)
    # Texto ya sin tildes ni mayúsculas con todo lo que se busca.
    search_text = models.TextField(editable=False, default="")

    class Meta:
        ordering = ["name", "id"]
        indexes = [models.Index(fields=["status", "category"])]
        constraints = [
            # Un mismo número no puede estar dos veces (salvo rechazados).
            models.UniqueConstraint(fields=["phone_digits"], condition=~Q(status="rejected"), name="contacto_unico_por_telefono"),
        ]

    def __str__(self):
        return f"{self.name} · {self.phone}"

    def save(self, *args, **kwargs):
        self.search_text = normalize_text(" ".join([self.name, self.service, self.city, self.notes, self.category.name]))
        update_fields = kwargs.get("update_fields")
        if update_fields is not None and "search_text" not in update_fields:
            kwargs["update_fields"] = [*update_fields, "search_text"]
        super().save(*args, **kwargs)


class Recommendation(models.Model):
    """«Yo también lo recomiendo»."""

    contact = models.ForeignKey(Contact, on_delete=models.CASCADE, related_name="recommendations")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="directory_recommendations")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["contact", "user"], name="una_recomendacion_por_usuaria")]


class SearchMiss(models.Model):
    """Algo que se buscó en el directorio y no tuvo resultados: dice qué servicios piden y no hay.
    No guarda quién buscó, y nunca guarda números de teléfono."""

    term = models.CharField(max_length=60)
    created_at = models.DateTimeField(auto_now_add=True)
