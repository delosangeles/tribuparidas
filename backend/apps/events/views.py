from django.contrib.auth import get_user_model
from django.db import transaction
from django.db.models import Count, Q
from django.utils import timezone
from rest_framework import serializers, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied
from rest_framework.response import Response

from apps.access.services import ALL, events_scope, module_permission
from apps.tesoreria.serializers import TreasuryPaymentSerializer
from apps.tesoreria.services import can as tesoreria_can
from apps.tesoreria.services import record_event_payment, void_event_payment

from .models import ATTENDANCE_CODES, ATTENDANCE_OPTIONS, Event, EventField, EventRegistration
from .registration import clean_team_entry
from .services import normalize_text, resolve_payment_status, whatsapp_messages
from .stats import event_stats
from .summary import event_summary

# Equipo admin (is_staff) = todo. Una madrina con el módulo «eventos» hace solo las
# acciones que tenga marcadas y solo en los eventos que le asignaron (`apps/access`).
EventsPermission = module_permission(
    "eventos",
    {"list": "view", "retrieve": "view", "stats": "view", "summary": "view", "add_person": "edit", "find_members": "edit", "create": "add", "update": "edit", "partial_update": "edit", "destroy": "delete", "reorder_fields": "edit"},
)
EventFieldsPermission = module_permission(
    "eventos",
    {"list": "view", "retrieve": "view", "create": "edit", "update": "edit", "partial_update": "edit", "destroy": "edit"},
)
RegistrationsPermission = module_permission(
    "eventos",
    {
        "list": "view", "retrieve": "view", "partial_update": "edit", "destroy": "delete",
        "edit_person": "edit", "approve": "approve", "reject": "approve", "verify_payment": "approve", "reject_payment": "approve",
    },
)


def scope_to_events(queryset, user, lookup):
    """Deja solo lo de los eventos que la persona puede administrar."""
    scope = events_scope(user)
    if scope is None:
        return queryset.none()
    return queryset if scope == ALL else queryset.filter(**{f"{lookup}__in": scope})


class AdminEventSerializer(serializers.ModelSerializer):
    participants_count = serializers.IntegerField(read_only=True)
    linked_count = serializers.IntegerField(read_only=True)
    registrations_count = serializers.IntegerField(read_only=True)
    pending_count = serializers.IntegerField(read_only=True)
    memories_pending = serializers.IntegerField(read_only=True)

    class Meta:
        model = Event
        fields = [
            "id", "name", "kind", "short_label", "label", "slug", "starts_on", "ends_on", "location", "description",
            "registration_open", "has_fee", "fee_amount", "payment_info", "whatsapp_templates", "show_memories", "recap", "memories_visibility",
            "participants_count", "linked_count", "registrations_count", "pending_count", "memories_pending",
        ]
        read_only_fields = ["slug"]

    def validate(self, attrs):
        starts = attrs.get("starts_on", getattr(self.instance, "starts_on", None))
        ends = attrs.get("ends_on", getattr(self.instance, "ends_on", None))
        if starts and ends and ends < starts:
            raise serializers.ValidationError({"ends_on": "La fecha final no puede ser anterior a la inicial."})
        if attrs.get("has_fee") is False:
            attrs["fee_amount"] = None
        return attrs


