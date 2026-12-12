"""Apertura temporal: hasta `MODULES_PUBLIC_UNTIL` cualquiera puede leer Información de interés
y el Directorio de contactos. Escribir (publicar, agregar, recomendar) sigue pidiendo sesión."""

from django.conf import settings
from django.utils import timezone
from django.utils.dateparse import parse_datetime
from rest_framework import permissions

PUBLIC_WINDOW_FLAGS = ("informacion_module", "directorio_module")


def public_window_open():
    until = getattr(settings, "MODULES_PUBLIC_UNTIL", None)
    return bool(until) and timezone.now() < parse_datetime(until)


class MemberOrPublicRead(permissions.IsAuthenticated):
    """Con sesión, como siempre. Sin sesión, solo lectura y solo mientras dure la apertura."""

    def has_permission(self, request, view):
        if super().has_permission(request, view):
            return True
        return request.method in permissions.SAFE_METHODS and getattr(view, "action", None) != "mine" and public_window_open()
