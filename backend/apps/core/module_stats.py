"""Estadísticas por módulo de un mes: visitas (de la analítica de páginas), lo que hacen las usuarias
dentro de cada módulo y lo que el equipo gestiona. Solo lectura: lo usan el reporte mensual y la pantalla
de analítica del Super Admin. Todo son conteos; nunca nombres de personas ni lo que se busca (salvo las
búsquedas sin resultado del directorio, sin quién las hizo y sin números de teléfono)."""

from datetime import date

from django.db.models import Count, Q, Sum
from django.utils import timezone

from .models import Deployment, PageView, UsageEvent
from .reports import ANALYTICS_EXCLUDED_PATHS, _bounds


def number(label, value):
    return {"label": label, "value": int(value or 0), "format": "number"}


def money(label, value):
    return {"label": label, "value": int(value or 0), "format": "money"}


def _paths(prefixes):
    query = Q()
    for prefix in prefixes:
        query |= Q(path=prefix) | Q(path__startswith=f"{prefix}/") | Q(path__startswith=f"{prefix}?")
    return query


def _views(start, end, prefixes):
    qs = PageView.objects.filter(created_at__range=(start, end)).exclude(ANALYTICS_EXCLUDED_PATHS).filter(_paths(prefixes))
    return qs, {"views": qs.count(), "visitors": qs.values("session_id").distinct().count()}


def _top_paths(qs, limit=5):
    return [{"label": row["path"], "value": row["c"]} for row in qs.values("path").annotate(c=Count("id")).order_by("-c", "path")[:limit]]


def _usage(start, end, module, action=None):
    qs = UsageEvent.objects.filter(module=module, created_at__range=(start, end))
    return qs.filter(action=action) if action else qs


def _block(key, label, prefixes, start, end, metrics, tops=()):
    qs, seen = _views(start, end, prefixes)
    top_pages = _top_paths(qs) if prefixes else []
    lists = [{"title": title, "items": items} for title, items in tops if items]
    if top_pages:
        lists.append({"title": "Páginas más vistas", "items": top_pages})
    return {"key": key, "label": label, **seen, "metrics": metrics, "lists": lists}


def _info_titles(items):
    """«/informacion/12» -> título de la publicación."""
    from apps.informacion.models import InfoPost

    ids = {}
    for item in items:
        tail = item["label"].rstrip("/").rsplit("/", 1)[-1]
        if tail.isdigit() and item["label"].startswith("/informacion/"):
            ids[int(tail)] = item
    titles = dict(InfoPost.objects.filter(pk__in=ids).values_list("pk", "title"))
    return [{"label": titles[i], "value": ids[i]["value"]} for i in ids if i in titles]


