"""Cuentas repetidas: detectarlas, compararlas y fusionarlas.

La fusión nunca borra nada: pasa a la cuenta que queda todo lo que se puede y
desactiva la otra (`merged_into`). Lo que choca con algo que la cuenta que
queda ya tiene (p. ej. dos opiniones del mismo emprendimiento) se queda en la
cuenta desactivada. Lo que había antes se anota en `UserMerge.details`.
"""

import re
import unicodedata
from collections import defaultdict
from itertools import combinations

from django.apps import apps
from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction
from django.utils import timezone
from rest_framework import serializers

from .models import Child, DuplicateDismissal, MemberProfile, Pregnancy, UserMerge

# Datos de la cuenta que se pueden elegir en la comparación.
CHOOSABLE = ["email", "first_name", "last_name", "whatsapp", "document_id", "birth_date", "photo", "address", "department", "city"]

# Lo que «es de la persona» y se pasa a la cuenta que queda: (modelo, campo, cómo se llama).
MOVES = [
    ("businesses.Business", "owner", "emprendimientos"),
    ("portal.BusinessOwner", "user", "accesos al portal de emprendimientos"),
    ("portal.DataSharingConsent", "user", "consentimiento de datos"),
    ("portal.Membership", "user", "membresía"),
    ("portal.CardCode", "user", "código de la tarjeta"),
    ("portal.DiscountRedemption", "user", "descuentos usados"),
    ("portal.MemberNotice", "user", "avisos"),
    ("portal.CardVisit", "user", "visitas a tarjetas"),
    ("portal.ContactClick", "user", "clics de contacto"),
    ("portal.ReviewReply", "author", "respuestas a opiniones"),
    ("events.EventRegistration", "user", "inscripciones a eventos"),
    ("events.EventParticipant", "user", "participaciones en eventos"),
    ("events.EventMemory", "user", "recuerdos de eventos"),
    ("events.EventLike", "user", "me gusta en eventos"),
    ("questions.Question", "user", "preguntas"),
    ("questions.Answer", "user", "respuestas"),
    ("reviews.Review", "user", "opiniones"),
    ("reviews.Favorite", "user", "emprendimientos favoritos"),
    ("blog.BlogPost", "author", "blogs"),
    ("blog.BlogComment", "author", "comentarios del blog"),
    ("blog.BlogPostLike", "user", "me gusta en blogs"),
    ("blog.BlogCommentLike", "user", "me gusta en comentarios"),
    ("blog.BlogPostRead", "user", "lecturas del blog"),
    ("alimentacion.FavoriteRecipe", "user", "recetas favoritas"),
    ("access.ModuleAccess", "user", "accesos de madrina"),
    ("tesoreria.TesoreriaAccess", "user", "acceso a tesorería"),
    ("tesoreria.Account", "holder", "cuentas de tesorería a su nombre"),
    ("prestamos.PrestamosAccess", "user", "acceso a préstamos"),
    ("prestamos.Loan", "borrower", "préstamos"),
    ("informacion.InfoPost", "author", "publicaciones de interés"),
    ("directorio.Contact", "added_by", "contactos del directorio"),
    ("directorio.Recommendation", "user", "recomendaciones del directorio"),
    ("users.Notification", "related_user", "avisos al equipo"),
]
# Se tratan aparte porque hay que combinarlos.
SPECIAL = {("users.Child", "user"), ("users.Pregnancy", "user"), ("users.MemberProfile", "user"), ("festejos.Festejo", "user")}
# Historial («quién hizo qué»): se queda en la cuenta original.
HISTORY = {
    ("admin.LogEntry", "user"), ("token_blacklist.OutstandingToken", "user"), ("core.ActivityLog", "actor"), ("core.PageView", "user"),
    ("news.News", "created_by"), ("portal.BusinessOwner", "assigned_by"), ("portal.BusinessBenefit", "reviewed_by"),
    ("portal.DiscountRedemption", "redeemed_by"), ("portal.ExternalRedemption", "redeemed_by"), ("portal.Membership", "changed_by"),
    ("portal.BusinessChangeLog", "actor"), ("events.Event", "created_by"), ("events.EventRegistration", "reviewed_by"),
    ("events.EventMemory", "reviewed_by"), ("tesoreria.Movement", "created_by"), ("tesoreria.Movement", "updated_by"),
    ("tesoreria.Movement", "voided_by"), ("tesoreria.BalanceConfirmation", "confirmed_by"), ("prestamos.Loan", "created_by"),
    ("prestamos.Loan", "voided_by"), ("prestamos.Payment", "submitted_by"), ("prestamos.Payment", "reviewed_by"),
    ("informacion.InfoPost", "reviewed_by"), ("directorio.Contact", "reviewed_by"), ("users.User", "merged_into"), ("users.UserMerge", "kept"), ("users.UserMerge", "removed"), ("users.UserMerge", "merged_by"),
    ("users.DuplicateDismissal", "first"), ("users.DuplicateDismissal", "second"), ("users.DuplicateDismissal", "dismissed_by"),
}


