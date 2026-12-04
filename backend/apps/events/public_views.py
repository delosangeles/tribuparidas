"""API pública de inscripción: la usan usuarias y visitantes desde el banner de
noticias. Cada quien solo ve y edita su propia inscripción (por sesión o por el
enlace privado con token)."""

from django.db import transaction
from django.shortcuts import get_object_or_404
from rest_framework import permissions, serializers, status
from rest_framework.exceptions import NotFound
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from apps.access.services import ALL, events_scope

from .models import Event, EventRegistration, EventRegistrationFile
from .registration import clean_proof, clean_submission
from .services import is_events_module_live, resolve_payment_status
from .sources import SYSTEM_KINDS, source_choices

HONEYPOT = "website"  # campo invisible: una persona nunca lo llena


def can_preview(user, event):
    """El equipo (o la madrina del evento) ve el formulario antes del lanzamiento."""
    scope = events_scope(user)
    return scope == ALL or (scope is not None and event.id in scope)


def check_visible(user, event):
    if not is_events_module_live() and not can_preview(user, event):
        raise NotFound("Este formulario todavía no está disponible.")


def event_payload(event):
    return {
        "name": event.name,
        "slug": event.slug,
        "starts_on": event.starts_on,
        "ends_on": event.ends_on,
        "location": event.location,
        "description": event.description,
        "registration_open": event.accepts_registrations,
        "has_fee": event.has_fee,
        "fee_amount": event.fee_amount if event.has_fee else None,
        "payment_info": event.payment_info if event.has_fee else "",
    }


def registration_payload(registration, request):
    if registration is None:
        return None
    url = lambda file: request.build_absolute_uri(file.url)
    return {
        "name": registration.name,
        "whatsapp": registration.whatsapp,
        "answers": registration.answers,
        "files": {str(f.field_id): url(f.file) for f in registration.files.all()},
        "status": registration.status,
        "payment_status": resolve_payment_status(registration),
        "payment_proof": url(registration.payment_proof) if registration.payment_proof else None,
        "edit_token": registration.edit_token,
    }


def account_prefill(user):
    """Nombre y WhatsApp de la cuenta con sesión, para no volver a escribirlos.
    A un visitante nunca se le devuelven datos (ni buscando por teléfono)."""
    if not user.is_authenticated:
        return None
    return {"name": user.get_full_name().strip(), "whatsapp": user.whatsapp}


def registration_owner(registration, user):
    """De quién son los datos: la cuenta de la inscripción o, si es nueva, la de la sesión."""
    if registration is not None:
        return registration.user
    return user if user.is_authenticated else None


def page_payload(event, registration, request):
    fields = event.fields.filter(is_active=True)
    owner = registration_owner(registration, request.user)
    return {
        "event": event_payload(event),
        "fields": [
            {
                "id": f.id, "label": f.label, "kind": f.kind, "options": f.options, "required": f.required, "help_text": f.help_text,
                "choices": source_choices(f.kind, owner) if f.kind in SYSTEM_KINDS else [],
            }
            for f in fields
        ],
        "registration": registration_payload(registration, request),
        "prefill": account_prefill(request.user),
        "preview": not is_events_module_live(),
    }


def store(registration, cleaned):
    """Guarda lo ya validado. Si cambian los datos, vuelve a «pendiente»: el
    equipo debe aprobarlos otra vez. Subir solo el comprobante no cambia eso."""
    changed = bool(registration.pk) and (
        (registration.name, registration.whatsapp, registration.answers)
        != (cleaned["name"], cleaned["whatsapp"], cleaned["answers"])
        or bool(cleaned["field_files"])
    )
    registration.name = cleaned["name"]
    registration.whatsapp = cleaned["whatsapp"]
    registration.answers = cleaned["answers"]
    if changed:
        registration.status = EventRegistration.Status.PENDING
        registration.reviewed_by = None
        registration.reviewed_at = None
    if cleaned["payment_proof"]:
        registration.payment_proof = cleaned["payment_proof"]
        registration.payment_status = EventRegistration.PaymentStatus.UPLOADED
    registration.payment_status = resolve_payment_status(registration)
    registration.save()
    for field, upload in cleaned["field_files"].items():
        EventRegistrationFile.objects.update_or_create(registration=registration, field=field, defaults={"file": upload})
    return registration


