"""Fotos de la galería: se validan por su contenido y se vuelven a generar, así
no se publica la ubicación (EXIF) que guardan los celulares."""

import io
import uuid

from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from PIL import Image, ImageOps

from apps.core.validators import validate_image_file

FORMATS = {"JPEG": ("jpg", "image/jpeg"), "PNG": ("png", "image/png"), "WEBP": ("webp", "image/webp")}
MAX_PIXELS = 40_000_000
INVALID = "El archivo debe ser una imagen JPG, PNG o WEBP."


def clean_photo(upload):
    validate_image_file(upload)
    try:
        with Image.open(upload) as original:
            image_format = original.format
            if image_format not in FORMATS or original.width * original.height > MAX_PIXELS:
                raise ValidationError(INVALID)
            image = ImageOps.exif_transpose(original)  # respeta la orientación antes de borrar el EXIF
            image.info.pop("exif", None)
            buffer = io.BytesIO()
            image.save(buffer, image_format, **({"quality": 85} if image_format != "PNG" else {}))
    except ValidationError:
        raise
    except Exception as error:  # Pillow lanza varios tipos según el daño
        raise ValidationError(INVALID) from error
    extension, content_type = FORMATS[image_format]
    return SimpleUploadedFile(f"{uuid.uuid4().hex}.{extension}", buffer.getvalue(), content_type=content_type)
