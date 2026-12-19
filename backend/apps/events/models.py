"""Eventos de la tribu (talleres, festivales...) y sus inscritos.

Por ahora es solo la base: el equipo admin carga el evento y la lista de
inscritos (comando `importar_inscritos_evento`) y la lista de emprendimientos
del admin marca quién participa. El módulo completo (página pública,
publicaciones, galería, estadísticas por evento) se construye encima de esto;
ver docs/MODULO_EVENTOS.md. Se lanzará con el flag `events_module`.
"""

import secrets

from django.conf import settings
from django.db import models
from django.utils import timezone
from django.utils.text import slugify

from apps.businesses.models import Business
from apps.core.models import TimeStampedModel
from apps.core.validators import validate_image_file, validate_pdf_file


# Respuestas fijas de la pregunta de asistencia: así se cuenta igual en cualquier evento.
ATTENDANCE_YES, ATTENDANCE_NO, ATTENDANCE_MAYBE = "Sí, obvio", "No puedo", "Aún no sé"
ATTENDANCE_OPTIONS = [ATTENDANCE_YES, ATTENDANCE_NO, ATTENDANCE_MAYBE]
ATTENDANCE_CODES = {ATTENDANCE_YES: "yes", ATTENDANCE_NO: "no", ATTENDANCE_MAYBE: "maybe"}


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

    # Inscripción (formulario personalizable). Ver docs/MODULO_EVENTOS.md.
    slug = models.SlugField(max_length=170, unique=True, blank=True)
    registration_open = models.BooleanField("Inscripciones abiertas", default=False)
    has_fee = models.BooleanField("Tiene cuota", default=False)
    fee_amount = models.PositiveIntegerField("Valor de la cuota (COP)", null=True, blank=True)
    payment_info = models.TextField("Datos para pagar", blank=True, help_text="Banco, Nequi, etc.")
    # Plantillas de los mensajes de WhatsApp (clave → texto). Lo que falte usa el predeterminado.
    whatsapp_templates = models.JSONField(default=dict, blank=True)

    class Visibility(models.TextChoices):
        PUBLIC = "public", "Público"
        PRIVATE = "private", "Privado (solo la tribu)"

    # Recuerdos: lo que se muestra en /eventos cuando el evento ya pasó.
    memories_visibility = models.CharField("Visibilidad del recuerdo", max_length=10, choices=Visibility.choices, default=Visibility.PRIVATE)
    show_memories = models.BooleanField("Mostrar en «Recuerdos»", default=False)
    recap = models.TextField("Reseña del evento", blank=True)

    class Meta:
        ordering = ["-starts_on", "-id"]

    def __str__(self):
        return f"{self.name} ({self.starts_on})"

    def save(self, *args, **kwargs):
        if not self.slug:
            base = slugify(self.name)[:150] or "evento"
            slug, n = base, 2
            while Event.objects.filter(slug=slug).exclude(pk=self.pk).exists():
                slug, n = f"{base}-{n}", n + 1
            self.slug = slug
        super().save(*args, **kwargs)

    @property
    def label(self):
        return self.short_label or self.name

    @property
    def last_day(self):
        return self.ends_on or self.starts_on

    @property
    def has_happened(self):
        return self.last_day <= timezone.localdate()

    @property
    def accepts_registrations(self):
        """Abiertas por el equipo y el evento todavía no pasó."""
        return self.registration_open and self.last_day >= timezone.localdate()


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


def validate_proof_file(file):
    """Comprobantes y archivos del formulario: imagen (JPG/PNG/WEBP) o PDF."""
    if str(getattr(file, "name", "")).lower().endswith(".pdf"):
        validate_pdf_file(file)
    else:
        validate_image_file(file)


class EventField(TimeStampedModel):
    """Campo personalizado del formulario de inscripción de un evento. Nombre y
    WhatsApp son fijos; el resto lo arma el equipo desde /admin."""

    class Kind(models.TextChoices):
        YES_NO = "yes_no", "Sí / No"
        CHOICE = "choice", "Elegir una opción"
        # Asistencia con opciones fijas en todos los eventos (ver ATTENDANCE_OPTIONS): de ahí salen las estadísticas.
        ATTENDANCE = "attendance", "Asistencia (Sí, obvio / No puedo / Aún no sé)"
        MULTI = "multi", "Elegir varias opciones"
        NUMBER = "number", "Número"
        TEXT = "text", "Texto corto"
        TEXTAREA = "textarea", "Texto largo"
        DATE = "date", "Fecha"
        FILE = "file", "Archivo o imagen"
        # Opciones tomadas del sistema (ver sources.py).
        MY_BUSINESS = "my_business", "Mi emprendimiento (solo su dueña)"
        BUSINESS = "business", "Emprendimiento del directorio"
        CATEGORY = "category", "Categoría"

    event = models.ForeignKey(Event, on_delete=models.CASCADE, related_name="fields")
    label = models.CharField(max_length=200)
    kind = models.CharField(max_length=20, choices=Kind.choices, default=Kind.TEXT)
    options = models.JSONField(default=list, blank=True, help_text="Para «elegir»: lista de opciones.")
    required = models.BooleanField(default=False)
    help_text = models.CharField(max_length=300, blank=True)
    order = models.PositiveIntegerField(default=0)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["event", "order", "id"]

    def __str__(self):
        return f"{self.label} · {self.event}"