class WriteThrottleMixin:
    """Limita solo los envíos, no la lectura del formulario."""

    permission_classes = [permissions.AllowAny]
    parser_classes = [MultiPartParser, FormParser, JSONParser]
    throttle_classes = [ScopedRateThrottle]

    def get_throttles(self):
        return [] if self.request.method in permissions.SAFE_METHODS else super().get_throttles()


class EventRegistrationFormView(WriteThrottleMixin, APIView):
    """GET/POST /api/events/<slug>/registration/"""

    throttle_scope = "event_register"

    def _event(self, request, slug):
        event = get_object_or_404(Event, slug=slug)
        check_visible(request.user, event)
        return event

    def _own(self, request, event):
        if not request.user.is_authenticated:
            return None
        return event.registrations.filter(user=request.user).order_by("id").first()

    def get(self, request, slug):
        event = self._event(request, slug)
        return Response(page_payload(event, self._own(request, event), request))

    def post(self, request, slug):
        event = self._event(request, slug)
        if str(request.data.get(HONEYPOT, "")).strip():
            raise serializers.ValidationError({"detail": "No pudimos recibir el formulario."})
        if not event.accepts_registrations:
            raise serializers.ValidationError({"detail": "Las inscripciones de este evento están cerradas."})
        user = request.user if request.user.is_authenticated else None
        with transaction.atomic():
            if user:
                Event.objects.select_for_update().get(pk=event.pk)  # evita la doble inscripción por doble clic
                if self._own(request, event):
                    raise serializers.ValidationError({"detail": "Ya estás inscrita en este evento. Puedes editar tu inscripción."})
            cleaned = clean_submission(event, request.data, request.FILES, owner=user)
            registration = store(EventRegistration(event=event, user=user), cleaned)
        return Response(page_payload(event, registration, request), status=status.HTTP_201_CREATED)


class EventRegistrationEditView(WriteThrottleMixin, APIView):
    """GET/PATCH /api/events/registrations/<token>/ — enlace privado de edición."""

    throttle_scope = "event_edit"

    def _registration(self, request, token):
        registration = get_object_or_404(EventRegistration.objects.select_related("event"), edit_token=token)
        check_visible(request.user, registration.event)
        return registration

    def get(self, request, token):
        registration = self._registration(request, token)
        return Response(page_payload(registration.event, registration, request))

    def patch(self, request, token):
        registration = self._registration(request, token)
        event = registration.event
        if registration.status == EventRegistration.Status.REJECTED:
            raise serializers.ValidationError({"detail": "Esta inscripción fue rechazada y ya no se puede editar."})
        data_changes = any(key in request.data for key in ("name", "whatsapp", "answers")) or any(
            key.startswith("file_") for key in request.FILES
        )
        # Con inscripciones cerradas (o el evento ya pasado) todavía se puede subir el comprobante.
        if data_changes and not event.accepts_registrations:
            raise serializers.ValidationError({"detail": "Las inscripciones están cerradas: solo puedes subir tu comprobante."})
        if data_changes:
            cleaned = clean_submission(event, request.data, request.FILES, registration, owner=registration.user)
        else:
            if "payment_proof" not in request.FILES:
                raise serializers.ValidationError({"detail": "No hay cambios para guardar."})
            cleaned = {
                "name": registration.name, "whatsapp": registration.whatsapp, "answers": registration.answers,
                "field_files": {}, "payment_proof": clean_proof(event, request.FILES["payment_proof"], registration),
            }
        with transaction.atomic():
            store(registration, cleaned)
        return Response(page_payload(event, registration, request))