def normalize(value):
    value = unicodedata.normalize("NFKD", value or "").encode("ascii", "ignore").decode().lower()
    return " ".join(re.sub(r"[^a-z0-9 ]", " ", value).split())


def phone_tail(value):
    digits = re.sub(r"\D", "", value or "")[-10:]
    return digits if len(digits) == 10 else ""


def candidates_queryset():
    return get_user_model().objects.filter(merged_into__isnull=True)


def find_pairs():
    """[(usuaria_a, usuaria_b, {motivos})] de cuentas que parecen la misma persona."""
    users = list(candidates_queryset().select_related("member_profile").prefetch_related("children").order_by("id"))
    keys = {
        "whatsapp": lambda u: phone_tail(u.whatsapp),
        "name": lambda u: name if len((name := normalize(f"{u.first_name} {u.last_name}")).split()) > 1 else "",
        "document": lambda u: re.sub(r"\W", "", u.document_id or "").lower(),
    }
    found = defaultdict(set)
    for reason, key in keys.items():
        groups = defaultdict(list)
        for user in users:
            if value := key(user):
                groups[value].append(user)
        for group in groups.values():
            for a, b in combinations(group, 2):
                found[(a.id, b.id)].add(reason)
    dismissed = set(DuplicateDismissal.objects.values_list("first_id", "second_id"))
    by_id = {u.id: u for u in users}
    pairs = [(by_id[a], by_id[b], reasons) for (a, b), reasons in found.items() if (a, b) not in dismissed]
    # Primero las que coinciden en más cosas.
    return sorted(pairs, key=lambda p: (-len(p[2]), normalize(p[0].get_full_name())))


def suggested_keep(a, b):
    """La cuenta con la que la persona realmente entra."""

    def score(u):
        return (
            u.is_staff, u.last_login is not None, u.registration_status == "registered", u.is_active,
            sum(bool(getattr(u, f)) for f in CHOOSABLE), u.last_login or u.created_at,
        )

    return a if score(a) >= score(b) else b


def related_counts(user):
    """Cuántas cosas tiene la cuenta (lo que se mostraría al comparar)."""
    counts = {}
    for label, field, name in MOVES:
        total = apps.get_model(label).objects.filter(**{field: user}).count()
        if total:
            counts[name] = total
    festejos = user.festejos.count()
    if festejos:
        counts["festejos"] = festejos
    return counts


def _same_child(a, b):
    first = lambda c: (normalize(c.name).split() or [""])[0]  # noqa: E731
    if not first(a) or first(a) != first(b):
        return False
    return not a.birth_date or not b.birth_date or a.birth_date == b.birth_date


def _move_rows(queryset, field, target):
    """Pasa una por una; la que choque con algo único se queda donde está."""
    moved, kept = [], []
    for row in queryset:
        try:
            with transaction.atomic():
                queryset.model.objects.filter(pk=row.pk).update(**{field: target})
            moved.append(row.pk)
        except IntegrityError:
            kept.append(row.pk)
    return moved, kept


def _move_festejos(queryset, **changes):
    """Pasa festejos. Si ya existe el mismo en el destino, conserva la aprobación, la foto y la nota."""
    from apps.festejos.models import Festejo

    moved = []
    for festejo in queryset:
        target = {"user": festejo.user, "child": festejo.child, **changes}
        twin = Festejo.objects.filter(kind=festejo.kind, event_date=festejo.event_date, **target).exclude(pk=festejo.pk).first()
        if twin is None:
            Festejo.objects.filter(pk=festejo.pk).update(**target)
            moved.append(festejo.pk)
            continue
        if festejo.status == Festejo.Status.APPROVED:
            twin.status = Festejo.Status.APPROVED
        twin.title = twin.title or festejo.title
        twin.note = twin.note or festejo.note
        twin.photo = twin.photo or festejo.photo
        twin.save()
    return moved


def _merge_children(keep, remove):
    report = {"moved": [], "combined": []}
    kept_children = list(keep.children.all())
    for child in list(remove.children.all()):
        match = next((c for c in kept_children if _same_child(c, child)), None)
        if match is None:
            _move_festejos(child.festejos.all(), user=keep, child=child)
            Child.objects.filter(pk=child.pk).update(user=keep)
            report["moved"].append(child.pk)
            continue
        match.birth_date = match.birth_date or child.birth_date
        match.photo = match.photo or child.photo
        match.save()
        _move_festejos(child.festejos.all(), user=keep, child=match)
        report["combined"].append({"kept": match.pk, "from": child.pk})
    return report


