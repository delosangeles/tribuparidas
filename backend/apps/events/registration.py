"""Validación y guardado de lo que envía una persona en el formulario público
de inscripción (usuaria o visitante). Nada de esto confía en el navegador."""

import json
import uuid
from datetime import date

from django.core.exceptions import ValidationError as DjangoValidationError
from PIL import Image
from rest_framework import serializers

from apps.core.validators import validate_image_file, validate_pdf_file, validate_phone_with_country_code

from .models import ATTENDANCE_OPTIONS, EventField
from .sources import SYSTEM_KINDS, source_queryset

IMAGE_EXTENSIONS = {"JPEG": "jpg", "PNG": "png", "WEBP": "webp"}
MAX_TEXT = {EventField.Kind.TEXT: 300, EventField.Kind.TEXTAREA: 3000}


def prepare_upload(file):
    """Valida por el contenido real (no por lo que declare el navegador) y le
    pone un nombre aleatorio: los comprobantes no deben poder adivinarse."""
    head = file.read(5)
    file.seek(0)
    if head == b"%PDF-":
        file.name = f"{uuid.uuid4().hex}.pdf"
        validate_pdf_file(file)
        return file
    validate_image_file(file)
    try:
        with Image.open(file) as image:
            extension = IMAGE_EXTENSIONS.get(image.format)
            image.verify()
    except Exception as error:  # Pillow lanza varios tipos según el daño
        raise DjangoValidationError("El archivo debe ser una imagen (JPG, PNG, WEBP) o un PDF.") from error
    finally:
        file.seek(0)
    if not extension:
        raise DjangoValidationError("El archivo debe ser una imagen (JPG, PNG, WEBP) o un PDF.")
    file.name = f"{uuid.uuid4().hex}.{extension}"
    return file


def clean_phone(value):
    value = " ".join(str(value or "").split())[:30]
    digits = "".join(ch for ch in value if ch.isdigit())
    if len(digits) == 10 and digits.startswith("3"):  # celular colombiano sin indicativo
        value = f"+57 {value}"
    validate_phone_with_country_code(value)
    return value


def _clean_system_value(field, value, owner, previous):
    """Se guarda {"id", "name"}: el nombre queda aunque el registro cambie o se borre."""
    raw = value.get("id") if isinstance(value, dict) else value
    try:
        chosen = int(str(raw))
    except ValueError as error:
        raise DjangoValidationError("Elige una opción de la lista.") from error
    if isinstance(previous, dict) and previous.get("id") == chosen:
        return previous  # lo ya guardado se respeta aunque después deje de estar disponible
    item = source_queryset(field.kind, owner).filter(pk=chosen).first()
    if item is None:
        if field.kind == EventField.Kind.MY_BUSINESS:
            raise DjangoValidationError("Elige un emprendimiento aprobado del que seas dueña.")
        raise DjangoValidationError("Elige una opción de la lista.")
    return {"id": item.pk, "name": item.name}


def _clean_value(field, value, owner=None, previous=None):
    """Devuelve el valor limpio, o None si viene vacío."""
    K = EventField.Kind
    if value is None or value == "" or value == []:
        return None
    if field.kind in SYSTEM_KINDS:
        return _clean_system_value(field, value, owner, previous)
    if field.kind == K.YES_NO:
        if not isinstance(value, bool):
            raise DjangoValidationError("Responde sí o no.")
        return value
    if field.kind == K.ATTENDANCE:
        if value not in ATTENDANCE_OPTIONS:
            raise DjangoValidationError("Elige una de las opciones.")
        return value
    if field.kind == K.CHOICE:
        if value not in field.options:
            raise DjangoValidationError("Elige una de las opciones.")
        return value
    if field.kind == K.MULTI:
        if not isinstance(value, list) or any(v not in field.options for v in value):
            raise DjangoValidationError("Elige entre las opciones.")
        return [option for option in field.options if option in value]
    if field.kind == K.NUMBER:
        try:
            number = int(str(value).strip())
        except ValueError as error:
            raise DjangoValidationError("Escribe un número entero.") from error
        if not 0 <= number <= 100000:
            raise DjangoValidationError("El número está fuera de rango.")
        return number
    if field.kind == K.DATE:
        try:
            return date.fromisoformat(str(value)).isoformat()
        except ValueError as error:
            raise DjangoValidationError("Escribe una fecha válida.") from error
    if not isinstance(value, str):
        raise DjangoValidationError("Respuesta no válida.")
    text = value.strip()
    if len(text) > MAX_TEXT[field.kind]:
        raise DjangoValidationError(f"Máximo {MAX_TEXT[field.kind]} caracteres.")
    return text or None


def clean_proof(event, proof, registration=None):
    if not event.has_fee:
        raise serializers.ValidationError({"payment_proof": "Este evento no tiene cuota."})
    if registration and registration.payment_status == registration.PaymentStatus.VERIFIED:
        raise serializers.ValidationError({"payment_proof": "Tu pago ya fue verificado."})
    try:
        return prepare_upload(proof)
    except DjangoValidationError as error:
        raise serializers.ValidationError({"payment_proof": error.messages[0]}) from error


