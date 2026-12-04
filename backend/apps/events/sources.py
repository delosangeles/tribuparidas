"""Campos del formulario cuyas opciones salen de datos del sistema (no se
escriben a mano): «mi emprendimiento», un emprendimiento del directorio o una
categoría."""

from django.db.models import Q

from apps.businesses.models import Business
from apps.categories.models import Category
from apps.portal.models import BusinessOwner

from .models import EventField

SYSTEM_KINDS = (EventField.Kind.MY_BUSINESS, EventField.Kind.BUSINESS, EventField.Kind.CATEGORY)


def source_queryset(kind, user):
    """Lo que `user` puede elegir en un campo de ese tipo."""
    if kind == EventField.Kind.CATEGORY:
        return Category.objects.filter(is_active=True).order_by("name")
    businesses = Business.objects.filter(status=Business.Status.APPROVED).order_by("name")
    if kind == EventField.Kind.BUSINESS:
        return businesses
    if not user or not user.is_authenticated:
        return businesses.none()
    # Dueña: quien lo creó o quien figura como «Dueña» en el portal (las vendedoras no).
    assigned = BusinessOwner.objects.filter(user=user, role=BusinessOwner.Role.OWNER).values("business_id")
    return businesses.filter(Q(owner=user) | Q(id__in=assigned))


def source_choices(kind, user):
    return list(source_queryset(kind, user).values("id", "name"))
