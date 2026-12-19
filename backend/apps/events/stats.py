"""Estadísticas de un evento: formulario, inscripciones, recuerdo y lo que les
pasó a los emprendimientos expositores en las fechas del evento."""

from collections import Counter

from django.db.models import Count, Q

from apps.core.models import PageView
from apps.portal.models import CardVisit, ContactClick, DiscountRedemption, ExternalRedemption

from .models import EventField, EventMemory, EventParticipant, EventPhoto, EventRegistration
from .sources import SYSTEM_KINDS
from .summary import attendance_summary


def _page(event, section):
    """Vistas de una página del evento (con o sin barra final o parámetros)."""
    base = f"/eventos/{event.slug}/{section}"
    views = PageView.objects.filter(Q(path=base) | Q(path__startswith=f"{base}/") | Q(path__startswith=f"{base}?"))
    return views.aggregate(views=Count("id"), visitors=Count("session_id", distinct=True))


def _by(queryset, field, choices):
    counts = dict(queryset.values_list(field).annotate(total=Count("id")).order_by())
    return {value: counts.get(value, 0) for value in choices.values}


def _answers(event, registrations):
    """Resumen de las preguntas que se pueden contar (las rechazadas no suman)."""
    counted = [r for r in registrations if r.status != EventRegistration.Status.REJECTED]
    summary = []
    K = EventField.Kind
    for field in event.fields.all():
        values = [r.answers.get(str(field.id)) for r in counted]
        values = [v for v in values if v is not None]
        if field.kind == K.NUMBER:
            summary.append({"label": field.label, "kind": field.kind, "total": sum(values), "options": []})
            continue
        if field.kind not in (K.YES_NO, K.CHOICE, K.ATTENDANCE, K.MULTI, *SYSTEM_KINDS):
            continue
        tally = Counter()
        for value in values:
            if isinstance(value, bool):
                tally["Sí" if value else "No"] += 1
            elif isinstance(value, dict):
                tally[value.get("name", "")] += 1
            elif isinstance(value, list):
                tally.update(value)
            else:
                tally[value] += 1
        if field.kind in (K.CHOICE, K.ATTENDANCE, K.MULTI):
            for option in field.options:
                tally.setdefault(option, 0)
        options = [{"label": label, "count": count} for label, count in tally.most_common()]
        summary.append({"label": field.label, "kind": field.kind, "total": len(values), "options": options})
    return summary


def _exhibitors(event):
    """Actividad de los emprendimientos expositores durante las fechas del evento."""
    participants = EventParticipant.objects.filter(event=event, kind=EventParticipant.Kind.EXHIBITOR, business__isnull=False)
    names = dict(participants.values_list("business_id", "business__name"))
    days = (event.starts_on, event.last_day)

    def per_business(model):
        rows = model.objects.filter(business_id__in=names, created_at__date__range=days)
        return Counter(dict(rows.values_list("business_id").annotate(total=Count("id")).order_by()))

    visits = per_business(CardVisit)
    clicks = per_business(ContactClick)
    discounts = per_business(DiscountRedemption) + per_business(ExternalRedemption)
    ranking = [
        {"id": pk, "name": name, "visits": visits[pk], "clicks": clicks[pk], "discounts": discounts[pk]}
        for pk, name in names.items()
    ]
    ranking.sort(key=lambda row: (-row["discounts"], -row["visits"], -row["clicks"], row["name"]))
    return {
        "listed": EventParticipant.objects.filter(event=event).count(),
        "linked": len(names),
        "visits": sum(visits.values()),
        "clicks": sum(clicks.values()),
        "discounts": sum(discounts.values()),
        "ranking": ranking[:15],
    }


def event_stats(event):
    registrations = EventRegistration.objects.filter(event=event)
    rows = list(registrations)
    return {
        "form": _page(event, "inscripcion"),
        "registrations": {
            "total": len(rows),
            "with_account": sum(1 for r in rows if r.user_id),
            "visitors": sum(1 for r in rows if not r.user_id),
            "status": _by(registrations, "status", EventRegistration.Status),
            "payment": _by(registrations, "payment_status", EventRegistration.PaymentStatus) if event.has_fee else None,
        },
        "answers": _answers(event, rows),
        "attendance": attendance_summary(event),
        "memory": {
            **_page(event, "recuerdos"),
            "likes": event.likes.count(),
            "reviews": _by(EventMemory.objects.filter(event=event), "status", EventMemory.Status),
            "team_photos": EventPhoto.objects.filter(event=event, memory__isnull=True).count(),
            "user_photos": EventPhoto.objects.filter(event=event, memory__status=EventMemory.Status.APPROVED).count(),
        },
        "exhibitors": _exhibitors(event),
    }
