import datetime

import pytest
from django.contrib.auth import get_user_model
from django.core.management import call_command
from rest_framework.test import APIClient

from apps.businesses.models import Business
from apps.categories.models import Category
from apps.events.models import Event, EventParticipant
from apps.portal.models import BusinessOwner, ContactClick

User = get_user_model()
pytestmark = pytest.mark.django_db


@pytest.fixture
def category():
    return Category.objects.create(name="Varios")


def biz(category, name, whatsapp="", status="approved"):
    owner = User.objects.create_user(email=f"{name.lower().replace(' ', '')}@x.com", password="ClaveSegura123")
    return Business.objects.create(owner=owner, name=name, category=category, city="Cali", department="Valle", whatsapp=whatsapp, status=status)


def admin_client():
    admin = User.objects.create_user(email="admin@x.com", password="ClaveSegura123", is_staff=True)
    api = APIClient()
    api.force_authenticate(admin)
    return api


def write_list(tmp_path, text):
    path = tmp_path / "inscritos.tsv"
    path.write_text(text, encoding="utf-8")
    return str(path)


def test_import_links_by_name_and_phone_and_is_idempotent(tmp_path, category):
    caprichosa = biz(category, "Caprichosa | Repostería", "+57 311 769 5489")
    dpelos = biz(category, "D’pelos", "+57 350 423 5292")
    User.objects.create_user(email="laura@x.com", password="ClaveSegura123", whatsapp="+57 350 423 5292")
    lista = write_list(
        tmp_path,
        "MARCA\tRESPONSABLE\tCONTACTO\n"
        "Caprichosa repostería\tMaría Camila\t3117695489\n"
        "Depelos\tLaura Otero\t3504235292\n"
        "Aderezzi\tYesid Parra\t3158603335\n"
        "Aderezzi\tYesid Parra\t3158603335\n",  # repetida en la lista
    )
    args = [lista, "--evento", "Festival", "--fecha", "2026-11-28", "--etiqueta", "Fest"]
    call_command("importar_inscritos_evento", *args, "--dry-run")
    assert not Event.objects.exists()

    call_command("importar_inscritos_evento", *args)
    call_command("importar_inscritos_evento", *args)  # idempotente
    event = Event.objects.get()
    assert event.short_label == "Fest" and event.participants.count() == 3
    assert EventParticipant.objects.get(brand_name="Caprichosa repostería").business == caprichosa
    depelos = EventParticipant.objects.get(brand_name="Depelos")
    assert depelos.business == dpelos and depelos.user.email == "laura@x.com"  # por WhatsApp
    assert EventParticipant.objects.get(brand_name="Aderezzi").business is None


def test_admin_list_marks_event_and_owner_and_filters(category):
    in_fest = biz(category, "En el fest")
    with_owner = biz(category, "Con dueña")
    BusinessOwner.objects.create(user=with_owner.owner, business=with_owner, role="owner")
    old = Event.objects.create(name="Viejo", short_label="Viejo", starts_on=datetime.date(2020, 1, 1))
    fest = Event.objects.create(name="Festival", short_label="Fest", starts_on=datetime.date.today())
    EventParticipant.objects.create(event=fest, brand_name="En el fest", business=in_fest)
    EventParticipant.objects.create(event=old, brand_name="Con dueña", business=with_owner)

    api = admin_client()
    rows = {r["name"]: r for r in api.get("/api/admin/businesses/").json()["results"]}
    assert rows["En el fest"]["events"] == [{"id": fest.id, "label": "Fest", "name": "Festival"}]
    assert rows["Con dueña"]["events"] == []  # el evento viejo ya no se etiqueta
    assert rows["En el fest"]["has_owner"] is False and rows["Con dueña"]["has_owner"] is True

    names = lambda q: {r["name"] for r in api.get(f"/api/admin/businesses/?{q}").json()["results"]}
    assert names(f"event={fest.id}") == {"En el fest"}
    assert names("has_owner=false") == {"En el fest"}
    assert names("has_owner=true") == {"Con dueña"}

    events = api.get("/api/admin/events/").json()
    assert {e["label"] for e in events} == {"Fest", "Viejo"}
    assert APIClient().get("/api/admin/events/").status_code in (401, 403)


