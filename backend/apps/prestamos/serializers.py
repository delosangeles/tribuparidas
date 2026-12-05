from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError as DjangoValidationError
from django.utils import timezone
from rest_framework import serializers

from apps.events.registration import prepare_upload

from .models import Loan, Payment, PrestamosAccess
from .services import loan_state

User = get_user_model()
MAX_AMOUNT = 10_000_000_000
MAX_INSTALLMENTS = 120
# Lo que define el plan de cuotas: solo cambia mientras no haya pagos.
PLAN_FIELDS = ("amount", "total_interest", "installments_count", "frequency", "first_due_date")


def person_name(user):
    if user is None:
        return None
    return f"{user.first_name} {user.last_name}".strip() or user.email


class PaymentSerializer(serializers.ModelSerializer):
    amount = serializers.IntegerField(min_value=1, max_value=MAX_AMOUNT)
    receipt = serializers.FileField(write_only=True, required=False)
    has_receipt = serializers.SerializerMethodField()
    submitted_by_name = serializers.SerializerMethodField()
    reviewed_by_name = serializers.SerializerMethodField()

    class Meta:
        model = Payment
        fields = [
            "id", "date", "amount", "status", "receipt", "has_receipt", "note", "review_note",
            "submitted_by_name", "reviewed_by_name", "reviewed_at", "created_at",
        ]
        read_only_fields = ["status", "review_note", "reviewed_at"]

    def get_has_receipt(self, obj):
        return bool(obj.receipt)

    def get_submitted_by_name(self, obj):
        return person_name(obj.submitted_by)

    def get_reviewed_by_name(self, obj):
        return person_name(obj.reviewed_by)

    def validate_date(self, value):
        if value > timezone.localdate():
            raise serializers.ValidationError("La fecha no puede ser futura.")
        return value

    def validate_receipt(self, value):
        try:
            return prepare_upload(value)  # valida el contenido y le pone nombre aleatorio
        except DjangoValidationError as error:
            raise serializers.ValidationError(error.messages[0]) from error


class BorrowerLoanSerializer(serializers.ModelSerializer):
    """Lo que ve la persona que recibió el préstamo (sin notas internas ni nombres del equipo)."""

    total = serializers.IntegerField(read_only=True)

    class Meta:
        model = Loan
        fields = ["id", "concept", "amount", "total_interest", "total", "installments_count", "frequency", "disbursed_on"]

    def to_representation(self, obj):
        data = {**super().to_representation(obj), **loan_state(obj)}
        payments = PaymentSerializer(obj.payments.all(), many=True).data
        for payment in payments:
            payment.pop("submitted_by_name")
            payment.pop("reviewed_by_name")
        data["payments"] = payments
        return data


class LoanSerializer(serializers.ModelSerializer):
    """Vista de quien administra."""

    total = serializers.IntegerField(read_only=True)
    borrower = serializers.PrimaryKeyRelatedField(queryset=User.objects.all(), allow_null=True, required=False)
    borrower_name = serializers.CharField(max_length=150, required=False, allow_blank=True)
    borrower_email = serializers.CharField(source="borrower.email", read_only=True, default=None)
    amount = serializers.IntegerField(min_value=1, max_value=MAX_AMOUNT)
    total_interest = serializers.IntegerField(min_value=0, max_value=MAX_AMOUNT, required=False)
    installments_count = serializers.IntegerField(min_value=1, max_value=MAX_INSTALLMENTS)
    created_by_name = serializers.SerializerMethodField()
    voided_by_name = serializers.SerializerMethodField()

    class Meta:
        model = Loan
        fields = [
            "id", "borrower", "borrower_name", "borrower_email", "concept", "amount", "total_interest", "total",
            "installments_count", "frequency", "disbursed_on", "first_due_date", "notes", "created_by_name",
            "voided_at", "voided_by_name", "void_reason",
        ]
        read_only_fields = ["voided_at", "void_reason"]

    def get_created_by_name(self, obj):
        return person_name(obj.created_by)

    def get_voided_by_name(self, obj):
        return person_name(obj.voided_by)

    def validate_borrower(self, value):
        unchanged = self.instance is not None and value == self.instance.borrower
        if value and not unchanged and (not value.is_active or value.account_type == "portal"):
            raise serializers.ValidationError("Debe ser una cuenta activa de la página.")
        return value

    def validate_disbursed_on(self, value):
        if value > timezone.localdate():
            raise serializers.ValidationError("La fecha de entrega no puede ser futura.")
        return value

    def validate(self, attrs):
        def current(name):
            return attrs[name] if name in attrs else getattr(self.instance, name, None)

        borrower = current("borrower")
        if not (current("borrower_name") or "").strip():
            if not borrower:
                raise serializers.ValidationError({"borrower_name": "Escribe a quién se le presta."})
            attrs["borrower_name"] = person_name(borrower)[:150]
        if current("first_due_date") < current("disbursed_on"):
            raise serializers.ValidationError({"first_due_date": "La primera cuota no puede ser antes de la entrega."})
        count, amount = current("installments_count"), current("amount")
        if amount < count:
            raise serializers.ValidationError({"installments_count": "Son demasiadas cuotas para ese monto."})
        return attrs

    def to_representation(self, obj):
        data = {**super().to_representation(obj), **loan_state(obj)}
        if self.context.get("detail"):
            data["payments"] = PaymentSerializer(obj.payments.all(), many=True).data
        else:
            data.pop("installments")
        return data


class AccessSerializer(serializers.ModelSerializer):
    name = serializers.SerializerMethodField()
    email = serializers.CharField(source="user.email", read_only=True)

    class Meta:
        model = PrestamosAccess
        fields = ["user", "name", "email", "can_add", "can_approve", "can_edit", "can_void"]
        read_only_fields = ["user"]

    def get_name(self, obj):
        return person_name(obj.user)