def module_stats(year, month):
    """Lista de módulos con sus números del mes (hora de Colombia)."""
    from apps.alimentacion.models import FavoriteRecipe
    from apps.blog.models import BlogComment, BlogPost, BlogPostLike, BlogPostRead
    from apps.directorio.models import Contact, ContactCategory, Recommendation, SearchMiss
    from apps.events.models import Event, EventRegistration
    from apps.festejos.models import Festejo
    from apps.informacion.models import InfoPost
    from apps.news.models import News
    from apps.portal.models import CardVisit, ContactClick, DiscountRedemption, ExternalRedemption
    from apps.prestamos.models import Loan, Payment
    from apps.prestamos.services import loan_state
    from apps.tesoreria.models import Movement
    from apps.tesoreria.services import unrecorded_event_payments
    from apps.users.models import UserMerge

    start, end, last = _bounds(year, month)
    first_day, last_day = date(year, month, 1), date(year, month, last)
    in_month = {"created_at__range": (start, end)}
    blocks = []

    # --- Blog
    reads = BlogPostRead.objects.filter(completed_at__range=(start, end))
    blocks.append(_block("blog", "Blog", ["/blog"], start, end, [
        number("Artículos publicados", BlogPost.objects.filter(status=BlogPost.Status.PUBLISHED, publication_date__range=(start, end)).count()),
        number("Lecturas completas (1 minuto)", reads.count()),
        number("Me gusta en artículos", BlogPostLike.objects.filter(**in_month).count()),
        number("Comentarios", BlogComment.objects.filter(**in_month).count()),
    ], [("Artículos más leídos", [{"label": r["post__title"], "value": r["c"]} for r in reads.values("post__title").annotate(c=Count("id")).order_by("-c")[:5]])]))

    # --- Noticias
    blocks.append(_block("noticias", "Noticias", ["/noticias"], start, end, [number("Noticias publicadas", News.objects.filter(**in_month).count())]))

    # --- Festejos
    festejos = Festejo.objects.filter(event_date__range=(first_day, last_day))
    kinds = dict(festejos.values_list("kind").annotate(c=Count("id")).order_by())
    blocks.append(_block("festejos", "Festejos", ["/festejos"], start, end, [
        number("Festejos del mes", festejos.count()),
        number("Aprobados", festejos.filter(status=Festejo.Status.APPROVED).count()),
        number("Cumpleaños de hijos", kinds.get(Festejo.Kind.CHILD_BIRTHDAY, 0)),
        number("Cumpleaños de mamás", kinds.get(Festejo.Kind.MOTHER_BIRTHDAY, 0)),
        number("Mesversarios", kinds.get(Festejo.Kind.MONTHIVERSARY, 0)),
        number("Felicitaciones compartidas", _usage(start, end, "festejos", "share").count()),
    ]))

    # --- Alimentación complementaria
    blocks.append(_block("alimentacion", "Alimentación complementaria", ["/alimentacion-complementaria"], start, end, [
        number("Recetas guardadas como favoritas", FavoriteRecipe.objects.filter(**in_month).count()),
    ]))

    # --- Eventos
    events = Event.objects.filter(starts_on__range=(first_day, last_day))
    blocks.append(_block("eventos", "Eventos", ["/eventos"], start, end, [
        number("Eventos del mes", events.count()),
        number("Inscripciones recibidas", EventRegistration.objects.filter(**in_month).count()),
        number("Pagos verificados", EventRegistration.objects.filter(payment_status=EventRegistration.PaymentStatus.VERIFIED, reviewed_at__range=(start, end)).count()),
    ], [("Eventos con más inscripciones", [{"label": e["event__name"], "value": e["c"]} for e in EventRegistration.objects.filter(**in_month).values("event__name").annotate(c=Count("id")).order_by("-c")[:5]])]))

    # --- Portal de emprendimientos y Mi tarjeta
    blocks.append(_block("portal", "Portal de emprendimientos", ["/portal", "/mi-tarjeta", "/emprendimientos"], start, end, [
        number("Visitas a tarjetas de emprendimientos", CardVisit.objects.filter(**in_month).count()),
        number("Clics en WhatsApp, Instagram, Facebook o web", ContactClick.objects.filter(**in_month).count()),
        number("Descuentos aplicados", DiscountRedemption.objects.filter(**in_month).count() + ExternalRedemption.objects.filter(**in_month).count()),
    ]))

    # --- Información de interés
    posts = InfoPost.objects.filter(**in_month)
    qs_info, _ = _views(start, end, ["/informacion"])
    blocks.append(_block("informacion", "Información de interés", ["/informacion"], start, end, [
        number("Publicaciones enviadas", posts.count()),
        number("Aprobadas", InfoPost.objects.filter(status=InfoPost.Status.PUBLISHED, reviewed_at__range=(start, end)).count()),
        number("Rechazadas", InfoPost.objects.filter(status=InfoPost.Status.REJECTED, reviewed_at__range=(start, end)).count()),
        number("Toques en WhatsApp", _usage(start, end, "informacion", "whatsapp").count()),
        number("Toques en el enlace", _usage(start, end, "informacion", "link").count()),
    ], [
        ("Publicaciones más vistas", _info_titles(_top_paths(qs_info.filter(path__regex=r"^/informacion/[0-9]+/?$"), 10))[:5]),
        ("Enviadas por categoría", [{"label": r["category__name"], "value": r["c"]} for r in posts.values("category__name").annotate(c=Count("id")).order_by("-c")[:5]]),
    ]))

    # --- Directorio de contactos
    clicks = _usage(start, end, "directorio")
    by_action = dict(clicks.values_list("action").annotate(c=Count("id")).order_by())
    most_touched = clicks.exclude(object_id__isnull=True).values("object_id").annotate(c=Count("id")).order_by("-c")[:5]
    names = dict(Contact.objects.filter(pk__in=[m["object_id"] for m in most_touched]).values_list("pk", "name"))
    misses = SearchMiss.objects.filter(**in_month)
    blocks.append(_block("directorio", "Directorio de contactos", ["/directorio-contactos"], start, end, [
        number("Contactos enviados o agregados", Contact.objects.filter(**in_month).count()),
        number("Contactos publicados", Contact.objects.filter(status=Contact.Status.PUBLISHED, reviewed_at__range=(start, end)).count()),
        number("Recomendaciones", Recommendation.objects.filter(**in_month).count()),
        number("Toques en WhatsApp", by_action.get("whatsapp", 0)),
        number("Toques en Llamar", by_action.get("call", 0)),
        number("Compartidos", by_action.get("share", 0) + by_action.get("copy", 0)),
        number("Búsquedas sin resultado", misses.count()),
    ], [
        ("Contactos más consultados", [{"label": names[m["object_id"]], "value": m["c"]} for m in most_touched if m["object_id"] in names]),
        ("Lo que buscaron y no había", [{"label": r["term"], "value": r["c"]} for r in misses.values("term").annotate(c=Count("id")).order_by("-c")[:8]]),
        ("Contactos publicados por categoría", [{"label": c.name, "value": c.n} for c in ContactCategory.objects.annotate(n=Count("contacts", filter=Q(contacts__status=Contact.Status.PUBLISHED))).filter(n__gt=0).order_by("-n")[:6]]),
    ]))

    # --- Cuentas (fusiones)
    from apps.users.duplicates import find_pairs

    blocks.append({"key": "cuentas", "label": "Cuentas repetidas", "views": 0, "visitors": 0, "metrics": [
        number("Cuentas fusionadas", UserMerge.objects.filter(created_at__range=(start, end)).count()),
        number("Parejas por revisar (hoy)", len(find_pairs())),
    ], "lists": []})

    # --- Tesorería (solo la ve el Super Admin)
    moves = Movement.objects.filter(voided_at__isnull=True, date__range=(first_day, last_day))
    sums = {kind: total for kind, total in moves.values_list("kind").annotate(t=Sum("amount")).order_by()}
    blocks.append({"key": "tesoreria", "label": "Tesorería", "views": 0, "visitors": 0, "metrics": [
        number("Movimientos registrados", moves.count()),
        money("Entradas del mes", sums.get(Movement.Kind.INCOME, 0)),
        money("Salidas del mes", sums.get(Movement.Kind.EXPENSE, 0)),
        number("Pagos de eventos por registrar (hoy)", unrecorded_event_payments().count()),
    ], "lists": []})

    # --- Préstamos (solo los ve el Super Admin)
    lent = Loan.objects.filter(voided_at__isnull=True, disbursed_on__range=(first_day, last_day))
    paid = Payment.objects.filter(status=Payment.Status.APPROVED, date__range=(first_day, last_day))
    states = [loan_state(loan) for loan in Loan.objects.filter(voided_at__isnull=True).prefetch_related("installments", "payments")]
    blocks.append({"key": "prestamos", "label": "Préstamos", "views": 0, "visitors": 0, "metrics": [
        number("Préstamos entregados", lent.count()),
        money("Monto prestado", lent.aggregate(t=Sum("amount"))["t"]),
        money("Pagos recibidos", paid.aggregate(t=Sum("amount"))["t"]),
        number("Préstamos en mora (hoy)", sum(1 for s in states if s["status"] == "overdue")),
        number("Comprobantes por revisar (hoy)", sum(s["pending_review"] for s in states)),
    ], "lists": []})

    return blocks