def _merge_profile(keep, remove):
    other = MemberProfile.objects.filter(user=remove).first()
    if other is None:
        return None
    mine = MemberProfile.objects.filter(user=keep).first()
    if mine is None:
        MemberProfile.objects.filter(pk=other.pk).update(user=keep)
        return "moved"
    for field in MemberProfile._meta.concrete_fields:
        if field.name not in ("id", "user") and not getattr(mine, field.attname):
            setattr(mine, field.attname, getattr(other, field.attname))
    mine.save()
    return "combined"


def _snapshot(user):
    data = {f: str(getattr(user, f) or "") for f in CHOOSABLE}
    data.update(is_active=user.is_active, is_approved=user.is_approved, registration_status=user.registration_status)
    data["children"] = [{"id": c.pk, "name": c.name, "birth_date": str(c.birth_date or "")} for c in user.children.all()]
    return data


@transaction.atomic
def merge_users(keep_id, remove_id, actor, choices=None):
    """Fusiona `remove_id` dentro de `keep_id`. `choices` = {campo: "remove"}
    para tomar ese dato de la cuenta que se retira; si no, se queda el de la
    que queda (y los vacíos se rellenan solos)."""
    User = get_user_model()
    if keep_id == remove_id:
        raise serializers.ValidationError({"detail": "Elige dos cuentas distintas."})
    locked = {u.pk: u for u in User.objects.select_for_update().filter(pk__in=[keep_id, remove_id])}
    keep, remove = locked.get(keep_id), locked.get(remove_id)
    if keep is None or remove is None:
        raise serializers.ValidationError({"detail": "Alguna de las cuentas ya no existe."})
    if keep.merged_into_id or remove.merged_into_id:
        raise serializers.ValidationError({"detail": "Una de esas cuentas ya fue fusionada."})
    if remove.is_staff or remove.is_superuser or remove.pk == actor.pk:
        raise serializers.ValidationError({"detail": "Una cuenta administradora no se puede retirar: déjala como la que queda."})
    choices = choices or {}
    if any(field not in CHOOSABLE or side not in ("keep", "remove") for field, side in choices.items()):
        raise serializers.ValidationError({"choices": "Elección no válida."})

    details = {"kept_before": _snapshot(keep), "removed_before": _snapshot(remove), "moved": {}, "left": {}}

    # Datos de la cuenta
    take = {f for f in CHOOSABLE if f != "email" and getattr(remove, f) and (choices.get(f) == "remove" or not getattr(keep, f))}
    if "document_id" in take:  # es único: primero se libera
        value, remove.document_id = remove.document_id, None
        User.objects.filter(pk=remove.pk).update(document_id=None)
        keep.document_id = value
        take.discard("document_id")
    for field in take:
        setattr(keep, field, getattr(remove, field))
    if choices.get("email") == "remove":  # se intercambian: el correo elegido queda en la cuenta que sigue
        mine, theirs = keep.email, remove.email
        User.objects.filter(pk=remove.pk).update(email=f"fusion-{remove.pk}@invalid.local")
        User.objects.filter(pk=keep.pk).update(email=theirs)
        User.objects.filter(pk=remove.pk).update(email=mine)
        keep.email, remove.email = theirs, mine
    keep.is_active = keep.is_active or remove.is_active
    keep.is_approved = keep.is_approved or remove.is_approved
    keep.needs_review = keep.needs_review and remove.needs_review
    if "registered" in (keep.registration_status, remove.registration_status):
        keep.registration_status = "registered"
    keep.data_confirmed_at = keep.data_confirmed_at or remove.data_confirmed_at
    keep.needs_data_confirmation = not keep.data_confirmed_at and (keep.needs_data_confirmation or remove.needs_data_confirmation)
    if "member" in (keep.account_type, remove.account_type):
        keep.account_type = "member"
    keep.signup_source = keep.signup_source or remove.signup_source
    keep.save()

    # Hijos, embarazo, formulario y festejos
    details["children"] = _merge_children(keep, remove)
    details["profile"] = _merge_profile(keep, remove)
    if not Pregnancy.objects.filter(user=keep).exists():
        Pregnancy.objects.filter(user=remove).update(user=keep)
    _move_festejos(remove.festejos.filter(child__isnull=True), user=keep)

    # Todo lo demás
    for label, field, name in MOVES:
        moved, left = _move_rows(apps.get_model(label).objects.filter(**{field: remove}), field, keep)
        if moved:
            details["moved"].setdefault(name, []).extend(moved)
        if left:
            details["left"].setdefault(name, []).extend(left)

    # «registered» para que nadie la reclame al registrarse con ese correo y la reactive.
    User.objects.filter(pk=remove.pk).update(
        is_active=False, merged_into=keep, needs_review=False, registration_status="registered", updated_at=timezone.now()
    )
    record = UserMerge.objects.create(kept=keep, removed=remove, merged_by=actor, details=details)
    return keep, record