def test_contact_click_is_recorded_except_for_the_business_team(category):
    business = biz(category, "Clics")
    api = APIClient()
    assert api.post(f"/api/businesses/{business.id}/contact-click/", {"channel": "whatsapp", "session_id": "s1"}, format="json").status_code == 204
    assert api.post(f"/api/businesses/{business.id}/contact-click/", {"channel": "fax"}, format="json").status_code == 400
    BusinessOwner.objects.create(user=business.owner, business=business, role="owner")
    team = APIClient()
    team.force_authenticate(business.owner)
    team.post(f"/api/businesses/{business.id}/contact-click/", {"channel": "instagram"}, format="json")
    assert list(ContactClick.objects.values_list("channel", flat=True)) == ["whatsapp"]


def test_register_saves_signup_source():
    response = APIClient().post(
        "/api/auth/register/",
        {
            "email": "fest@example.com", "password": "ClaveSegura123", "first_name": "Fest", "last_name": "Usuaria",
            "whatsapp": "+57 300 000 0001", "signup_source": "  fest-2026-11" + "x" * 80,
        },
        format="json",
    )
    assert response.status_code == 201, response.content
    assert User.objects.get(email="fest@example.com").signup_source == ("fest-2026-11" + "x" * 80)[:60]


# ---------------------------------------------------------------------------
# Inscripciones: eventos, campos del formulario y bandeja del admin
# ---------------------------------------------------------------------------

from django.core.files.uploadedfile import SimpleUploadedFile  # noqa: E402

from apps.events.models import EventField, EventRegistration  # noqa: E402
from apps.events.services import is_events_module_live, whatsapp_messages  # noqa: E402


def make_event(**kwargs):
    defaults = {"name": "Taller de lactancia", "starts_on": datetime.date(2026, 12, 20)}
    return Event.objects.create(**{**defaults, **kwargs})


def make_registration(event, **kwargs):
    defaults = {"name": "Ana Pérez", "whatsapp": "+57 300 111 2233"}
    return EventRegistration.objects.create(event=event, **{**defaults, **kwargs})


def test_event_admin_crud_creates_unique_slug_and_clears_fee():
    api = admin_client()
    payload = {"name": "Festival", "kind": "festival", "starts_on": "2026-12-20", "has_fee": True, "fee_amount": 20000}
    first = api.post("/api/admin/events/", payload, format="json")
    second = api.post("/api/admin/events/", payload, format="json")
    assert first.status_code == 201 and second.status_code == 201
    assert first.json()["slug"] == "festival" and second.json()["slug"] == "festival-2"

    edited = api.patch(f"/api/admin/events/{first.json()['id']}/", {"has_fee": False}, format="json").json()
    assert edited["has_fee"] is False and edited["fee_amount"] is None
    assert api.post("/api/admin/events/", {**payload, "ends_on": "2026-12-01"}, format="json").status_code == 400

    assert api.delete(f"/api/admin/events/{first.json()['id']}/").status_code == 204
    for method in ("get", "post"):
        assert getattr(APIClient(), method)("/api/admin/events/").status_code in (401, 403)
    normal = APIClient()
    normal.force_authenticate(User.objects.create_user(email="n@x.com", password="ClaveSegura123"))
    assert normal.get("/api/admin/events/").status_code == 403


def test_form_fields_validate_options_and_reorder():
    api = admin_client()
    event = make_event()
    base = {"event": event.id, "label": "Sede", "kind": "choice", "required": True}
    assert api.post("/api/admin/event-fields/", {**base, "options": ["Cali"]}, format="json").status_code == 400
    assert api.post("/api/admin/event-fields/", {**base, "options": ["Cali", "Cali"]}, format="json").status_code == 400

    sede = api.post("/api/admin/event-fields/", {**base, "options": [" Cali ", "Palmira"]}, format="json").json()
    personas = api.post("/api/admin/event-fields/", {"event": event.id, "label": "Personas", "kind": "number", "options": ["x"]}, format="json").json()
    assert sede["options"] == ["Cali", "Palmira"] and personas["options"] == []  # solo «elegir» guarda opciones
    assert (sede["order"], personas["order"]) == (0, 1)

    url = f"/api/admin/events/{event.id}/fields/reorder/"
    assert api.post(url, {"ids": [personas["id"], sede["id"]]}, format="json").status_code == 200
    assert [f["label"] for f in api.get(f"/api/admin/event-fields/?event={event.id}").json()] == ["Personas", "Sede"]
    assert api.post(url, {"ids": [sede["id"]]}, format="json").status_code == 400  # faltan campos

    other = make_event(name="Otro")
    assert api.patch(f"/api/admin/event-fields/{sede['id']}/", {"event": other.id}, format="json").status_code == 400
    assert APIClient().get("/api/admin/event-fields/").status_code in (401, 403)


