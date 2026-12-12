import datetime
from io import StringIO

import pytest
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.utils import timezone
from rest_framework.test import APIClient

from apps.core.models import Deployment, MonthlyReport, PageView, UsageEvent
from apps.core.module_stats import deployments, module_sections, module_stats
from apps.core.reports import generate_report
from apps.directorio.models import Contact, ContactCategory, Recommendation, SearchMiss
from apps.informacion.models import InfoCategory, InfoPost

User = get_user_model()
pytestmark = pytest.mark.django_db
TZ = timezone.get_current_timezone()
YEAR, MONTH = 2026, 9  # un mes sin los despliegues históricos que carga la migración


def at(day, hour=12):
    return timezone.make_aware(datetime.datetime(YEAR, MONTH, day, hour), TZ)


@pytest.fixture(autouse=True)
def modules_launched():
    from apps.core.models import FeatureFlag

    for key in ("directorio_module", "informacion_module"):
        FeatureFlag.objects.update_or_create(key=key, defaults={"label": key, "is_forced_active": True})


def make_user(email, **kwargs):
    return User.objects.create_user(email=email, password="ClaveSegura123", first_name="Ana", last_name="Gil", **kwargs)


def client(user):
    api = APIClient()
    api.force_authenticate(user)
    return api


def block(key):
    return next(b for b in module_stats(YEAR, MONTH) if b["key"] == key)


def metric(key, label):
    return next(m["value"] for m in block(key)["metrics"] if m["label"] == label)


def view(path, day=10, session="s1"):
    row = PageView.objects.create(session_id=session, path=path)
    PageView.objects.filter(pk=row.pk).update(created_at=at(day))


def test_visits_are_counted_per_module_in_the_month_only():
    view("/directorio-contactos", session="a")
    view("/directorio-contactos?q=x", session="b")
    view("/directorio-contactos/", session="a")
    view("/directorio-contactos", day=10, session="c")
    view("/blog/algo", session="a")
    row = PageView.objects.create(session_id="z", path="/directorio-contactos")
    PageView.objects.filter(pk=row.pk).update(created_at=timezone.make_aware(datetime.datetime(2026, 8, 30, 12), TZ))  # otro mes
    PageView.objects.create(session_id="q", path="/directorios")  # hoy, no es del mes ni del módulo
    directory = block("directorio")
    assert (directory["views"], directory["visitors"]) == (4, 3)
    assert block("blog")["views"] == 1
    assert directory["lists"][-1] == {"title": "Páginas más vistas", "items": [{"label": "/directorio-contactos", "value": 2}, {"label": "/directorio-contactos/", "value": 1}, {"label": "/directorio-contactos?q=x", "value": 1}]}


def test_directory_numbers_and_what_people_could_not_find():
    owner = make_user("a@x.com")
    category = ContactCategory.objects.get(slug="domicilios-y-mensajeria")
    contact = Contact.objects.create(name="Juan", phone="+57 300 111 2233", phone_digits="573001112233", category=category, status="published", added_by=owner, reviewed_by=owner, reviewed_at=at(5))
    Contact.objects.filter(pk=contact.pk).update(created_at=at(4))
    Recommendation.objects.create(contact=contact, user=owner)
    Recommendation.objects.filter(contact=contact).update(created_at=at(6))
    for action in ("whatsapp", "whatsapp", "call", "share", "copy"):
        row = UsageEvent.objects.create(module="directorio", action=action, object_id=contact.id)
        UsageEvent.objects.filter(pk=row.pk).update(created_at=at(7))
    for term in ("plomero", "plomero", "fotografo"):
        row = SearchMiss.objects.create(term=term)
        SearchMiss.objects.filter(pk=row.pk).update(created_at=at(8))
    assert metric("directorio", "Contactos enviados o agregados") == 1
    assert metric("directorio", "Toques en WhatsApp") == 2
    assert metric("directorio", "Compartidos") == 2
    assert metric("directorio", "Recomendaciones") == 1
    assert metric("directorio", "Búsquedas sin resultado") == 3
    lists = {item["title"]: item["items"] for item in block("directorio")["lists"]}
    assert lists["Lo que buscaron y no había"][0] == {"label": "plomero", "value": 2}
    assert lists["Contactos más consultados"] == [{"label": "Juan", "value": 5}]