def deployments(year, month):
    start, end, _ = _bounds(year, month)
    return [
        {"at": d.deployed_at.isoformat(), "part": d.part, "commit": d.commit[:12], "summary": d.summary, "backfilled": d.backfilled}
        for d in Deployment.objects.filter(deployed_at__range=(start, end)).order_by("deployed_at", "id")
    ]


def format_value(metric):
    value = f"{metric['value']:,}".replace(",", ".")
    return f"${value}" if metric.get("format") == "money" else value


def module_sections(blocks):
    """Un párrafo por módulo para el reporte escrito."""
    sections = []
    for block in blocks:
        parts = []
        if block["key"] not in ("cuentas", "tesoreria", "prestamos"):
            views, people = block["views"], block["visitors"]
            parts.append(f"{format_value({'value': views})} {'visita' if views == 1 else 'visitas'} de {format_value({'value': people})} {'persona' if people == 1 else 'personas'}")
        parts += [f"{m['label'].lower()}: {format_value(m)}" for m in block["metrics"]]
        text = "; ".join(parts) + "."
        for lst in block["lists"]:
            text += f" {lst['title']}: " + ", ".join(f"{i['label']} ({i['value']})" for i in lst["items"][:5]) + "."
        sections.append({"title": block["label"], "text": text[0].upper() + text[1:]})
    return sections


def deployment_section(items, month_name):
    if not items:
        return {"title": "Despliegues", "text": f"No se registraron despliegues en {month_name}."}
    tz = timezone.get_current_timezone()
    lines = []
    for item in items:
        when = timezone.datetime.fromisoformat(item["at"]).astimezone(tz)
        part = "servidor" if item["part"] == "backend" else "página"
        lines.append(f"{when.day}/{when.month:02d} {when:%H:%M} ({part}): {item['summary']}")
    count = len(items)
    lead = "Se hizo 1 despliegue" if count == 1 else f"Se hicieron {count} despliegues"
    return {"title": "Despliegues", "text": f"{lead} en {month_name}. " + "; ".join(lines) + "."}
