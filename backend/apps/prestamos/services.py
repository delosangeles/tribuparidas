"""Permisos, plan de cuotas y estado de cada préstamo."""

import calendar
from datetime import date, timedelta

from django.db import transaction
from django.utils import timezone
from rest_framework import permissions, serializers

from .models import Installment, Loan, Payment, PrestamosAccess

ACTIONS = ("add", "approve", "edit", "void")


def is_prestamos_module_live():
    """Antes del lanzamiento (flag «prestamos_module») solo la ve el Super Admin.
    Si el flag no existe (entorno sin migrar) se comporta como activo."""
    from apps.core.models import FeatureFlag

    flag = FeatureFlag.objects.filter(key="prestamos_module").first()
    return flag.is_active if flag else True


def prestamos_permissions(user):
    """{"add", "approve", "edit", "void"} si administra préstamos; None si no."""
    if not user or not user.is_authenticated or not user.is_active:
        return None
    if user.is_superuser:
        return {action: True for action in ACTIONS}
    access = PrestamosAccess.objects.filter(user=user).first()
    if access is None or not is_prestamos_module_live():
        return None
    return {action: getattr(access, f"can_{action}") for action in ACTIONS}


def own_loans(user):
    """Los préstamos que la persona puede ver como deudora."""
    if not is_prestamos_module_live() and not user.is_superuser:
        return Loan.objects.none()
    return Loan.objects.filter(borrower=user, voided_at__isnull=True)


class PrestamosPermission(permissions.BasePermission):
    """Administrar exige acceso. Cada vista declara en `required` qué permiso
    pide cada acción (o método) que escribe; lo no declarado es solo lectura."""

    message = "No tienes acceso a la administración de préstamos."

    def has_permission(self, request, view):
        allowed = prestamos_permissions(request.user)
        if allowed is None:
            return False
        key = getattr(view, "action", None) or request.method.lower()
        needed = getattr(view, "required", {}).get(key)
        if needed:
            return allowed[needed]
        return request.method in permissions.SAFE_METHODS


def add_months(day, months):
    year, month = divmod(day.month - 1 + months, 12)
    year, month = day.year + year, month + 1
    return date(year, month, min(day.day, calendar.monthrange(year, month)[1]))


def due_dates(first, frequency, count):
    if frequency == Loan.Frequency.MONTHLY:
        return [add_months(first, i) for i in range(count)]
    step = 7 if frequency == Loan.Frequency.WEEKLY else 15
    return [first + timedelta(days=step * i) for i in range(count)]


def split(total, count):
    """Partes iguales en pesos enteros; lo que sobra va en la última cuota."""
    base = total // count
    return [base] * (count - 1) + [total - base * (count - 1)]


def build_schedule(loan):
    """(Re)arma las cuotas. Solo se llama cuando no hay pagos que las usen."""
    count = loan.installments_count
    rows = zip(due_dates(loan.first_due_date, loan.frequency, count), split(loan.amount, count), split(loan.total_interest, count))
    loan.installments.all().delete()
    Installment.objects.bulk_create(
        Installment(loan=loan, number=n, due_date=due, principal=principal, interest=interest)
        for n, (due, principal, interest) in enumerate(rows, start=1)
    )


def loan_state(loan, today=None):
    """Totales y estado de cada cuota, aplicando los pagos aprobados en orden."""
    today = today or timezone.localdate()
    payments = list(loan.payments.all())
    approved = sorted((p for p in payments if p.status == Payment.Status.APPROVED), key=lambda p: (p.date, p.id))
    queue = [[p.date, p.amount] for p in approved]
    rows, index = [], 0
    for item in sorted(loan.installments.all(), key=lambda i: i.number):
        missing, paid_on = item.amount, None
        while missing and index < len(queue):
            used = min(missing, queue[index][1])
            missing -= used
            queue[index][1] -= used
            paid_on = queue[index][0]
            if not queue[index][1]:
                index += 1
        paid = item.amount - missing
        if not missing:
            status = "paid"
        elif item.due_date < today:
            status = "overdue"
        else:
            status = "partial" if paid else "pending"
        rows.append(
            {
                "id": item.id, "number": item.number, "due_date": item.due_date, "principal": item.principal,
                "interest": item.interest, "amount": item.amount, "paid": paid, "missing": missing,
                "status": status, "paid_on": paid_on if not missing else None,
                "days_late": ((paid_on if not missing else today) - item.due_date).days if (item.due_date < (paid_on if not missing else today)) else 0,
            }
        )
    paid_total = sum(p.amount for p in approved)
    balance = loan.total - paid_total
    overdue = sum(r["missing"] for r in rows if r["status"] == "overdue")
    next_due = next((r for r in rows if r["missing"]), None)
    if loan.voided_at:
        status = "voided"
    elif balance <= 0:
        status = "paid"
    else:
        status = "overdue" if overdue else "active"
    return {
        "status": status, "paid": paid_total, "balance": balance, "overdue": overdue,
        "pending_review": sum(1 for p in payments if p.status == Payment.Status.PENDING),
        "next_due_date": next_due["due_date"] if next_due and not loan.voided_at else None,
        "next_due_amount": next_due["missing"] if next_due and not loan.voided_at else None,
        "installments": rows,
    }


def lock_loan(loan_id):
    """Bloquea el préstamo mientras se revisa el saldo (evita aprobar dos veces)."""
    return Loan.objects.select_for_update().get(pk=loan_id)


def check_fits(loan, amount):
    """Un pago no puede superar lo que falta por pagar."""
    if loan.voided_at:
        raise serializers.ValidationError({"detail": "Ese préstamo está anulado."})
    paid = sum(loan.payments.filter(status=Payment.Status.APPROVED).values_list("amount", flat=True))
    balance = loan.total - paid
    if balance <= 0:
        raise serializers.ValidationError({"detail": "Ese préstamo ya está pagado."})
    if amount > balance:
        raise serializers.ValidationError({"amount": f"Supera lo que falta por pagar (${balance:,}).".replace(",", ".")})


@transaction.atomic
def review_payment(payment_id, user, status, note=""):
    payment = Payment.objects.select_for_update().get(pk=payment_id)
    if payment.status != Payment.Status.PENDING:
        raise serializers.ValidationError({"detail": "Ese pago ya fue revisado."})
    if status == Payment.Status.APPROVED:
        check_fits(lock_loan(payment.loan_id), payment.amount)
    payment.status = status
    payment.reviewed_by = user
    payment.reviewed_at = timezone.now()
    payment.review_note = note[:200]
    payment.save(update_fields=["status", "reviewed_by", "reviewed_at", "review_note", "updated_at"])
    return payment