def test_information_top_posts_show_titles_not_addresses():
    owner = make_user("a@x.com")
    post = InfoPost.objects.create(category=InfoCategory.objects.first(), title="Apartamento en Chipichape", description="x", author=owner, status="published", reviewed_at=at(3))
    InfoPost.objects.filter(pk=post.pk).update(created_at=at(2))
    view(f"/informacion/{post.id}", session="a")
    view(f"/informacion/{post.id}", session="b")
    view("/informacion")
    lists = {item["title"]: item["items"] for item in block("informacion")["lists"]}
    assert lists["Publicaciones más vistas"] == [{"label": "Apartamento en Chipichape", "value": 2}]
    assert metric("informacion", "Publicaciones enviadas") == 1 and metric("informacion", "Aprobadas") == 1


def test_money_modules_use_the_month_and_leave_out_voided_rows():
    from apps.prestamos.models import Loan
    from apps.tesoreria.models import Account, Movement

    account = Account.objects.create(holder_name="Ana", entity="Nequi")
    day = datetime.date(YEAR, MONTH, 9)
    Movement.objects.create(kind="income", date=day, amount=1000, account=account, concept="a")
    Movement.objects.create(kind="expense", date=day, amount=300, account=account, concept="b")
    Movement.objects.create(kind="income", date=day, amount=999, account=account, concept="anulada", voided_at=at(9))
    Movement.objects.create(kind="income", date=datetime.date(YEAR, MONTH - 1, 9), amount=5, account=account, concept="otro mes")
    Loan.objects.create(borrower_name="Marta", amount=500, installments_count=1, disbursed_on=day, first_due_date=day)
    assert (metric("tesoreria", "Entradas del mes"), metric("tesoreria", "Salidas del mes"), metric("tesoreria", "Movimientos registrados")) == (1000, 300, 2)
    assert metric("prestamos", "Monto prestado") == 500 and metric("prestamos", "Préstamos entregados") == 1
    assert next(m for m in block("tesoreria")["metrics"] if m["label"] == "Entradas del mes")["format"] == "money"


def test_usage_events_only_allow_known_actions_and_never_store_who():
    member = client(make_user("a@x.com"))
    assert APIClient().post("/api/analytics/event/", {"module": "directorio", "action": "call"}, format="json").status_code == 401
    assert member.post("/api/analytics/event/", {"module": "directorio", "action": "call", "object_id": 7}, format="json").status_code == 204
    assert member.post("/api/analytics/event/", {"module": "festejos", "action": "share"}, format="json").status_code == 204
    for bad in ({"module": "directorio", "action": "borrar"}, {"module": "tesoreria", "action": "call"}, {"module": "x", "action": "y"}, {}):
        assert member.post("/api/analytics/event/", bad, format="json").status_code == 400
    assert member.post("/api/analytics/event/", {"module": "directorio", "action": "call", "object_id": "no"}, format="json").status_code == 204
    assert UsageEvent.objects.count() == 3 and UsageEvent.objects.filter(object_id__isnull=True).count() == 2
    assert not hasattr(UsageEvent, "user")


def test_searches_without_results_are_remembered_without_phones_or_people():
    from apps.access.models import ModuleAccess

    member = client(make_user("a@x.com"))
    for q in ("plomero", "Plomero  ", "3001112233", "fotógrafo de bodas", "ab", ""):
        assert member.get("/api/directory/contacts/", {"q": q}).status_code == 200
    assert member.get("/api/directory/contacts/", {"q": "zapatero", "page": "2"}).status_code in (200, 404)
    assert sorted(SearchMiss.objects.values_list("term", flat=True)) == ["fotografo de bodas", "plomero", "plomero"]
    assert not any(f.name in ("user", "added_by") for f in SearchMiss._meta.get_fields())
    assert ModuleAccess.objects.count() == 0


def test_search_with_results_is_not_a_miss():
    owner = make_user("a@x.com")
    category = ContactCategory.objects.get(slug="domicilios-y-mensajeria")
    Contact.objects.create(name="Juan", phone="+57 300 111 2233", phone_digits="573001112233", category=category, status="published", added_by=owner)
    client(owner).get("/api/directory/contacts/", {"q": "juan"})
    assert SearchMiss.objects.count() == 0


