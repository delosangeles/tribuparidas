from rest_framework import permissions
from rest_framework.exceptions import NotFound

from apps.access.services import has_module, module_permission
from apps.core.models import FeatureFlag

FLAG_KEY = "directorio_module"
MODULE = "directorio"


def is_directorio_module_live():
    """Desplegado pero oculto hasta la fecha que el Super Admin programe en
    /admin/lanzamiento. Si el flag no existe (entorno sin migrar) se comporta
    como activo, igual que los demás módulos."""
    flag = FeatureFlag.objects.filter(key=FLAG_KEY).first()
    return flag.is_active if flag else True


class DirectorioModuleLive(permissions.BasePermission):
    """Antes del lanzamiento nadie (salvo el equipo del módulo) ve nada: la API
    responde 404 como si no existiera."""

    def has_permission(self, request, view):
        if is_directorio_module_live() or has_module(request.user, MODULE):
            return True
        raise NotFound()


DirectorioAdminPermission = module_permission(
    MODULE,
    {
        "list": "view", "retrieve": "view", "create": "add", "update": "edit", "partial_update": "edit",
        "destroy": "delete", "approve": "approve", "reject": "approve", "summary": "view", "bulk": "add",
    },
)