class AdminEventViewSet(viewsets.ModelViewSet):
    """/api/admin/events/ — eventos con sus conteos. Solo el equipo admin."""

    permission_classes = [EventsPermission]
    serializer_class = AdminEventSerializer
    pagination_class = None

    def get_queryset(self):
        return scope_to_events(Event.objects.all(), self.request.user, "id").annotate(
            participants_count=Count("participants", distinct=True),
            linked_count=Count("participants", filter=Q(participants__business__isnull=False), distinct=True),
            registrations_count=Count("registrations", distinct=True),
            pending_count=Count("registrations", filter=Q(registrations__status=EventRegistration.Status.PENDING), distinct=True),
            memories_pending=Count("memories", filter=Q(memories__status="pending"), distinct=True),
        )

    def perform_create(self, serializer):
        # Una madrina limitada a ciertos eventos no crea eventos nuevos (no los vería).
        if events_scope(self.request.user) != ALL:
            raise PermissionDenied("Solo quien administra todos los eventos puede crear uno nuevo.")
        serializer.save(created_by=self.request.user)

    def perform_update(self, serializer):
        had_fee = serializer.instance.has_fee
        event = serializer.save()
        if event.has_fee != had_fee:  # cambió la cuota: se recalcula el estado de pago de lo ya inscrito
            for registration in event.registrations.all():
                registration.event = event
                registration.payment_status = resolve_payment_status(registration)
                registration.save(update_fields=["payment_status", "updated_at"])

    @action(detail=True, methods=["get"])
    def stats(self, request, pk=None):
        return Response(event_stats(self.get_object()))

    @action(detail=True, methods=["get"])
    def summary(self, request, pk=None):
        """Listas por grupo (p. ej. sede) y totales de los campos numéricos.
        Query: group_by=<id campo>, filter_field=<id campo>, filter_values=<opción> (repetible), only_approved=1."""
        event = self.get_object()
        params = request.query_params
        fields = {str(f.id): f for f in event.fields.all()}

        def pick(key):
            raw = params.get(key)
            if not raw:
                return None
            if raw not in fields:
                raise serializers.ValidationError({key: "Ese campo no es de este evento."})
            return fields[raw]

        data = event_summary(
            event,
            group_field=pick("group_by"),
            filter_field=pick("filter_field"),
            filter_values=params.getlist("filter_values"),
            only_approved=params.get("only_approved") in ("1", "true"),
        )
        return Response(data)

    @action(detail=True, methods=["get"], url_path="find-members")
    def find_members(self, request, pk=None):
        """Busca usuarias de la página por nombre, correo o WhatsApp para agregarlas al evento."""
        event = self.get_object()
        text = (request.query_params.get("q") or "").strip()
        if len(text) < 2:
            return Response([])
        # Sin tildes ni mayúsculas, y cada palabra debe aparecer en nombre, apellido o correo («maria pe» encuentra a María Pérez).
        words = normalize_text(text).split()
        digits = "".join(ch for ch in text if ch.isdigit())
        taken = set(event.registrations.exclude(user=None).values_list("user_id", flat=True))
        found = []
        for u in get_user_model().objects.filter(is_active=True, account_type="member").order_by("first_name", "last_name"):
            haystack = normalize_text(f"{u.first_name} {u.last_name} {u.email}")
            by_phone = len(digits) >= 3 and digits in "".join(ch for ch in u.whatsapp if ch.isdigit())
            if by_phone or all(w in haystack for w in words):
                found.append(u)
            if len(found) == 10:
                break
        users = found
        return Response([
            {"id": u.id, "name": u.get_full_name(), "whatsapp": u.whatsapp, "already": u.id in taken} for u in users
        ])

    @action(detail=True, methods=["post"], url_path="add-person")
    def add_person(self, request, pk=None):
        """El equipo agrega a alguien sin que llene el formulario (queda aprobada).
        Body: {"name", "whatsapp"?, "answers": {"<id campo>": valor}}."""
        event = self.get_object()
        member = None
        if request.data.get("user"):
            # Nombre y WhatsApp salen de la cuenta de la página, no de lo que mande el navegador.
            member = get_user_model().objects.filter(pk=request.data.get("user"), is_active=True, account_type="member").first()
            if member is None:
                raise serializers.ValidationError({"user": "Esa persona no está en la página."})
            if event.registrations.filter(user=member).exists():
                raise serializers.ValidationError({"user": f"{member.get_full_name()} ya está inscrita en este evento."})
            payload = {"answers": request.data.get("answers"), "name": member.get_full_name(), "whatsapp": ""}
        else:
            payload = request.data
        data = clean_team_entry(event, payload)
        if member:
            data["whatsapp"] = member.whatsapp
        registration = EventRegistration(
            event=event, user=member, name=data["name"], whatsapp=data["whatsapp"], answers=data["answers"],
            status=EventRegistration.Status.APPROVED, admin_notes="Agregada por el equipo.",
            reviewed_by=request.user, reviewed_at=timezone.now(),
        )
        registration.payment_status = resolve_payment_status(registration)
        registration.save()
        return Response({"id": registration.id}, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["post"], url_path="fields/reorder")
    def reorder_fields(self, request, pk=None):
        """Body: {"ids": [3, 1, 2]} — guarda el orden completo del formulario."""
        event = self.get_object()
        ids = request.data.get("ids")
        valid = set(event.fields.values_list("id", flat=True))
        if not isinstance(ids, list) or set(ids) != valid or len(ids) != len(valid):
            return Response({"ids": "Envía todos los campos del evento, una sola vez cada uno."}, status=status.HTTP_400_BAD_REQUEST)
        with transaction.atomic():
            for position, field_id in enumerate(ids):
                EventField.objects.filter(pk=field_id).update(order=position)
        return Response(AdminEventFieldSerializer(event.fields.all(), many=True).data)


