"""API de la tesorería (/api/admin/treasury/). Todo exige acceso explícito."""

from django.contrib.auth import get_user_model
from django.db.models import Count, Q, Sum
from django.http import FileResponse, HttpResponse
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.utils.dateparse import parse_date
from rest_framework import mixins, serializers, status, viewsets
from rest_framework.decorators import action
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core.permissions import IsSuperAdmin
from apps.events.models import Event, EventRegistration

from .export import build_workbook
from .models import Account, Movement, TesoreriaAccess
from .serializers import (
    AccessSerializer,
    AccountSerializer,
    ConfirmationSerializer,
    EventPaymentSerializer,
    MovementSerializer,
    person_name,
    team_queryset,
)
from .services import (
    TesoreriaPermission,
    account_balances,
    record_event_payment,
    tesoreria_permissions,
    unrecorded_event_payments,
    void_movement,
)

User = get_user_model()


class AccountViewSet(viewsets.ModelViewSet):
    """Cuentas con su saldo. Una cuenta con movimientos no se borra: se desactiva."""

    permission_classes = [TesoreriaPermission]
    required = {"create": "edit", "update": "edit", "partial_update": "edit", "destroy": "edit"}
    serializer_class = AccountSerializer
    pagination_class = None

    def get_queryset(self):
        return Account.objects.prefetch_related("confirmations__confirmed_by")

    def get_serializer_context(self):
        return {**super().get_serializer_context(), "balances": account_balances(), "permissions": tesoreria_permissions(self.request.user)}

    def _fresh(self, response):
        """Tras escribir, el saldo se recalcula (el contexto se armó antes de guardar)."""
        account = self.get_queryset().get(pk=response.data["id"])
        response.data = self.get_serializer(account).data
        return response

    def create(self, request, *args, **kwargs):
        return self._fresh(super().create(request, *args, **kwargs))

    def update(self, request, *args, **kwargs):
        return self._fresh(super().update(request, *args, **kwargs))

    def perform_destroy(self, instance):
        if instance.movements.exists() or instance.incoming_transfers.exists():
            raise serializers.ValidationError({"detail": "Tiene movimientos: desactívala en vez de eliminarla."})
        instance.delete()

    @action(detail=True, methods=["get"])
    def confirmations(self, request, pk=None):
        rows = self.get_object().confirmations.select_related("confirmed_by")[:50]
        return Response(ConfirmationSerializer(rows, many=True).data)

    @action(detail=True, methods=["post"])
    def confirm(self, request, pk=None):
        """Quien tiene el dinero (o quien puede editar) declara cuánto hay."""
        account = self.get_object()
        if account.holder_id != request.user.id and not tesoreria_permissions(request.user)["edit"]:
            return Response({"detail": "Solo quien tiene ese dinero puede confirmar el saldo."}, status=status.HTTP_403_FORBIDDEN)
        serializer = ConfirmationSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        serializer.save(account=account, confirmed_by=request.user, system_balance=account_balances([account])[account.id])
        return Response(serializer.data, status=status.HTTP_201_CREATED)


def filter_movements(queryset, params):
    for name in ("kind", "category"):
        if params.get(name):
            queryset = queryset.filter(**{name: params[name]})
    for name in ("account", "event"):
        value = params.get(name)
        if not value:
            continue
        if not value.isdigit():
            raise serializers.ValidationError({name: "Valor no válido."})
        match = Q(**{f"{name}_id": value})
        if name == "account":
            match |= Q(to_account_id=value)
        queryset = queryset.filter(match)
    for name, lookup in (("date_from", "date__gte"), ("date_to", "date__lte")):
        if params.get(name):
            try:
                day = parse_date(params[name])
            except ValueError:
                day = None
            if day is None:
                raise serializers.ValidationError({name: "Fecha no válida."})
            queryset = queryset.filter(**{lookup: day})
    search = (params.get("search") or "").strip()
    if search:
        queryset = queryset.filter(Q(concept__icontains=search) | Q(counterparty__icontains=search) | Q(notes__icontains=search))
    return queryset


class MovementViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, mixins.CreateModelMixin, mixins.UpdateModelMixin, viewsets.GenericViewSet):
    """Entradas, salidas y traslados. No hay borrado: se anulan con motivo."""

    permission_classes = [TesoreriaPermission]
    required = {"create": "add", "update": "edit", "partial_update": "edit", "void": "void"}
    serializer_class = MovementSerializer
    parser_classes = [JSONParser, MultiPartParser, FormParser]
    http_method_names = ["get", "post", "patch", "head", "options"]
    filter_backends = []  # los filtros son los de `filter_movements`

    def get_queryset(self):
        queryset = Movement.objects.select_related("account", "to_account", "event", "created_by", "updated_by", "voided_by")
        if self.action in ("list", "export"):
            queryset = filter_movements(queryset, self.request.query_params)
        return queryset

    def perform_create(self, serializer):
        serializer.save(created_by=self.request.user)

    def perform_update(self, serializer):
        if serializer.instance.voided_at:
            raise serializers.ValidationError({"detail": "Un movimiento anulado no se puede editar."})
        serializer.save(updated_by=self.request.user)

    @action(detail=True, methods=["post"])
    def void(self, request, pk=None):
        movement = self.get_object()
        reason = str(request.data.get("reason") or "").strip()
        if movement.voided_at:
            return Response({"detail": "Ya estaba anulado."}, status=status.HTTP_400_BAD_REQUEST)
        if not reason:
            return Response({"reason": "Escribe por qué se anula."}, status=status.HTTP_400_BAD_REQUEST)
        void_movement(movement, request.user, reason)
        return Response(self.get_serializer(movement).data)

    @action(detail=True, methods=["get"])
    def receipt(self, request, pk=None):
        movement = self.get_object()
        if not movement.receipt or not movement.receipt.storage.exists(movement.receipt.name):
            return Response({"detail": "No hay comprobante."}, status=status.HTTP_404_NOT_FOUND)
        extension = movement.receipt.name.rsplit(".", 1)[-1]
        response = FileResponse(movement.receipt.open("rb"), as_attachment=True, filename=f"comprobante-{movement.pk}.{extension}")
        response["Cache-Control"] = "private, no-store"
        return response

    @action(detail=False, methods=["get"])
    def export(self, request):
        accounts = list(Account.objects.all())
        response = HttpResponse(content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
        response["Content-Disposition"] = f'attachment; filename="tesoreria-{timezone.localdate().isoformat()}.xlsx"'
        response["Cache-Control"] = "private, no-store"
        build_workbook(self.get_queryset().order_by("date", "id"), accounts, account_balances(accounts)).save(response)
        return response


class OptionsView(APIView):
    """Lo que necesitan la pantalla y sus formularios."""

    permission_classes = [TesoreriaPermission]

    def get(self, request):
        categories = Movement.objects.exclude(category="").values_list("category", flat=True).distinct().order_by("category")
        return Response(
            {
                "permissions": tesoreria_permissions(request.user),
                "team": [{"id": u.id, "name": person_name(u)} for u in team_queryset()],
                "events": list(Event.objects.values("id", "name", "starts_on")),
                "categories": list(categories),
                "pending_event_payments": unrecorded_event_payments().count(),
            }
        )


class EventPaymentsView(APIView):
    """GET: pagos verificados sin registrar. POST {registration, account, amount?, date?}."""

    permission_classes = [TesoreriaPermission]
    required = {"post": "add"}

    def get(self, request):
        return Response(
            [
                {
                    "registration": r.id,
                    "name": r.name,
                    "event": r.event_id,
                    "event_name": r.event.name,
                    "fee_amount": r.event.fee_amount,
                    "verified_at": r.reviewed_at,
                }
                for r in unrecorded_event_payments()
            ]
        )

    def post(self, request):
        data = EventPaymentSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        values = dict(data.validated_data)
        registration = get_object_or_404(EventRegistration.objects.select_related("event"), pk=values.pop("registration"))
        movement = record_event_payment(registration, user=request.user, **values)
        return Response(MovementSerializer(movement).data, status=status.HTTP_201_CREATED)


class EventsReportView(APIView):
    """Cuánto entró, cuánto salió y cuánto quedó en cada evento."""

    permission_classes = [TesoreriaPermission]

    def get(self, request):
        rows = (
            Movement.objects.filter(voided_at__isnull=True, event__isnull=False)
            .values("event_id", "event__name", "event__starts_on")
            .annotate(income=Sum("amount", filter=Q(kind="income")), expense=Sum("amount", filter=Q(kind="expense")), movements=Count("id"))
            .order_by()
        )
        report = {
            r["event_id"]: {
                "event": r["event_id"], "name": r["event__name"], "starts_on": r["event__starts_on"],
                "income": r["income"] or 0, "expense": r["expense"] or 0, "movements": r["movements"], "pending_payments": 0,
            }
            for r in rows
        }
        for registration in unrecorded_event_payments():
            event = registration.event
            row = report.setdefault(
                event.id,
                {"event": event.id, "name": event.name, "starts_on": event.starts_on, "income": 0, "expense": 0, "movements": 0, "pending_payments": 0},
            )
            row["pending_payments"] += 1
        result = sorted(report.values(), key=lambda r: (r["starts_on"], r["event"]), reverse=True)
        return Response([{**r, "balance": r["income"] - r["expense"]} for r in result])


class AccessListView(APIView):
    """Solo Super Admin: quién puede entrar a la tesorería."""

    permission_classes = [IsSuperAdmin]

    def get(self, request):
        rows = TesoreriaAccess.objects.select_related("user").order_by("user__first_name", "user__email")
        return Response(AccessSerializer(rows, many=True).data)


class AccessDetailView(APIView):
    permission_classes = [IsSuperAdmin]

    def put(self, request, user_id):
        user = get_object_or_404(User, pk=user_id)
        if user.is_superuser:
            raise serializers.ValidationError({"detail": "El Super Admin ya tiene acceso completo."})
        if not user.is_active or user.account_type == "portal":
            raise serializers.ValidationError({"detail": "Debe ser una cuenta activa de la página."})
        data = AccessSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        access, _ = TesoreriaAccess.objects.update_or_create(user=user, defaults=data.validated_data)
        return Response(AccessSerializer(access).data)

    def delete(self, request, user_id):
        TesoreriaAccess.objects.filter(user_id=user_id).delete()
        return Response(status=status.HTTP_204_NO_CONTENT)