def clean_submission(event, data, files, registration=None, owner=None):
    """Devuelve {name, whatsapp, answers, field_files, payment_proof} o lanza
    serializers.ValidationError con los errores por campo."""
    errors = {}
    name = str(data.get("name", registration.name if registration else "")).strip()[:200]
    if not name:
        errors["name"] = "Escribe tu nombre."
    whatsapp = ""
    try:
        whatsapp = clean_phone(data.get("whatsapp", registration.whatsapp if registration else ""))
        if not whatsapp:
            errors["whatsapp"] = "Escribe tu WhatsApp."
    except DjangoValidationError as error:
        errors["whatsapp"] = error.messages[0]

    raw = data.get("answers")
    if raw is None:
        raw = dict(registration.answers) if registration else {}
    elif isinstance(raw, str):
        try:
            raw = json.loads(raw or "{}")
        except ValueError:
            raw = None
    if not isinstance(raw, dict):
        raise serializers.ValidationError({"answers": "Formato de respuestas no válido."})

    # Se conservan las respuestas de campos que el equipo ocultó después.
    answers = dict(registration.answers) if registration else {}
    field_files = {}
    already_uploaded = set(registration.files.values_list("field_id", flat=True)) if registration else set()
    for field in event.fields.filter(is_active=True):
        key = str(field.id)
        try:
            if field.kind == EventField.Kind.FILE:
                upload = files.get(f"file_{field.id}")
                if upload:
                    field_files[field] = prepare_upload(upload)
                elif field.required and field.id not in already_uploaded:
                    raise DjangoValidationError("Sube el archivo.")
                continue
            value = _clean_value(field, raw.get(key), owner, answers.get(key))
            if value is None:
                if field.required:
                    if field.kind == EventField.Kind.MY_BUSINESS and owner is None:
                        raise DjangoValidationError("Inicia sesión con la cuenta dueña del emprendimiento.")
                    if field.kind == EventField.Kind.MY_BUSINESS and not source_queryset(field.kind, owner).exists():
                        raise DjangoValidationError("Necesitas un emprendimiento registrado y aprobado.")
                    raise DjangoValidationError("Este campo es obligatorio.")
                answers.pop(key, None)
            else:
                answers[key] = value
        except DjangoValidationError as error:
            errors[f"field_{field.id}"] = error.messages[0]

    proof = files.get("payment_proof")
    if proof:
        try:
            proof = clean_proof(event, proof, registration)
        except serializers.ValidationError as error:
            errors.update(error.detail)

    if errors:
        raise serializers.ValidationError(errors)
    return {"name": name, "whatsapp": whatsapp, "answers": answers, "field_files": field_files, "payment_proof": proof}


# Lo que el equipo puede escribir a mano: archivos y opciones del sistema (emprendimientos...) solo las llena la persona.
TEAM_EDITABLE_KINDS = (
    EventField.Kind.YES_NO, EventField.Kind.CHOICE, EventField.Kind.ATTENDANCE, EventField.Kind.MULTI, EventField.Kind.NUMBER,
    EventField.Kind.TEXT, EventField.Kind.TEXTAREA, EventField.Kind.DATE,
)


def clean_team_entry(event, data, registration=None):
    """Datos que el equipo escribe al agregar o corregir una persona. El WhatsApp
    es opcional y no se exige lo «obligatorio» del formulario (la persona no está
    llenándolo). Solo se tocan las respuestas que vengan en `answers`; vacío la borra."""
    errors = {}
    name = str(data.get("name", registration.name if registration else "")).strip()[:200]
    if not name:
        errors["name"] = "Escribe el nombre."
    whatsapp = str(data.get("whatsapp", registration.whatsapp if registration else "") or "").strip()
    if whatsapp and not (registration and whatsapp == registration.whatsapp):  # lo ya guardado no se vuelve a validar
        try:
            whatsapp = clean_phone(whatsapp)
        except DjangoValidationError as error:
            errors["whatsapp"] = error.messages[0]
    raw = data.get("answers") or {}
    if not isinstance(raw, dict):
        raise serializers.ValidationError({"answers": "Formato de respuestas no válido."})
    answers = dict(registration.answers) if registration else {}
    for field in event.fields.filter(is_active=True, kind__in=TEAM_EDITABLE_KINDS):
        key = str(field.id)
        if key not in raw:
            continue
        try:
            value = _clean_value(field, raw[key])
        except DjangoValidationError as error:
            errors[f"field_{field.id}"] = error.messages[0]
            continue
        if value is None:
            answers.pop(key, None)
        else:
            answers[key] = value
    if errors:
        raise serializers.ValidationError(errors)
    return {"name": name, "whatsapp": whatsapp, "answers": answers}
