"""API de préstamos.

- /api/admin/loans/…  administración (Super Admin y personas autorizadas).
- /api/me/loans/…     la persona ve SOLO sus préstamos y sube comprobantes.
"""

from django.contrib.auth import get_user_model
from django.db import transaction
from django.db.models import Q
from django.http import FileResponse
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.utils.dateparse import parse_date
from rest_framework import mixins, serializers, status, viewsets
from rest_framework.decorators import action
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import UserRateThrottle
from rest_framework.views import APIView

from apps.core.permissions import IsSuperAdmin

from .models import Loan, Payment, PrestamosAccess
from .serializers import PLAN_FIELDS, AccessSerializer, BorrowerLoanSerializer, LoanSerializer, PaymentSerializer, person_name
from .services import (
    PrestamosPermission,
    build_schedule,
    check_fits,
    loan_state,
    lock_loan,
    own_loans,
    prestamos_permissions,
    review_payment,
)

User = get_user_model()
MAX_PENDING_PER_LOAN = 3


def with_relations(queryset):
    return queryset.select_related("borrower", "created_by", "voided_by").prefetch_related(
        "installments", "payments__submitted_by", "payments__reviewed_by"
    )


def receipt_response(payment):
    if not payment.receipt or not payment.receipt.storage.exists(payment.receipt.name):
        return Response({"detail": "No hay comprobante."}, status=status.HTTP_404_NOT_FOUND)
    extension = payment.receipt.name.rsplit(".", 1)[-1]
    response = FileResponse(payment.receipt.open("rb"), as_attachment=True, filename=f"comprobante-pago-{payment.pk}.{extension}")
    response["Cache-Control"] = "private, no-store"
    return response


class LoanViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, mixins.CreateModelMixin, mixins.UpdateModelMixin, viewsets.GenericViewSet):
    """Préstamos. No hay borrado: se anulan con motivo."""

    permission_classes = [PrestamosPermission]
    required = {"create": "add", "partial_update": "edit", "update": "edit", "void": "void", "due_dates": "edit", "add_payment": "add"}
    serializer_class = LoanSerializer
    pagination_class = None
    filter_backends = []
    http_method_names = ["get", "post", "patch", "head", "options"]
    parser_classes = [JSONParser, MultiPartParser, FormParser]

    def get_queryset(self):
        queryset = with_relations(Loan.objects.all())
        search = (self.request.query_params.get("search") or "").strip()
        if self.action == "list" and search:
            queryset = queryset.filter(Q(borrower_name__icontains=search) | Q(concept__icontains=search))
        return queryset

    def get_serializer_context(self):
        return {**super().get_serializer_context(), "detail": self.action != "list"}

    def _detail(self, pk, code=status.HTTP_200_OK):
        loan = with_relations(Loan.objects.all()).get(pk=pk)
        return Response(LoanSerializer(loan, context={"detail": True}).data, status=code)

    @transaction.atomic
    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        loan = serializer.save(created_by=request.user)
        build_schedule(loan)
        return self._detail(loan.pk, status.HTTP_201_CREATED)

    @transaction.atomic
    def update(self, request, *args, **kwargs):
        loan = lock_loan(self.get_object().pk)
        if loan.voided_at:
            raise serializers.ValidationError({"detail": "Un préstamo anulado no se puede editar."})
        serializer = self.get_serializer(loan, data=request.data, partial=kwargs.get("partial", False))
        serializer.is_valid(raise_exception=True)
        changed = [f for f in PLAN_FIELDS if f in serializer.validated_data and serializer.validated_data[f] != getattr(loan, f)]
        if changed and loan.payments.filter(status__in=[Payment.Status.APPROVED, Payment.Status.PENDING]).exists():
            raise serializers.ValidationError(
                {"detail": "Ya tiene pagos: no se puede cambiar el monto, el interés ni las cuotas. Puedes ajustar las fechas de cada cuota."}
            )
        serializer.save()
        if changed:
            build_schedule(loan)
        return self._detail(loan.pk)

    @action(detail=True, methods=["post"])
    @transaction.atomic
    def void(self, request, pk=None):
        loan = lock_loan(self.get_object().pk)
        reason = str(request.data.get("reason") or "").strip()
        if loan.voided_at:
            raise serializers.ValidationError({"detail": "Ya estaba anulado."})
        if not reason:
            raise serializers.ValidationError({"reason": "Escribe por qué se anula."})
        if loan.payments.filter(status=Payment.Status.APPROVED).exists():
            raise serializers.ValidationError({"detail": "Tiene pagos aprobados: anúlalos primero."})
        loan.voided_at, loan.voided_by, loan.void_reason = timezone.now(), request.user, reason[:200]
        loan.save(update_fields=["voided_at", "voided_by", "void_reason", "updated_at"])
        return self._detail(loan.pk)

    @action(detail=True, methods=["post"], url_path="due-dates")
    @transaction.atomic
    def due_dates(self, request, pk=None):
        """Body {"dates": {"<número de cuota>": "AAAA-MM-DD"}} — los días de pago."""
        loan = lock_loan(self.get_object().pk)
        if loan.voided_at:
            raise serializers.ValidationError({"detail": "Un préstamo anulado no se puede editar."})
        changes = request.data.get("dates")
        installments = {str(i.number): i for i in loan.installments.all()}
        if not isinstance(changes, dict) or not changes or any(k not in installments for k in changes):
            raise serializers.ValidationError({"dates": "Envía las fechas por número de cuota."})
        for number, value in changes.items():
            try:
                day = parse_date(str(value))
            except ValueError:
                day = None
            if day is None or day < loan.disbursed_on:
                raise serializers.ValidationError({"dates": f"La fecha de la cuota {number} no es válida."})
            installments[number].due_date = day
        ordered = sorted(installments.values(), key=lambda i: i.number)
        if any(later.due_date < earlier.due_date for earlier, later in zip(ordered, ordered[1:])):
            raise serializers.ValidationError({"dates": "Las fechas deben ir en orden."})
        for item in ordered:
            item.save(update_fields=["due_date", "updated_at"])
        loan.first_due_date = ordered[0].due_date
        loan.save(update_fields=["first_due_date", "updated_at"])
        return self._detail(loan.pk)

    @action(detail=True, methods=["post"], url_path="payments")
    @transaction.atomic
    def add_payment(self, request, pk=None):
        """Pago registrado por el equipo. Queda aprobado si además puede aprobar."""
        loan = lock_loan(self.get_object().pk)
        data = PaymentSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        check_fits(loan, data.validated_data["amount"])
        extra = {}
        if prestamos_permissions(request.user)["approve"]:
            extra = {"status": Payment.Status.APPROVED, "reviewed_by": request.user, "reviewed_at": timezone.now()}
        data.save(loan=loan, submitted_by=request.user, **extra)
        return self._detail(loan.pk, status.HTTP_201_CREATED)


class PaymentViewSet(viewsets.GenericViewSet):
    """Revisión de pagos: aprobar, rechazar, anular y ver comprobante."""

    permission_classes = [PrestamosPermission]
    required = {"approve": "approve", "reject": "approve", "void": "void"}
    queryset = Payment.objects.select_related("loan")

    def _loan(self, payment):
        loan = with_relations(Loan.objects.all()).get(pk=payment.loan_id)
        return Response(LoanSerializer(loan, context={"detail": True}).data)

    @action(detail=True, methods=["post"])
    def approve(self, request, pk=None):
        return self._loan(review_payment(self.get_object().pk, request.user, Payment.Status.APPROVED))

    @action(detail=True, methods=["post"])
    def reject(self, request, pk=None):
        note = str(request.data.get("note") or "").strip()
        if not note:
            raise serializers.ValidationError({"note": "Explica por qué se rechaza: la persona lo verá."})
        return self._loan(review_payment(self.get_object().pk, request.user, Payment.Status.REJECTED, note))

    @action(detail=True, methods=["post"])
    @transaction.atomic
    def void(self, request, pk=None):
        payment = self.get_object()
        lock_loan(payment.loan_id)
        payment.refresh_from_db()
        reason = str(request.data.get("reason") or "").strip()
        if payment.status != Payment.Status.APPROVED:
            raise serializers.ValidationError({"detail": "Solo se anula un pago aprobado."})
        if not reason:
            raise serializers.ValidationError({"reason": "Escribe por qué se anula."})
        payment.status, payment.review_note = Payment.Status.VOIDED, reason[:200]
        payment.reviewed_by, payment.reviewed_at = request.user, timezone.now()
        payment.save(update_fields=["status", "review_note", "reviewed_by", "reviewed_at", "updated_at"])
        return self._loan(payment)

    @action(detail=True, methods=["get"])
    def receipt(self, request, pk=None):
        return receipt_response(self.get_object())


