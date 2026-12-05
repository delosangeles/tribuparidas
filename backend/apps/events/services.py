"""Cruce de inscritos con los emprendimientos y cuentas de la página."""

import re
import unicodedata

from django.contrib.auth import get_user_model

from apps.businesses.models import Business


def normalize_text(value):
    value = unicodedata.normalize("NFKD", value or "").encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]", "", value)


def phone_tail(value):
    """Últimos 10 dígitos: iguala '+57 311 295 6552' con '3112956552'."""
    return re.sub(r"\D", "", value or "")[-10:]


def match_participant(brand_name, phone):
    """(business, user) más probables. Prioridad del emprendimiento: nombre
    igual > nombre contenido > mismo WhatsApp. La cuenta, por WhatsApp."""
    tail = phone_tail(phone)
    brand = normalize_text(brand_name)
    user = None
    if len(tail) == 10:
        user = next(
            (u for u in get_user_model().objects.filter(merged_into__isnull=True).exclude(whatsapp="").only("id", "whatsapp") if phone_tail(u.whatsapp) == tail),
            None,
        )

    exact, contained, by_phone = [], [], []
    for business in Business.objects.only("id", "name", "whatsapp"):
        name = normalize_text(business.name)
        if brand and name == brand:
            exact.append(business)
        elif len(brand) >= 4 and len(name) >= 4 and (brand in name or name in brand):
            contained.append(business)
        elif len(tail) == 10 and phone_tail(business.whatsapp) == tail:
            by_phone.append(business)
    for group in (exact, contained, by_phone):
        if len(group) == 1:
            return group[0], user
        if group:
            # Varias coincidencias: la del mismo WhatsApp, si la hay.
            same_phone = [b for b in group if phone_tail(b.whatsapp) == tail]
            return (same_phone[0] if len(same_phone) == 1 else None), user
    return None, user


# ---------------------------------------------------------------------------
# Lanzamiento, inscripciones y mensajes de WhatsApp
# ---------------------------------------------------------------------------

DEFAULT_WHATSAPP_TEMPLATES = {
    "received": "Hola {nombre}, recibimos tu inscripción a {evento}. Pronto te confirmamos. Puedes revisarla o editarla aquí: {enlace}",
    "approved": "Hola {nombre}, tu inscripción a {evento} fue aprobada. ¡Te esperamos! {enlace}",
    "missing_proof": "Hola {nombre}, para confirmar tu cupo en {evento} nos falta tu comprobante de pago. Puedes subirlo aquí: {enlace}",
    "rejected": "Hola {nombre}, tu inscripción a {evento} no pudo ser aprobada. Escríbenos si tienes dudas.",
}


def is_events_module_live():
    """El módulo puede estar desplegado pero oculto hasta la fecha que el Super
    Admin programe en /admin/lanzamiento (flag «events_module»). Si el flag no
    existe (entorno sin migrar) se comporta como activo, igual que el blog."""
    from apps.core.models import FeatureFlag

    flag = FeatureFlag.objects.filter(key="events_module").first()
    return flag.is_active if flag else True


def registration_link(registration):
    from django.conf import settings

    base = settings.FRONTEND_URL.rstrip("/")
    return f"{base}/eventos/{registration.event.slug}/inscripcion?token={registration.edit_token}"


def whatsapp_messages(registration):
    """Mensajes ya escritos (plantilla del evento o la predeterminada). Solo se
    arman: el equipo los envía a mano desde un enlace wa.me."""
    templates = {**DEFAULT_WHATSAPP_TEMPLATES, **{k: v for k, v in (registration.event.whatsapp_templates or {}).items() if v}}
    values = {"nombre": registration.name, "evento": registration.event.name, "enlace": registration_link(registration)}

    class _Safe(dict):
        def __missing__(self, key):  # un {marcador} desconocido se deja tal cual
            return "{" + key + "}"

    messages = {key: text.format_map(_Safe(values)) for key, text in templates.items()}
    if not registration.event.has_fee:
        messages.pop("missing_proof", None)
    return messages


def resolve_payment_status(registration):
    """Estado de pago que corresponde según la cuota del evento y el comprobante."""
    P = registration.PaymentStatus
    if not registration.event.has_fee:
        return P.NOT_REQUIRED
    if not registration.payment_proof:
        return P.MISSING
    if registration.payment_status in (P.VERIFIED, P.REJECTED):
        return registration.payment_status
    return P.UPLOADED
