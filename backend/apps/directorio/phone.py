"""Teléfonos de contacto: se guardan en un formato único para poder encontrarlos y no repetirlos."""

import re

from rest_framework import serializers


def normalize_phone(value):
    """(texto bonito, solo dígitos con indicativo). Acepta como llegan de WhatsApp:
    «300 111 2233», «+57 300-111-2233», «573001112233», «(300) 111 22 33».
    Lanza ValidationError si no parece un número."""
    raw = str(value or "").strip()
    digits = re.sub(r"\D", "", raw)
    has_plus = raw.startswith("+") or raw.startswith("00")
    if raw.startswith("00"):
        digits = digits[2:]
    if not has_plus:
        if len(digits) == 10:  # celular o fijo colombiano con indicativo de ciudad
            digits = f"57{digits}"
        elif len(digits) == 12 and digits.startswith("57"):
            pass
        else:
            raise serializers.ValidationError("Escribe el número completo: 10 dígitos (ej. 300 123 4567) o con el código de país (+57…).")
    if not 8 <= len(digits) <= 15:
        raise serializers.ValidationError("El número no parece válido.")
    if digits.startswith("57") and len(digits) == 12:
        national = digits[2:]
        pretty = f"+57 {national[:3]} {national[3:6]} {national[6:]}"
    else:
        pretty = f"+{digits}"
    return pretty, digits
