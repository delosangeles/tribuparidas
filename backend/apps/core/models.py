from django.conf import settings
from django.contrib.contenttypes.fields import GenericForeignKey
from django.contrib.contenttypes.models import ContentType
from django.db import models
from django.utils import timezone


class TimeStampedModel(models.Model):
    """Abstracto: agrega created_at/updated_at a cualquier modelo que lo herede."""

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True


class ActivityLog(models.Model):
    """Historial de acciones de moderación admin (aprobar negocios, activar
    usuarios, categorías, cambios de rol, etc.) — no registra lo que hacen
    las emprendedoras con sus propios datos."""

    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name="activity_logs"
    )
    action = models.CharField(max_length=50)
    description = models.CharField(max_length=255)
    content_type = models.ForeignKey(ContentType, on_delete=models.SET_NULL, null=True, blank=True)
    object_id = models.PositiveIntegerField(null=True, blank=True)
    target = GenericForeignKey("content_type", "object_id")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return self.description


class PageView(models.Model):
    """Una vista de página del sitio, para analítica de uso (solo Super Admin
    la consulta). `session_id` lo genera el navegador (sessionStorage) para
    poder agrupar las vistas de una misma visita sin depender de cookies de
    sesión de Django (la auth es JWT, sin sesión de servidor)."""

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="page_views"
    )
    session_id = models.CharField(max_length=40)
    path = models.CharField(max_length=255)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["session_id", "created_at"])]


class FeatureFlag(models.Model):
    """Interruptor con activación programada: el código de una funcionalidad
    ya puede estar desplegado en producción, oculto hasta una fecha/hora que
    el Super Admin define desde `/admin/lanzamiento` — el mismo espíritu del
    portón de lanzamiento del sitio (`frontend/app.vue`), pero reutilizable
    para cualquier módulo futuro sin tocar código ni volver a desplegar."""

    key = models.SlugField(
        unique=True,
        verbose_name="Clave"
    )

    label = models.CharField(
        max_length=100,
        verbose_name="Nombre"
    )

    activate_at = models.DateTimeField(
        null=True,
        blank=True,
        verbose_name="Fecha y hora de activación"
    )

    is_forced_active = models.BooleanField(
        default=False,
        verbose_name="Forzar activación inmediata"
    )

    updated_at = models.DateTimeField(
        auto_now=True,
        verbose_name="Última actualización"
    )

    class Meta:
        ordering = ["key"]
        verbose_name = "Interruptor de funcionalidad"
        verbose_name_plural = "Interruptores de funcionalidad"

    def __str__(self):
        return self.label

    @property
    def is_active(self):
        if self.is_forced_active:
            return True
        if self.activate_at is None:
            return False
        return timezone.now() >= self.activate_at


class SiteSetting(models.Model):
    """Ajustes generales del sitio que el equipo admin cambia desde el panel
    (sin tocar código ni volver a desplegar). Solo se aceptan las claves de
    `SITE_SETTING_KEYS`."""

    key = models.SlugField(unique=True)
    value = models.CharField(max_length=255, blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["key"]

    def __str__(self):
        return f"{self.key}={self.value}"


# clave -> etiqueta
SITE_SETTING_KEYS = {
    "access_whatsapp": "WhatsApp para solicitar el acceso al grupo",
    "external_discount_enabled": "Aplicar descuento a cliente externo",
}

BOOLEAN_SITE_SETTINGS = {"external_discount_enabled"}  # se guardan como "1" / "0"


def get_site_settings():
    """Todos los ajustes conocidos (vacíos si nunca se han definido)."""
    stored = dict(SiteSetting.objects.filter(key__in=SITE_SETTING_KEYS).values_list("key", "value"))
    return {key: stored.get(key, "") for key in SITE_SETTING_KEYS}


def external_discount_enabled():
    """Opción "aplicar descuento a cliente externo" del lector de QR (apagada hasta que un admin la active)."""
    return SiteSetting.objects.filter(key="external_discount_enabled", value="1").exists()


def log_activity(actor, action, description, target=None):
    """Registra una acción admin en el historial. `target` es la instancia
    afectada (Business, Category, User...), opcional."""
    ActivityLog.objects.create(
        actor=actor,
        action=action,
        description=description,
        content_type=ContentType.objects.get_for_model(target) if target is not None else None,
        object_id=target.pk if target is not None else None,
    )


class MonthlyReport(models.Model):
    """Reporte mensual de la plataforma. Se genera UNA sola vez, el primer día
    de cada mes, para el mes anterior, y queda guardado tal cual: no se
    recalcula ni se sobrescribe (los números quedan "congelados")."""

    year = models.PositiveSmallIntegerField()
    month = models.PositiveSmallIntegerField()
    data = models.JSONField()
    generated_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-year", "-month"]
        constraints = [models.UniqueConstraint(fields=["year", "month"], name="reporte_mensual_unico")]

    def __str__(self):
        return f"Reporte {self.year}-{self.month:02d}"


class UsageEvent(models.Model):
    """Algo que hizo una usuaria dentro de un módulo y que las visitas de página no muestran
    (tocar «WhatsApp» en un contacto, compartir un festejo…). No guarda quién: solo qué y cuándo."""

    module = models.CharField(max_length=20)
    action = models.CharField(max_length=20)
    object_id = models.PositiveIntegerField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        indexes = [models.Index(fields=["module", "action", "created_at"])]


class Deployment(models.Model):
    """Cada vez que se publica una versión nueva (lo registran los scripts de despliegue). Sirve para
    llevar el control en los reportes mensuales y saber qué cambió y cuándo."""

    class Part(models.TextChoices):
        BACKEND = "backend", "Servidor"
        FRONTEND = "frontend", "Página"

    deployed_at = models.DateTimeField(default=timezone.now)
    part = models.CharField(max_length=10, choices=Part.choices)
    commit = models.CharField(max_length=40, blank=True)
    summary = models.CharField(max_length=200)
    # Cargado a mano desde el historial (la fecha es aproximada), no por el script.
    backfilled = models.BooleanField(default=False)

    class Meta:
        ordering = ["-deployed_at", "-id"]