class AdminEventFieldSerializer(serializers.ModelSerializer):
    class Meta:
        model = EventField
        fields = ["id", "event", "label", "kind", "options", "required", "help_text", "order", "is_active"]

    def validate_event(self, value):
        if self.instance and value != self.instance.event:
            raise serializers.ValidationError("No se puede mover un campo a otro evento.")
        user = self.context["request"].user
        if not scope_to_events(Event.objects.filter(pk=value.pk), user, "id").exists():
            raise serializers.ValidationError("No tienes acceso a ese evento.")
        return value

    def validate(self, attrs):
        kind = attrs.get("kind", getattr(self.instance, "kind", None))
        options = attrs.get("options", getattr(self.instance, "options", []))
        if kind in (EventField.Kind.CHOICE, EventField.Kind.MULTI):
            clean = [str(o).strip() for o in (options or []) if str(o).strip()]
            if len(clean) < 2 or len(set(clean)) != len(clean):
                raise serializers.ValidationError({"options": "Agrega al menos dos opciones distintas."})
            attrs["options"] = clean
        elif kind == EventField.Kind.ATTENDANCE:
            attrs["options"] = list(ATTENDANCE_OPTIONS)
            event = attrs.get("event", getattr(self.instance, "event", None))
            others = EventField.objects.filter(event=event, kind=kind).exclude(pk=getattr(self.instance, "pk", None))
            if others.exists():
                raise serializers.ValidationError({"kind": "Este evento ya tiene su pregunta de asistencia."})
        else:
            attrs["options"] = []
        return attrs

    def create(self, validated_data):
        if "order" not in self.initial_data:
            last = EventField.objects.filter(event=validated_data["event"]).order_by("-order").values_list("order", flat=True).first()
            validated_data["order"] = 0 if last is None else last + 1
        return super().create(validated_data)


class AdminEventFieldViewSet(viewsets.ModelViewSet):
    """/api/admin/event-fields/?event=<id> — constructor del formulario."""

    permission_classes = [EventFieldsPermission]
    serializer_class = AdminEventFieldSerializer
    pagination_class = None

    def get_queryset(self):
        queryset = scope_to_events(EventField.objects.all(), self.request.user, "event_id")
        event = self.request.query_params.get("event")
        return queryset.filter(event_id=event) if event else queryset


