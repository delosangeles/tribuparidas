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
