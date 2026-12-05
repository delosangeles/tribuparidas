"""Permisos, saldos y cruce con los pagos de eventos."""

from django.db import transaction
from django.db.models import Sum
from django.utils import timezone
from rest_framework import permissions, serializers

from apps.events.models import EventRegistration

from .models import Account, Movement, TesoreriaAccess

ACTIONS = ("add", "edit", "void")
EVENT_CATEGORY = "Inscripciones a eventos"


def is_tesoreria_module_live():
    """Antes del lanzamiento (flag «tesoreria_module») solo la ve el Super Admin.
    Si el flag no existe (entorno sin migrar) se comporta como activo."""
    from apps.core.models import FeatureFlag

    flag = FeatureFlag.objects.filter(key="tesoreria_module").first()
    return flag.is_active if flag else True


def tesoreria_permissions(user):
    """{"add", "edit", "void"} si puede entrar a la tesorería; None si no."""
    if not user or not user.is_authenticated or not user.is_active:
        return None
    if user.is_superuser:
        return {action: True for action in ACTIONS}
    access = TesoreriaAccess.objects.filter(user=user).first()
    if access is None or not is_tesoreria_module_live():
        return None
    return {action: getattr(access, f"can_{action}") for action in ACTIONS}


def can(user, action):
    allowed = tesoreria_permissions(user)
    return bool(allowed and allowed[action])


class TesoreriaPermission(permissions.BasePermission):
    """Entrar exige acceso. Cada vista declara en `required` qué permiso pide
    cada acción (o método) que escribe; lo no declarado es solo lectura."""

    message = "No tienes acceso a la tesorería."

    def has_permission(self, request, view):
        allowed = tesoreria_permissions(request.user)
        if allowed is None:
            return False
        key = getattr(view, "action", None) or request.method.lower()
        needed = getattr(view, "required", {}).get(key)
        if needed:
            return allowed[needed]
        # «confirm» la valida la vista: la dueña del bolsillo puede sin otro permiso.
        return request.method in permissions.SAFE_METHODS or key == "confirm"


def account_balances(accounts=None):
    """{id de cuenta: saldo} contando solo movimientos vigentes."""
    accounts = list(Account.objects.all() if accounts is None else accounts)
    active = Movement.objects.filter(voided_at__isnull=True)

    def totals(queryset, field):
        return {row[field]: row["total"] for row in queryset.values(field).annotate(total=Sum("amount")).order_by()}

    incomes = totals(active.filter(kind=Movement.Kind.INCOME), "account")
    outflows = totals(active.exclude(kind=Movement.Kind.INCOME), "account")
    transfers_in = totals(active.filter(kind=Movement.Kind.TRANSFER), "to_account")
    return {a.id: a.opening_balance + incomes.get(a.id, 0) - outflows.get(a.id, 0) + transfers_in.get(a.id, 0) for a in accounts}


def unrecorded_event_payments():
    """Pagos de inscripciones verificados que todavía no entraron a ninguna cuenta."""
    recorded = Movement.objects.filter(voided_at__isnull=True, registration__isnull=False).values("registration_id")
    return (
        EventRegistration.objects.filter(payment_status=EventRegistration.PaymentStatus.VERIFIED)
        .exclude(pk__in=recorded)
        .select_related("event")
        .order_by("event__starts_on", "created_at")
    )


@transaction.atomic
def record_event_payment(registration, account, user, amount=None, date=None):
    """Crea la entrada del pago de una inscripción (una sola vigente por inscripción)."""
    EventRegistration.objects.select_for_update().get(pk=registration.pk)
    if registration.payment_status != EventRegistration.PaymentStatus.VERIFIED:
        raise serializers.ValidationError({"detail": "El pago de esa inscripción no está verificado."})
    if Movement.objects.filter(registration=registration, voided_at__isnull=True).exists():
        raise serializers.ValidationError({"detail": "Ese pago ya está registrado en la tesorería."})
    if not account.is_active:
        raise serializers.ValidationError({"account": "Esa cuenta está inactiva."})
    amount = amount or registration.event.fee_amount
    if not amount:
        raise serializers.ValidationError({"amount": "Escribe cuánto se recibió."})
    return Movement.objects.create(
        kind=Movement.Kind.INCOME,
        date=date or timezone.localdate(),
        amount=amount,
        account=account,
        concept=f"Inscripción de {registration.name} · {registration.event.name}"[:200],
        category=EVENT_CATEGORY,
        counterparty=registration.name[:150],
        event=registration.event,
        registration=registration,
        created_by=user,
    )


def void_movement(movement, user, reason):
    movement.voided_at = timezone.now()
    movement.voided_by = user
    movement.void_reason = reason[:200]
    movement.save(update_fields=["voided_at", "voided_by", "void_reason", "updated_at"])


def void_event_payment(registration, user, reason):
    """El pago dejó de ser válido: su entrada se anula (queda en el historial)."""
    for movement in Movement.objects.filter(registration=registration, voided_at__isnull=True):
        void_movement(movement, user, reason)