class AdminRegistrationSerializer(serializers.ModelSerializer):
    event_name = serializers.CharField(source="event.name", read_only=True)
    user_email = serializers.CharField(source="user.email", read_only=True, default=None)
    payment_proof = serializers.SerializerMethodField()
    answers_display = serializers.SerializerMethodField()
    whatsapp_phone = serializers.SerializerMethodField()
    whatsapp_messages = serializers.SerializerMethodField()
    attendance = serializers.SerializerMethodField()

    class Meta:
        model = EventRegistration
        fields = [
            "id", "event", "event_name", "attendance", "user", "user_email", "name", "whatsapp", "whatsapp_phone", "status",
            "payment_status", "payment_proof", "answers_display", "admin_notes", "whatsapp_messages",
            "reviewed_at", "created_at", "updated_at",
        ]
        read_only_fields = [f for f in fields if f != "admin_notes"]

    def get_payment_proof(self, obj):
        if not obj.payment_proof:
            return None
        request = self.context.get("request")
        url = obj.payment_proof.url
        return request.build_absolute_uri(url) if request else url

    def get_answers_display(self, obj):
        """Respuestas con la etiqueta actual de cada campo (los campos borrados se omiten)."""
        fields = self.context.get("fields_by_event", {}).get(obj.event_id)
        if fields is None:
            fields = list(obj.event.fields.all())
        files = {f.field_id: f.file for f in obj.files.all()}
        request = self.context.get("request")
        rows = []
        for field in fields:
            if field.kind == EventField.Kind.FILE:
                file = files.get(field.id)
                value = (request.build_absolute_uri(file.url) if request else file.url) if file else None
            else:
                value = obj.answers.get(str(field.id))
                if isinstance(value, dict):  # opción tomada del sistema: se muestra su nombre
                    value = value.get("name")
            rows.append({"field": field.id, "label": field.label, "kind": field.kind, "value": value})
        return rows

    def get_attendance(self, obj):
        """yes | no | maybe según la pregunta de asistencia del evento; None si no la respondió o no existe."""
        fields = self.context.get("fields_by_event", {}).get(obj.event_id)
        if fields is None:
            fields = list(obj.event.fields.all())
        field = next((f for f in fields if f.kind == EventField.Kind.ATTENDANCE and f.is_active), None)
        return ATTENDANCE_CODES.get(obj.answers.get(str(field.id))) if field else None

    def get_whatsapp_phone(self, obj):
        return "".join(ch for ch in obj.whatsapp if ch.isdigit())

    def get_whatsapp_messages(self, obj):
        return whatsapp_messages(obj)


