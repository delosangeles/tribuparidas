"""Tesorería de la tribu: dónde está el dinero, quién lo tiene y cómo se movió.

Los montos son pesos colombianos enteros. Los movimientos no se borran: se
anulan con un motivo y quedan a la vista. El saldo de una cuenta siempre se
calcula (saldo inicial + movimientos vigentes), nunca se guarda a mano.

A propósito no se registra en el admin de Django: ahí una cuenta staff podría
llegar a verlo, y el acceso lo decide `TesoreriaAccess`.
"""

from django.conf import settings
from django.core.files.storage import FileSystemStorage
from django.db import models
from django.db.models import F, Q

from apps.core.models import TimeStampedModel


class PrivateStorage(FileSystemStorage):
    """Fuera de /media: los comprobantes solo salen por la API con permiso."""

    @property
    def base_location(self):
        return str(settings.PRIVATE_MEDIA_ROOT)

    @property
    def location(self):
        import os

        return os.path.abspath(self.base_location)


def private_storage():
    return PrivateStorage()


class TesoreriaAccess(TimeStampedModel):
    """Quién puede entrar a la tesorería (el Super Admin siempre puede; ser
    administradora no basta). Tener fila = puede ver."""

    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="tesoreria_access")
    can_add = models.BooleanField("Registrar movimientos", default=False)
    can_edit = models.BooleanField("Editar movimientos y cuentas", default=False)
    can_void = models.BooleanField("Anular movimientos", default=False)

    def __str__(self):
        return f"Tesorería · {self.user}"


class Account(TimeStampedModel):
    """Un «bolsillo»: dinero de la tribu que tiene una persona en una entidad."""

    class Kind(models.TextChoices):
        BANK = "bank", "Cuenta bancaria"
        WALLET = "wallet", "Billetera digital"
        CASH = "cash", "Efectivo"
        OTHER = "other", "Otro"

    holder_name = models.CharField("Quién lo tiene", max_length=120)
    # Si tiene cuenta en la página (y acceso), ella misma puede confirmar el saldo.
    holder = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+")
    entity = models.CharField("Entidad", max_length=80, help_text="Nequi, Bancolombia, Efectivo...")
    kind = models.CharField(max_length=10, choices=Kind.choices, default=Kind.BANK)
    reference = models.CharField("Referencia", max_length=60, blank=True, help_text="Ej. terminada en 1234.")
    opening_balance = models.PositiveBigIntegerField("Saldo inicial (COP)", default=0)
    is_active = models.BooleanField(default=True)
    notes = models.TextField(blank=True)

    class Meta:
        ordering = ["holder_name", "entity", "id"]

    def __str__(self):
        return f"{self.holder_name} · {self.entity}"


class Movement(TimeStampedModel):
    class Kind(models.TextChoices):
        INCOME = "income", "Entrada"
        EXPENSE = "expense", "Salida"
        TRANSFER = "transfer", "Traslado"

    kind = models.CharField(max_length=10, choices=Kind.choices)
    date = models.DateField()
    amount = models.PositiveBigIntegerField("Valor (COP)")
    # Entrada: a dónde llegó. Salida y traslado: de dónde salió.
    account = models.ForeignKey(Account, on_delete=models.PROTECT, related_name="movements")
    to_account = models.ForeignKey(Account, on_delete=models.PROTECT, null=True, blank=True, related_name="incoming_transfers")
    concept = models.CharField("Concepto", max_length=200)
    category = models.CharField("Categoría", max_length=60, blank=True)
    counterparty = models.CharField("De quién / a quién", max_length=150, blank=True)
    event = models.ForeignKey("events.Event", on_delete=models.SET_NULL, null=True, blank=True, related_name="movements")
    # Entrada creada desde el pago de una inscripción.
    registration = models.ForeignKey("events.EventRegistration", on_delete=models.SET_NULL, null=True, blank=True, related_name="movements")
    receipt = models.FileField("Comprobante", upload_to="tesoreria/%Y/", storage=private_storage, blank=True)
    notes = models.TextField(blank=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+")
    updated_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+")
    voided_at = models.DateTimeField(null=True, blank=True)
    voided_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+")
    void_reason = models.CharField(max_length=200, blank=True)

    class Meta:
        ordering = ["-date", "-id"]
        indexes = [models.Index(fields=["date"])]
        constraints = [
            models.CheckConstraint(check=Q(amount__gt=0), name="movimiento_valor_positivo"),
            models.CheckConstraint(
                check=(Q(kind="transfer", to_account__isnull=False) & ~Q(to_account=F("account")))
                | (~Q(kind="transfer") & Q(to_account__isnull=True)),
                name="movimiento_traslado_coherente",
            ),
            models.UniqueConstraint(fields=["registration"], condition=Q(voided_at__isnull=True), name="un_ingreso_vigente_por_inscripcion"),
        ]

    def __str__(self):
        return f"{self.get_kind_display()} {self.amount} · {self.concept}"


class BalanceConfirmation(TimeStampedModel):
    """«Sí, tengo esto»: el saldo declarado contra el calculado en ese momento."""

    account = models.ForeignKey(Account, on_delete=models.CASCADE, related_name="confirmations")
    system_balance = models.BigIntegerField()
    declared_balance = models.BigIntegerField()
    note = models.CharField(max_length=300, blank=True)
    confirmed_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+")

    class Meta:
        ordering = ["-created_at", "-id"]

    @property
    def difference(self):
        return self.declared_balance - self.system_balance
