"""Eventos de la tribu (talleres, festivales...) y sus inscritos.

Por ahora es solo la base: el equipo admin carga el evento y la lista de
inscritos (comando `importar_inscritos_evento`) y la lista de emprendimientos
del admin marca quién participa. El módulo completo (página pública,
publicaciones, galería, estadísticas por evento) se construye encima de esto;
ver docs/MODULO_EVENTOS.md. Se lanzará con el flag `events_module`.
"""

from django.conf import settings
from django.db import models

from apps.businesses.models import Business
from apps.core.models import TimeStampedModel


class Event(TimeStampedModel):
    class Kind(models.TextChoices):
        FESTIVAL = "festival", "Festival"
        TALLER = "taller", "Taller"
        OTRO = "otro", "Otro"

    name = models.CharField(max_length=150)
    kind = models.CharField(max_length=10, choices=Kind.choices, default=Kind.FESTIVAL)
    # Etiqueta corta que se muestra en la lista de emprendimientos (ej. "Fest").
    short_label = models.CharField(max_length=30, blank=True)
    starts_on = models.DateField()
    ends_on = models.DateField(null=True, blank=True, help_text="Vacío = un solo día.")
    location = models.CharField(max_length=200, blank=True)
    description = models.TextField(blank=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+")

    class Meta:
        ordering = ["-starts_on", "-id"]

    def __str__(self):
        return f"{self.name} ({self.starts_on})"

    @property
    def label(self):
        return self.short_label or self.name

    @property
    def last_day(self):
        return self.ends_on or self.starts_on


class EventParticipant(TimeStampedModel):
    """Inscrito tal como vino en la lista (marca, responsable, contacto) y, si
    se encontró, enlazado al emprendimiento y a la cuenta de la página. Los
    datos originales se guardan siempre para poder reintentar el cruce."""

    class Kind(models.TextChoices):
        EXHIBITOR = "exhibitor", "Expositor (emprendimiento)"
        ATTENDEE = "attendee", "Asistente"

    event = models.ForeignKey(Event, on_delete=models.CASCADE, related_name="participants")
    kind = models.CharField(max_length=10, choices=Kind.choices, default=Kind.EXHIBITOR)
    brand_name = models.CharField(max_length=200, blank=True)
    responsible_name = models.CharField(max_length=200, blank=True)
    phone = models.CharField(max_length=30, blank=True)
    business = models.ForeignKey(Business, on_delete=models.SET_NULL, null=True, blank=True, related_name="event_participations")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="event_participations")
    notes = models.TextField(blank=True)

    class Meta:
        ordering = ["event", "brand_name"]
        constraints = [
            models.UniqueConstraint(fields=["event", "brand_name", "phone"], name="inscrito_unico_por_evento"),
        ]
        indexes = [models.Index(fields=["business", "event"])]

    def __str__(self):
        return f"{self.brand_name or self.responsible_name} · {self.event}"
