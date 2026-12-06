"""Información de interés: ofertas de trabajo, alquileres, colegios, programas
para niños... Las publica el equipo o una usuaria (con aprobación). Solo la
ven usuarias aprobadas; antes del lanzamiento (flag `informacion_module`)
solo el equipo del módulo.
"""

import os
import uuid

from django.conf import settings
from django.db import models
from django.utils.text import slugify

from apps.core.models import TimeStampedModel
from apps.core.validators import validate_image_file

MAX_IMAGES = 5


def info_image_path(instance, filename):
    # Nombre aleatorio: las fotos se sirven desde /media/ y no deben poder adivinarse.
    return f"informacion/{uuid.uuid4().hex}{os.path.splitext(filename)[1].lower()}"


class InfoCategory(TimeStampedModel):
    name = models.CharField(max_length=80, unique=True)
    slug = models.SlugField(max_length=90, unique=True, blank=True)
    description = models.CharField(max_length=200, blank=True)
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
            while InfoCategory.objects.filter(slug=slug).exclude(pk=self.pk).exists():
                slug, n = f"{base}-{n}", n + 1
            self.slug = slug
        super().save(*args, **kwargs)


class InfoPost(TimeStampedModel):
    class Status(models.TextChoices):
        PENDING = "pending", "Por revisar"
        PUBLISHED = "published", "Publicada"
        REJECTED = "rejected", "Rechazada"

    category = models.ForeignKey(InfoCategory, on_delete=models.PROTECT, related_name="posts")
    title = models.CharField(max_length=150)
    description = models.TextField(max_length=4000)
    location = models.CharField("Ciudad o barrio", max_length=120, blank=True)
    # Texto libre: «$1.200.000 al mes», «Salario a convenir», «Gratis»…
    price_text = models.CharField("Valor", max_length=80, blank=True)
    contact_name = models.CharField(max_length=100, blank=True)
    contact_whatsapp = models.CharField(max_length=30, blank=True)
    link = models.URLField(blank=True)
    # Pasada esta fecha deja de mostrarse (ofertas y alquileres se quedan viejos).
    expires_on = models.DateField(null=True, blank=True)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.PENDING)
    review_note = models.CharField(max_length=200, blank=True)
    author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="info_posts")
    reviewed_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+")
    reviewed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        indexes = [models.Index(fields=["status", "category"])]

    def __str__(self):
        return self.title


class InfoImage(TimeStampedModel):
    post = models.ForeignKey(InfoPost, on_delete=models.CASCADE, related_name="images")
    image = models.ImageField(upload_to=info_image_path, validators=[validate_image_file])
    order = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ["order", "id"]