class AdminRegistrationViewSet(
    viewsets.mixins.RetrieveModelMixin,
    viewsets.mixins.ListModelMixin,
    viewsets.mixins.UpdateModelMixin,
    viewsets.mixins.DestroyModelMixin,
    viewsets.GenericViewSet,
):
    """/api/admin/event-registrations/ — bandeja de inscripciones. El admin
    aprueba o rechaza cada una y revisa a mano el comprobante de pago."""

    permission_classes = [RegistrationsPermission]
    serializer_class = AdminRegistrationSerializer
    http_method_names = ["get", "patch", "post", "delete", "head", "options"]

    def get_queryset(self):
        queryset = scope_to_events(
            EventRegistration.objects.select_related("event", "user").prefetch_related("files"), self.request.user, "event_id"
        )
        params = self.request.query_params
        for key in ("event", "status", "payment_status"):
            if params.get(key):
                queryset = queryset.filter(**{f"{key}{'_id' if key == 'event' else ''}": params[key]})
        attendance = params.get("attendance")
        if attendance and params.get("event"):
            field = EventField.objects.filter(event_id=params["event"], kind=EventField.Kind.ATTENDANCE, is_active=True).first()
            if field:
                # Se filtra en Python: una clave JSON numérica ("5") la base la toma como posición de lista.
                options = {code: label for label, code in ATTENDANCE_CODES.items()}
                answer = lambda r: (r.answers or {}).get(str(field.id))
                if attendance in options:
                    ids = [r.id for r in queryset if answer(r) == options[attendance]]
                    queryset = queryset.filter(id__in=ids)
                elif attendance == "none":  # no respondió
                    ids = [r.id for r in queryset if answer(r) not in ATTENDANCE_OPTIONS]
                    queryset = queryset.filter(id__in=ids)
        search = (params.get("search") or "").strip()
        if search:
            match = Q(name__icontains=search) | Q(whatsapp__icontains=search)
            digits = "".join(ch for ch in search if ch.isdigit())
            if len(digits) >= 3:  # el número se guarda como lo escribieron: con espacios o guiones
                match |= Q(whatsapp__iregex=r"\D*".join(digits))
            queryset = queryset.filter(match)
        return queryset

    def get_serializer_context(self):
        context = super().get_serializer_context()
        by_event = {}
        for field in EventField.objects.all():
            by_event.setdefault(field.event_id, []).append(field)
        context["fields_by_event"] = by_event
        return context

    @action(detail=True, methods=["post"], url_path="edit-person")
    def edit_person(self, request, pk=None):
        """Corrige nombre, WhatsApp o respuestas de una inscrita (p. ej. «ya no va»)."""
        registration = self.get_object()
        payload = request.data
        if registration.user_id:
            # Con cuenta en la página, el nombre y el WhatsApp son los de la cuenta: no se editan a mano.
            payload = {"answers": request.data.get("answers")}
        data = clean_team_entry(registration.event, payload, registration)
        if registration.user_id:
            data["name"], data["whatsapp"] = registration.user.get_full_name(), registration.user.whatsapp
        registration.name, registration.whatsapp, registration.answers = data["name"], data["whatsapp"], data["answers"]
        registration.save(update_fields=["name", "whatsapp", "answers", "updated_at"])
        return Response({"id": registration.id})

    def _review(self, request, new_status=None, new_payment=None, treasury=None):
        registration = self.get_object()
        if new_status:
            registration.status = new_status
        if new_payment:
            if not registration.event.has_fee:
                return Response({"detail": "Este evento no tiene cuota."}, status=status.HTTP_400_BAD_REQUEST)
            if not registration.payment_proof:
                return Response({"detail": "Todavía no hay comprobante para revisar."}, status=status.HTTP_400_BAD_REQUEST)
            registration.payment_status = new_payment
        registration.reviewed_by = request.user
        registration.reviewed_at = timezone.now()
        with transaction.atomic():  # si la tesorería rechaza el dato, el pago no queda verificado a medias
            registration.save()
            if treasury:
                record_event_payment(registration, user=request.user, **treasury)
            elif new_payment == EventRegistration.PaymentStatus.REJECTED:
                void_event_payment(registration, request.user, "Se rechazó el comprobante de la inscripción.")
        return Response(self.get_serializer(registration).data)

    @action(detail=True, methods=["post"])
    def approve(self, request, pk=None):
        return self._review(request, new_status=EventRegistration.Status.APPROVED)

    @action(detail=True, methods=["post"])
    def reject(self, request, pk=None):
        return self._review(request, new_status=EventRegistration.Status.REJECTED)

    @action(detail=True, methods=["post"], url_path="verify-payment")
    def verify_payment(self, request, pk=None):
        """Body opcional {"treasury": {"account": id, "amount": n}}: registra la
        entrada en la tesorería. Sin eso el pago queda «por registrar» allá."""
        treasury = None
        if request.data.get("treasury"):
            if not tesoreria_can(request.user, "add"):
                raise PermissionDenied("No puedes registrar dinero en la tesorería.")
            data = TreasuryPaymentSerializer(data=request.data["treasury"])
            data.is_valid(raise_exception=True)
            treasury = data.validated_data
        return self._review(request, new_payment=EventRegistration.PaymentStatus.VERIFIED, treasury=treasury)

    @action(detail=True, methods=["post"], url_path="reject-payment")
    def reject_payment(self, request, pk=None):
        return self._review(request, new_payment=EventRegistration.PaymentStatus.REJECTED)