def test_registration_review_and_payment_flow():
    api = admin_client()
    free = make_event(name="Gratis")
    paid = make_event(name="De pago", has_fee=True, fee_amount=30000)
    reg = make_registration(paid, payment_status="missing")

    assert reg.status == "pending" and reg.edit_token
    # No hay comprobante todavía: no se puede verificar el pago.
    assert api.post(f"/api/admin/event-registrations/{reg.id}/verify-payment/").status_code == 400

    reg.payment_proof = SimpleUploadedFile("pago.png", b"x", content_type="image/png")
    reg.payment_status = "uploaded"
    reg.save()
    approved = api.post(f"/api/admin/event-registrations/{reg.id}/approve/").json()
    assert approved["status"] == "approved" and approved["reviewed_at"]
    verified = api.post(f"/api/admin/event-registrations/{reg.id}/verify-payment/").json()
    assert verified["payment_status"] == "verified" and verified["payment_proof"]
    assert api.post(f"/api/admin/event-registrations/{reg.id}/reject/").json()["status"] == "rejected"

    gratis = make_registration(free, name="Sin cuota")
    assert api.post(f"/api/admin/event-registrations/{gratis.id}/verify-payment/").status_code == 400
    assert api.patch(f"/api/admin/event-registrations/{gratis.id}/", {"admin_notes": "Llamar", "status": "approved"}, format="json").status_code == 200
    gratis.refresh_from_db()
    assert gratis.admin_notes == "Llamar" and gratis.status == "pending"  # el estado solo cambia con approve/reject


def test_registration_list_filters_answers_and_permissions():
    api = admin_client()
    event = make_event()
    sede = EventField.objects.create(event=event, label="Sede", kind="choice", options=["Cali", "Palmira"])
    asistir = EventField.objects.create(event=event, label="¿Asistes?", kind="yes_no", order=1)
    make_registration(event, name="Ana", answers={str(sede.id): "Cali", str(asistir.id): True})
    make_registration(event, name="Beto", whatsapp="+57 310 000 0000", status="approved")
    make_registration(make_event(name="Otro"), name="De otro evento")

    rows = api.get(f"/api/admin/event-registrations/?event={event.id}").json()["results"]
    assert {r["name"] for r in rows} == {"Ana", "Beto"}
    ana = next(r for r in rows if r["name"] == "Ana")
    assert [(a["label"], a["value"]) for a in ana["answers_display"]] == [("Sede", "Cali"), ("¿Asistes?", True)]

    def names(query):
        return {r["name"] for r in api.get(f"/api/admin/event-registrations/?event={event.id}&{query}").json()["results"]}

    assert names("status=approved") == {"Beto"}
    assert names("search=3100000") == {"Beto"}
    assert APIClient().get("/api/admin/event-registrations/").status_code in (401, 403)
    normal = APIClient()
    normal.force_authenticate(User.objects.create_user(email="n@x.com", password="ClaveSegura123"))
    assert normal.get("/api/admin/event-registrations/").status_code == 403


def test_whatsapp_messages_use_templates_and_skip_proof_without_fee(settings):
    settings.FRONTEND_URL = "https://tribuparidas.com/directorio/"
    event = make_event(whatsapp_templates={"approved": "¡Listo {nombre}! {evento} {desconocido}"})
    reg = make_registration(event)
    messages = whatsapp_messages(reg)
    assert messages["approved"] == "¡Listo Ana Pérez! Taller de lactancia {desconocido}"
    assert reg.edit_token in messages["received"] and "tribuparidas.com/directorio/eventos/taller-de-lactancia/inscripcion" in messages["received"]
    assert "missing_proof" not in messages

    event.has_fee = True
    assert "missing_proof" in whatsapp_messages(reg)


def test_events_module_live_follows_the_flag():
    from apps.core.models import FeatureFlag

    FeatureFlag.objects.get_or_create(key="events_module", defaults={"label": "Eventos", "activate_at": None, "is_forced_active": False})
    assert is_events_module_live() is False  # la migración lo crea apagado
    FeatureFlag.objects.filter(key="events_module").update(is_forced_active=True)
    assert is_events_module_live() is True
    FeatureFlag.objects.all().delete()
    assert is_events_module_live() is True  # sin flag (entorno sin migrar) = activo


# ---------------------------------------------------------------------------
# Madrinas por evento
# ---------------------------------------------------------------------------

