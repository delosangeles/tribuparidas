"""Préstamos (créditos) de la tribu. Llevan su propio control: no mueven los
saldos de la Tesorería.

Montos en pesos colombianos enteros. El interés es un total en pesos que se
reparte entre las cuotas. Cuánto va pagado de cada cuota no se guarda: se
calcula aplicando los pagos aprobados a las cuotas en orden. Nada se borra:
préstamos y pagos se anulan con motivo.

No se registra en el admin de Django: el acceso lo decide `PrestamosAccess`.
"""

from django.conf import settings
from django.db import models
from django.db.models import Q

from apps.core.models import TimeStampedModel
from apps.tesoreria.models import private_storage


class PrestamosAccess(TimeStampedModel):
    """Quién administra préstamos (el Super Admin siempre puede; ser
    administradora no basta). Tener fila = puede ver todos."""

    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="prestamos_access")
    can_add = models.BooleanField("Crear préstamos y registrar pagos", default=False)
    can_approve = models.BooleanField("Aprobar o rechazar comprobantes", default=False)
    can_edit = models.BooleanField("Editar préstamos y fechas", default=False)
    can_void = models.BooleanField("Anular", default=False)

    def __str__(self):
        return f"Préstamos · {self.user}"


class Loan(TimeStampedModel):
    class Frequency(models.TextChoices):
        WEEKLY = "weekly", "Semanal"
        BIWEEKLY = "biweekly", "Quincenal"
        MONTHLY = "monthly", "Mensual"

    # Con cuenta en la página, la persona ve su préstamo y sube comprobantes.
    borrower = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="loans")
    borrower_name = models.CharField("A quién se le prestó", max_length=150)
    concept = models.CharField("Motivo", max_length=200, blank=True)
    amount = models.PositiveBigIntegerField("Monto prestado (COP)")
    total_interest = models.PositiveBigIntegerField("Interés total (COP)", default=0)
    installments_count = models.PositiveSmallIntegerField("Número de cuotas")
    frequency = models.CharField(max_length=10, choices=Frequency.choices, default=Frequency.MONTHLY)
    disbursed_on = models.DateField("Fecha de entrega")
    first_due_date = models.DateField("Fecha de la primera cuota")
    notes = models.TextField("Notas internas", blank=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+")
    voided_at = models.DateTimeField(null=True, blank=True)
    voided_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+")
    void_reason = models.CharField(max_length=200, blank=True)

    class Meta:
        ordering = ["-disbursed_on", "-id"]
        constraints = [
            models.CheckConstraint(check=Q(amount__gt=0), name="prestamo_monto_positivo"),
            models.CheckConstraint(check=Q(installments_count__gt=0), name="prestamo_con_cuotas"),
        ]

    def __str__(self):
        return f"{self.borrower_name} · {self.amount}"

    @property
    def total(self):
        return self.amount + self.total_interest


class Installment(TimeStampedModel):
    loan = models.ForeignKey(Loan, on_delete=models.CASCADE, related_name="installments")
    number = models.PositiveSmallIntegerField()
    due_date = models.DateField()
    principal = models.PositiveBigIntegerField()
    interest = models.PositiveBigIntegerField(default=0)

    class Meta:
        ordering = ["loan", "number"]
        constraints = [models.UniqueConstraint(fields=["loan", "number"], name="cuota_unica_por_prestamo")]

    @property
    def amount(self):
        return self.principal + self.interest


class Payment(TimeStampedModel):
    """Un pago hecho a un préstamo. Si lo sube la persona nace «por revisar»;
    solo los aprobados cuentan."""

    class Status(models.TextChoices):
        PENDING = "pending", "Por revisar"
        APPROVED = "approved", "Aprobado"
        REJECTED = "rejected", "Rechazado"
        VOIDED = "voided", "Anulado"

    loan = models.ForeignKey(Loan, on_delete=models.CASCADE, related_name="payments")
    date = models.DateField("Día en que pagó")
    amount = models.PositiveBigIntegerField("Valor (COP)")
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.PENDING)
    receipt = models.FileField("Comprobante", upload_to="prestamos/%Y/", storage=private_storage, blank=True)
    note = models.CharField("Nota", max_length=300, blank=True)
    submitted_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+")
    reviewed_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+")
    reviewed_at = models.DateTimeField(null=True, blank=True)
    review_note = models.CharField("Respuesta del equipo", max_length=200, blank=True)

    class Meta:
        ordering = ["-date", "-id"]
        indexes = [models.Index(fields=["loan", "status"])]
        constraints = [models.CheckConstraint(check=Q(amount__gt=0), name="pago_valor_positivo")]