def test_super_admin_endpoint_and_period_validation():
    boss = client(make_user("s@x.com", is_staff=True, is_superuser=True))
    admin = client(make_user("ad@x.com", is_staff=True))
    assert admin.get("/api/admin/analytics/modules/").status_code == 403
    assert APIClient().get("/api/admin/analytics/modules/").status_code == 401
    data = boss.get("/api/admin/analytics/modules/", {"year": YEAR, "month": MONTH}).json()
    assert {b["key"] for b in data["modules"]} >= {"blog", "festejos", "alimentacion", "eventos", "portal", "informacion", "directorio", "tesoreria", "prestamos", "cuentas"}
    assert boss.get("/api/admin/analytics/modules/", {"year": "x"}).status_code == 400
    assert boss.get("/api/admin/analytics/modules/", {"year": 2026, "month": 13}).status_code == 400
    assert boss.get("/api/admin/analytics/modules/").json()["month"] == timezone.localdate().month


def test_deployments_command_and_listing_by_month():
    out = StringIO()
    call_command("registrar_despliegue", "--parte", "backend", "--commit", "abcdef1234567890", "--resumen", "Menú agrupado", stdout=out)
    assert "Despliegue registrado" in out.getvalue()
    item = Deployment.objects.get(summary="Menú agrupado")
    assert item.commit == "abcdef1234567890" and not item.backfilled
    Deployment.objects.filter(pk=item.pk).update(deployed_at=at(15))
    Deployment.objects.create(part="frontend", summary="Otro mes", deployed_at=timezone.make_aware(datetime.datetime(2026, 8, 15), TZ))
    listed = deployments(YEAR, MONTH)
    assert [d["summary"] for d in listed] == ["Menú agrupado"] and listed[0]["commit"] == "abcdef123456"


def test_history_is_loaded_from_the_migration():
    assert Deployment.objects.filter(backfilled=True, commit="a0225e5").count() == 2
    assert Deployment.objects.filter(backfilled=True, commit="c8d3f0b").count() == 1


def test_monthly_report_includes_modules_and_deployments_and_stays_frozen():
    boss = make_user("s@x.com", is_staff=True, is_superuser=True)
    Deployment.objects.create(part="backend", summary="Tesorería", deployed_at=at(20))
    view("/blog/algo")
    report, created = generate_report(YEAR, MONTH)
    assert created
    data = report.data
    assert {b["key"] for b in data["modules"]} >= {"blog", "directorio"} and data["deployments"][0]["summary"] == "Tesorería"
    titles = [s["title"] for s in data["sections"]]
    assert "Directorio de contactos" in titles and titles[-1] == "Despliegues"
    deploy_text = data["sections"][-1]["text"]
    assert deploy_text.startswith("Se hizo 1 despliegue en septiembre.")
    assert "20/09" in deploy_text and "Tesorería" in deploy_text
    # Un reporte ya generado no se recalcula, aunque después cambien los datos.
    Deployment.objects.create(part="frontend", summary="Tarde", deployed_at=at(25))
    again, created_again = generate_report(YEAR, MONTH)
    assert not created_again and len(again.data["deployments"]) == 1 and MonthlyReport.objects.count() == 1
    assert boss


def test_sections_read_well_in_spanish():
    texts = {s["title"]: s["text"] for s in module_sections(module_stats(YEAR, MONTH))}
    assert texts["Blog"].startswith("0 visitas de 0 personas; artículos publicados: 0")
    view("/blog/algo")
    assert {s["title"]: s["text"] for s in module_sections(module_stats(YEAR, MONTH))}["Blog"].startswith("1 visita de 1 persona;")
    assert "$" in texts["Tesorería"] and "visitas" not in texts["Tesorería"]
    assert texts["Directorio de contactos"].endswith(".")


def test_deployment_summary_can_come_from_standard_input(monkeypatch):
    import io
    import sys

    monkeypatch.setattr(sys, "stdin", io.StringIO("Menú «agrupado» con \"comillas\""))
    call_command("registrar_despliegue", "--parte", "frontend", "--commit", "abc1234", "--resumen", "-", stdout=StringIO())
    assert Deployment.objects.get(commit="abc1234").summary == "Menú «agrupado» con \"comillas\""
