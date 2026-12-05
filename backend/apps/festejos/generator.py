from django.contrib.auth import get_user_model

from apps.users.models import Child

from .logic import birthdays, monthiversaries
from .models import Festejo


def generate(start, end):
    """Crea (idempotente) los festejos con fecha en [start, end] a partir del
    perfil. Devuelve cuántos nuevos creó. Solo usuarias activas. Se consulta lo
    que ya existe de una vez, para que pedir un año completo no sea lento."""
    User = get_user_model()
    wanted = {}  # (tipo, usuaria, hijo/a, fecha) -> número

    for child in Child.objects.filter(user__is_active=True, user__is_approved=True, birth_date__isnull=False).exclude(name=""):
        for when, n in monthiversaries(child.birth_date, start, end):
            wanted[(Festejo.Kind.MONTHIVERSARY, child.user_id, child.id, when)] = n
        for when, age in birthdays(child.birth_date, start, end):
            wanted[(Festejo.Kind.CHILD_BIRTHDAY, child.user_id, child.id, when)] = age

    for mother in User.objects.filter(is_active=True, is_approved=True, birth_date__isnull=False):
        for when, age in birthdays(mother.birth_date, start, end):
            wanted[(Festejo.Kind.MOTHER_BIRTHDAY, mother.id, None, when)] = age

    existing = set(Festejo.objects.filter(event_date__range=(start, end)).values_list("kind", "user_id", "child_id", "event_date"))
    missing = [
        Festejo(kind=kind, user_id=user_id, child_id=child_id, event_date=when, number=number)
        for (kind, user_id, child_id, when), number in wanted.items()
        if (kind, user_id, child_id, when) not in existing
    ]
    # Si otra petición los creó al mismo tiempo, la restricción única evita duplicarlos.
    Festejo.objects.bulk_create(missing, ignore_conflicts=True)
    return len(missing)
