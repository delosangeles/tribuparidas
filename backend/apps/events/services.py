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
            (u for u in get_user_model().objects.exclude(whatsapp="").only("id", "whatsapp") if phone_tail(u.whatsapp) == tail),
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
