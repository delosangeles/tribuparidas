"""Resumen de inscripciones por grupo (p. ej. por sede) para armar los
mensajes de WhatsApp con las listas de asistentes. Solo lee: no cambia nada."""

from .models import EventField, EventRegistration

NO_ANSWER = "Sin respuesta"


def answer_label(value):
    """Texto de una respuesta, sea Sí/No, opción, varias opciones o del sistema."""
    if value is None or value == "" or value == []:
        return NO_ANSWER
    if isinstance(value, bool):
        return "Sí" if value else "No"
    if isinstance(value, dict):
        return str(value.get("name") or NO_ANSWER)
    if isinstance(value, list):
        return ", ".join(str(v) for v in value)
    return str(value)


def _number(value):
    try:
        number = float(value)
    except (TypeError, ValueError):
        return 0
    return int(number) if number == int(number) else number


def event_summary(event, group_field=None, filter_field=None, filter_values=(), only_approved=False):
    """Agrupa las inscripciones (sin las rechazadas) por la respuesta de
    `group_field`. Con `filter_field` + `filter_values` solo cuentan quienes
    respondieron una de esas opciones; el resto va aparte en `others`."""
    registrations = event.registrations.exclude(status=EventRegistration.Status.REJECTED)
    if only_approved:
        registrations = registrations.filter(status=EventRegistration.Status.APPROVED)
    registrations = registrations.order_by("created_at", "id")
    numbers = [f for f in event.fields.filter(is_active=True, kind=EventField.Kind.NUMBER)]
    wanted = {str(v) for v in filter_values}

    groups, order = {}, []

    def group(name):
        if name not in groups:
            groups[name] = {"name": name, "people": [], "totals": {str(f.id): 0 for f in numbers}}
            order.append(name)
        return groups[name]

    if group_field and group_field.kind in (EventField.Kind.CHOICE, EventField.Kind.YES_NO):
        for option in group_field.options if group_field.kind == EventField.Kind.CHOICE else ["Sí", "No"]:
            group(option)  # aparecen aunque todavía no tengan a nadie

    others = []
    for registration in registrations:
        answers = registration.answers or {}
        name = answer_label(answers.get(str(group_field.id))) if group_field else "Todos"
        if filter_field and answer_label(answers.get(str(filter_field.id))) not in wanted:
            others.append({
                "id": registration.id, "name": registration.name, "whatsapp": registration.whatsapp, "answers": answers, "group": name,
                "answer": answer_label(answers.get(str(filter_field.id))),
                "counts": {str(f.id): _number(answers.get(str(f.id))) for f in numbers},
            })
            continue
        counts = {str(f.id): _number(answers.get(str(f.id))) for f in numbers}
        target = group(name)
        target["people"].append({"id": registration.id, "name": registration.name, "whatsapp": registration.whatsapp, "answers": answers, "status": registration.status, "counts": counts})
        for key, value in counts.items():
            target["totals"][key] += value

    result = [groups[name] for name in order]
    return {
        "groups": result,
        "others": others,
        "number_fields": [{"id": f.id, "label": f.label} for f in numbers],
        "totals": {str(f.id): sum(g["totals"][str(f.id)] for g in result) for f in numbers},
        "people": sum(len(g["people"]) for g in result),
    }