class EventRegistration(TimeStampedModel):
    """Inscripción al evento (usuaria registrada o visitante). Siempre nace
    pendiente: el equipo la aprueba o rechaza. Las respuestas del formulario
    van por id de campo, así renombrar un campo no rompe lo ya enviado."""

    class Status(models.TextChoices):
        PENDING = "pending", "Pendiente"
        APPROVED = "approved", "Aprobada"
        REJECTED = "rejected", "Rechazada"

    class PaymentStatus(models.TextChoices):
        NOT_REQUIRED = "not_required", "Sin cuota"
        MISSING = "missing", "Falta comprobante"
        UPLOADED = "uploaded", "Comprobante por revisar"
        VERIFIED = "verified", "Pago verificado"
        REJECTED = "rejected", "Comprobante rechazado"

    event = models.ForeignKey(Event, on_delete=models.CASCADE, related_name="registrations")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="event_registrations")
    name = models.CharField(max_length=200)
    whatsapp = models.CharField(max_length=30)
    answers = models.JSONField(default=dict, blank=True)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.PENDING)
    payment_status = models.CharField(max_length=14, choices=PaymentStatus.choices, default=PaymentStatus.NOT_REQUIRED)
    payment_proof = models.FileField(upload_to="events/proofs/", blank=True, validators=[validate_proof_file])
    # Enlace privado de edición para visitantes sin cuenta.
    edit_token = models.CharField(max_length=64, unique=True, editable=False)
    participant = models.ForeignKey(EventParticipant, on_delete=models.SET_NULL, null=True, blank=True, related_name="registrations")
    admin_notes = models.TextField(blank=True)
    reviewed_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+")
    reviewed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        indexes = [models.Index(fields=["event", "status"])]

    def __str__(self):
        return f"{self.name} · {self.event}"

    def save(self, *args, **kwargs):
        if not self.edit_token:
            self.edit_token = secrets.token_urlsafe(32)
        super().save(*args, **kwargs)


class EventRegistrationFile(TimeStampedModel):
    """Archivo subido en un campo de tipo «archivo» del formulario."""

    registration = models.ForeignKey(EventRegistration, on_delete=models.CASCADE, related_name="files")
    field = models.ForeignKey(EventField, on_delete=models.CASCADE, related_name="+")
    file = models.FileField(upload_to="events/files/", validators=[validate_proof_file])

    class Meta:
        constraints = [models.UniqueConstraint(fields=["registration", "field"], name="un_archivo_por_campo")]


class EventMemory(TimeStampedModel):
    """Reseña que envía una usuaria (con o sin fotos) sobre un evento realizado.
    Nace pendiente: solo se publica cuando el equipo la aprueba."""

    class Status(models.TextChoices):
        PENDING = "pending", "Pendiente"
        APPROVED = "approved", "Aprobada"
        REJECTED = "rejected", "Rechazada"

    event = models.ForeignKey(Event, on_delete=models.CASCADE, related_name="memories")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="event_memories")
    text = models.TextField(blank=True, max_length=2000)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.PENDING)
    reviewed_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+")
    reviewed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        indexes = [models.Index(fields=["event", "status"])]

    def __str__(self):
        return f"{self.user} · {self.event}"


class EventPhoto(TimeStampedModel):
    """Foto de la galería de un evento. Sin `memory` la subió el equipo; con
    `memory` acompaña la reseña de una usuaria y se publica junto con ella."""

    event = models.ForeignKey(Event, on_delete=models.CASCADE, related_name="photos")
    memory = models.ForeignKey(EventMemory, on_delete=models.CASCADE, null=True, blank=True, related_name="photos")
    image = models.ImageField(upload_to="events/gallery/", validators=[validate_image_file])
    caption = models.CharField(max_length=200, blank=True)

    class Meta:
        ordering = ["event", "id"]

    def __str__(self):
        return f"Foto {self.pk} · {self.event}"


class EventLike(TimeStampedModel):
    """«Me gusta» al recuerdo de un evento (uno por persona)."""

    event = models.ForeignKey(Event, on_delete=models.CASCADE, related_name="likes")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="event_likes")

    class Meta:
        ordering = ["-created_at", "-id"]
        constraints = [models.UniqueConstraint(fields=["event", "user"], name="un_me_gusta_por_evento")]

    def __str__(self):
        return f"{self.user} ♥ {self.event}"