from apps.access.models import ModuleAccess  # noqa: E402


def madrina_client(events=(), **actions):
    user = User.objects.create_user(email=f"madrina{User.objects.count()}@x.com", password="ClaveSegura123")
    access = ModuleAccess.objects.create(user=user, module="eventos", **actions)
    access.events.set(events)
    api = APIClient()
    api.force_authenticate(user)
    return api


def test_madrina_only_sees_and_edits_her_events():
    mine, other = make_event(name="Mío"), make_event(name="Ajeno")
    EventField.objects.create(event=mine, label="Sede", kind="text")
    EventField.objects.create(event=other, label="Otro", kind="text")
    reg_mine, reg_other = make_registration(mine), make_registration(other, name="De otro")
    api = madrina_client([mine], can_approve=True, can_edit=True)

    assert [e["name"] for e in api.get("/api/admin/events/").json()] == ["Mío"]
    assert api.get(f"/api/admin/events/{other.id}/").status_code == 404
    assert [f["label"] for f in api.get("/api/admin/event-fields/").json()] == ["Sede"]
    assert [r["name"] for r in api.get("/api/admin/event-registrations/").json()["results"]] == ["Ana Pérez"]

    assert api.post(f"/api/admin/event-registrations/{reg_mine.id}/approve/").status_code == 200
    assert api.post(f"/api/admin/event-registrations/{reg_other.id}/approve/").status_code == 404
    assert api.patch(f"/api/admin/events/{mine.id}/", {"location": "Cali"}, format="json").status_code == 200
    assert api.patch(f"/api/admin/events/{other.id}/", {"location": "Cali"}, format="json").status_code == 404
    # No puede crear campos en un evento que no es suyo.
    assert api.post("/api/admin/event-fields/", {"event": other.id, "label": "X", "kind": "text"}, format="json").status_code == 400
    assert api.post("/api/admin/event-fields/", {"event": mine.id, "label": "X", "kind": "text"}, format="json").status_code == 201


def test_madrina_actions_follow_her_checkboxes():
    event = make_event()
    reg = make_registration(event)
    view_only = madrina_client([event], can_edit=True)  # solo editar
    assert view_only.get("/api/admin/event-registrations/").status_code == 200
    assert view_only.post(f"/api/admin/event-registrations/{reg.id}/approve/").status_code == 403
    assert view_only.delete(f"/api/admin/event-registrations/{reg.id}/").status_code == 403
    assert view_only.post("/api/admin/events/", {"name": "Nuevo", "starts_on": "2026-12-30"}, format="json").status_code == 403

    deleter = madrina_client([event], can_delete=True)
    assert deleter.delete(f"/api/admin/event-registrations/{reg.id}/").status_code == 204

    no_module = APIClient()
    no_module.force_authenticate(User.objects.create_user(email="sin@x.com", password="ClaveSegura123"))
    assert no_module.get("/api/admin/event-registrations/").status_code == 403


def test_madrina_for_all_events_can_create_but_a_scoped_one_cannot():
    event = make_event()
    payload = {"name": "Nuevo", "starts_on": "2026-12-30"}
    assert madrina_client([], can_add=True).post("/api/admin/events/", payload, format="json").status_code == 201
    assert madrina_client([event], can_add=True).post("/api/admin/events/", payload, format="json").status_code == 403


def test_super_admin_assigns_events_to_a_madrina():
    one, two = make_event(name="Uno"), make_event(name="Dos")
    madrina = User.objects.create_user(email="m@x.com", password="ClaveSegura123")
    boss = APIClient()
    boss.force_authenticate(User.objects.create_superuser(email="boss@x.com", password="ClaveSegura123"))
    body = {"access": [{"module": "eventos", "can_approve": True, "events": [one.id]}]}
    response = boss.put(f"/api/admin/madrinas/{madrina.id}/", body, format="json")
    assert response.status_code == 200, response.content
    assert response.json()["access"][0]["events"] == [{"id": one.id, "name": "Uno"}]

    api = APIClient()
    api.force_authenticate(madrina)
    assert [e["name"] for e in api.get("/api/admin/events/").json()] == ["Uno"]
    assert api.get("/api/me/").json()["module_access"]["eventos"]["events"] == [one.id]

    # Los eventos solo aplican al módulo de eventos.
    bad = {"access": [{"module": "festejos", "can_add": True, "events": [two.id]}]}
    assert boss.put(f"/api/admin/madrinas/{madrina.id}/", bad, format="json").status_code == 400