class SummaryView(APIView):
    permission_classes = [PrestamosPermission]

    def get(self, request):
        totals = {"lent": 0, "interest": 0, "collected": 0, "balance": 0, "overdue": 0, "active": 0, "pending_review": 0}
        for loan in with_relations(Loan.objects.filter(voided_at__isnull=True)):
            state = loan_state(loan)
            totals["lent"] += loan.amount
            totals["interest"] += loan.total_interest
            totals["collected"] += state["paid"]
            totals["balance"] += state["balance"]
            totals["overdue"] += state["overdue"]
            totals["active"] += state["balance"] > 0
            totals["pending_review"] += state["pending_review"]
        return Response({"permissions": prestamos_permissions(request.user), **totals})


class PeopleView(APIView):
    """Buscar a quién se le presta (para enlazar su cuenta)."""

    permission_classes = [PrestamosPermission]
    required = {"get": "add"}

    def get(self, request):
        search = (request.query_params.get("search") or "").strip()
        if len(search) < 2:
            return Response([])
        users = User.objects.filter(is_active=True).exclude(account_type="portal")
        for word in search.split()[:4]:
            users = users.filter(Q(first_name__icontains=word) | Q(last_name__icontains=word) | Q(email__icontains=word))
        return Response([{"id": u.id, "name": person_name(u), "email": u.email} for u in users.order_by("first_name", "email")[:10]])


class AccessListView(APIView):
    """Solo Super Admin: quién administra préstamos."""

    permission_classes = [IsSuperAdmin]

    def get(self, request):
        rows = PrestamosAccess.objects.select_related("user").order_by("user__first_name", "user__email")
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
        access, _ = PrestamosAccess.objects.update_or_create(user=user, defaults=data.validated_data)
        return Response(AccessSerializer(access).data)

    def delete(self, request, user_id):
        PrestamosAccess.objects.filter(user_id=user_id).delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class ReceiptUploadThrottle(UserRateThrottle):
    scope = "loan_payment"


class MyLoansView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        return Response(BorrowerLoanSerializer(with_relations(own_loans(request.user)), many=True).data)


class MyPaymentView(APIView):
    """La persona reporta un pago con su comprobante; queda por revisar."""

    permission_classes = [IsAuthenticated]
    parser_classes = [MultiPartParser, FormParser]

    def get_throttles(self):
        return [ReceiptUploadThrottle()]

    @transaction.atomic
    def post(self, request, pk):
        loan = get_object_or_404(own_loans(request.user), pk=pk)
        loan = lock_loan(loan.pk)
        data = PaymentSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        if not data.validated_data.get("receipt"):
            raise serializers.ValidationError({"receipt": "Sube la foto o el PDF del comprobante."})
        if loan.payments.filter(status=Payment.Status.PENDING).count() >= MAX_PENDING_PER_LOAN:
            raise serializers.ValidationError({"detail": "Ya tienes varios comprobantes por revisar. Espera la respuesta del equipo."})
        check_fits(loan, data.validated_data["amount"])
        data.save(loan=loan, submitted_by=request.user)
        loan = with_relations(Loan.objects.all()).get(pk=loan.pk)
        return Response(BorrowerLoanSerializer(loan).data, status=status.HTTP_201_CREATED)


class MyReceiptView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, pk):
        return receipt_response(get_object_or_404(Payment, pk=pk, loan__in=own_loans(request.user)))
