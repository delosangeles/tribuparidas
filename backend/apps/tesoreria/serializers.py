from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db.models import Q
from django.utils import timezone
from rest_framework import serializers

from apps.events.registration import prepare_upload

from .models import Account, BalanceConfirmation, Movement, TesoreriaAccess

User = get_user_model()
MAX_AMOUNT = 10_000_000_000


def person_name(user):
    if user is None:
        return None
    return f"{user.first_name} {user.last_name}".strip() or user.email


def team_queryset():
    """Quienes pueden entrar: Super Admin y personas autorizadas."""
    return User.objects.filter(Q(is_superuser=True) | Q(tesoreria_access__isnull=False), is_active=True).order_by("first_name", "email")


class ConfirmationSerializer(serializers.ModelSerializer):
    declared_balance = serializers.IntegerField(min_value=-MAX_AMOUNT, max_value=MAX_AMOUNT)
    difference = serializers.IntegerField(read_only=True)
    confirmed_by_name = serializers.SerializerMethodField()

    class Meta:
        model = BalanceConfirmation
        fields = ["id", "system_balance", "declared_balance", "difference", "note", "confirmed_by_name", "created_at"]
        read_only_fields = ["system_balance"]

    def get_confirmed_by_name(self, obj):
        return person_name(obj.confirmed_by)


class AccountSerializer(serializers.ModelSerializer):
    balance = serializers.SerializerMethodField()
    last_confirmation = serializers.SerializerMethodField()
    can_confirm = serializers.SerializerMethodField()
    holder = serializers.PrimaryKeyRelatedField(queryset=User.objects.all(), allow_null=True, required=False)
    opening_balance = serializers.IntegerField(min_value=0, max_value=MAX_AMOUNT, required=False)

    class Meta:
        model = Account
        fields = [
            "id", "holder_name", "holder", "entity", "kind", "reference", "opening_balance", "is_active", "notes",
            "balance", "last_confirmation", "can_confirm",
        ]

    def validate_holder(self, value):
        unchanged = self.instance is not None and value == self.instance.holder
        if value and not unchanged and not team_queryset().filter(pk=value.pk).exists():
            raise serializers.ValidationError("Esa persona primero necesita acceso a la tesorería.")
        return value

    def get_balance(self, obj):
        return self.context["balances"].get(obj.id, obj.opening_balance)

    def get_last_confirmation(self, obj):
        confirmations = list(obj.confirmations.all())
        return ConfirmationSerializer(confirmations[0]).data if confirmations else None

    def get_can_confirm(self, obj):
        return obj.holder_id == self.context["request"].user.id or self.context["permissions"]["edit"]


class MovementSerializer(serializers.ModelSerializer):
    amount = serializers.IntegerField(min_value=1, max_value=MAX_AMOUNT)
    receipt = serializers.FileField(write_only=True, required=False)
    has_receipt = serializers.SerializerMethodField()
    account_label = serializers.CharField(source="account.__str__", read_only=True)
    to_account_label = serializers.SerializerMethodField()
    event_name = serializers.CharField(source="event.name", read_only=True, default=None)
    created_by_name = serializers.SerializerMethodField()
    updated_by_name = serializers.SerializerMethodField()
    voided_by_name = serializers.SerializerMethodField()

    class Meta:
        model = Movement
        fields = [
            "id", "kind", "date", "amount", "account", "account_label", "to_account", "to_account_label", "concept",
            "category", "counterparty", "event", "event_name", "registration", "receipt", "has_receipt", "notes",
            "created_by_name", "updated_by_name", "voided_at", "voided_by_name", "void_reason", "created_at", "updated_at",
        ]
        read_only_fields = ["registration", "voided_at", "void_reason"]
        validators = []  # la unicidad por inscripción la cuida el servicio (aquí es de solo lectura)

    def get_has_receipt(self, obj):
        return bool(obj.receipt)

    def get_to_account_label(self, obj):
        return str(obj.to_account) if obj.to_account else None

    def get_created_by_name(self, obj):
        return person_name(obj.created_by)

    def get_updated_by_name(self, obj):
        return person_name(obj.updated_by)

    def get_voided_by_name(self, obj):
        return person_name(obj.voided_by)

    def validate_date(self, value):
        if value > timezone.localdate():
            raise serializers.ValidationError("La fecha no puede ser futura.")
        return value

    def validate_receipt(self, value):
        try:
            return prepare_upload(value)  # valida el contenido y le pone nombre aleatorio
        except DjangoValidationError as error:
            raise serializers.ValidationError(error.messages[0]) from error

    def validate(self, attrs):
        def current(name):
            return attrs[name] if name in attrs else getattr(self.instance, name, None)

        kind, account, to_account = current("kind"), current("account"), current("to_account")
        if self.instance and self.instance.registration_id:
            if kind != Movement.Kind.INCOME or current("event") != self.instance.event:
                raise serializers.ValidationError({"detail": "Es el pago de una inscripción: no se puede cambiar el tipo ni el evento."})
        if kind == Movement.Kind.TRANSFER:
            if not to_account:
                raise serializers.ValidationError({"to_account": "Elige a qué cuenta pasa el dinero."})
            if to_account == account:
                raise serializers.ValidationError({"to_account": "Debe ser una cuenta distinta."})
            attrs["event"] = None  # un traslado no es ingreso ni gasto del evento
        else:
            attrs["to_account"] = None
        for name in ("account", "to_account"):
            chosen = attrs.get(name)
            if chosen and not chosen.is_active and chosen != getattr(self.instance, name, None):
                raise serializers.ValidationError({name: "Esa cuenta está inactiva."})
        return attrs


class TreasuryPaymentSerializer(serializers.Serializer):
    """A dónde llegó el pago de una inscripción (al verificarlo en Eventos)."""

    account = serializers.PrimaryKeyRelatedField(queryset=Account.objects.all())
    amount = serializers.IntegerField(min_value=1, max_value=MAX_AMOUNT, required=False)


class EventPaymentSerializer(TreasuryPaymentSerializer):
    """Registrar después un pago ya verificado."""

    registration = serializers.IntegerField(min_value=1)
    date = serializers.DateField(required=False)

    def validate_date(self, value):
        if value > timezone.localdate():
            raise serializers.ValidationError("La fecha no puede ser futura.")
        return value


class AccessSerializer(serializers.ModelSerializer):
    name = serializers.SerializerMethodField()
    email = serializers.CharField(source="user.email", read_only=True)

    class Meta:
        model = TesoreriaAccess
        fields = ["user", "name", "email", "can_add", "can_edit", "can_void"]
        read_only_fields = ["user"]

    def get_name(self, obj):
        return person_name(obj.user)
