import datetime

import pytest
from django.contrib.auth import get_user_model
from rest_framework.test import APIClient

from apps.events.models import Event, EventField, EventRegistration

pytestmark = pytest.mark.django_db


@pytest.fixture
def api():
    admin = get_user_model().objects.create_user(email="admin@x.com", password="ClaveSegura123", is_staff=True)
    client = APIClient()
    client.force_authenticate(admin)
    return client


@pytest.fixture
def cierre():
    event = Event.objects.create(name="Cierre de año", starts_on=datetime.date(2026, 12, 20))
    asistira = EventField.objects.create(event=event, label="Asistirán?", kind="choice", options=["Si", "No", "Aún no sé"])
    adultas = EventField.objects.create(event=event, label="Adultas", kind="number")
    sede = EventField.objects.create(event=event, label="Sede", kind="choice", options=["Cali", "Palmira"])
    rows = [
        ("Ana", "Si", 2, "Palmira", "pending"),
        ("Bea", "Si", 1, "Cali", "approved"),
        ("Cata", "Aún no sé", 2, "Palmira", "pending"),
        ("Dora", "No", 0, "Palmira", "pending"),
        ("Eli", "Si", 1, "Palmira", "rejected"),
    ]
    for name, ok, n, city, st in rows:
        EventRegistration.objects.create(
            event=event, name=name, whatsapp="300", status=st,
            answers={str(asistira.id): ok, str(adultas.id): n, str(sede.id): city},
        )
    return event, asistira, adultas, sede


def test_summary_groups_by_sede_and_sums_numbers(api, cierre):
    event, asistira, adultas, sede = cierre
    res = api.get(f"/api/admin/events/{event.id}/summary/", {"group_by": sede.id, "filter_field": asistira.id, "filter_values": ["Si"]})
    assert res.status_code == 200
    groups = {g["name"]: g for g in res.data["groups"]}
    assert [p["name"] for p in groups["Cali"]["people"]] == ["Bea"]
    assert [p["name"] for p in groups["Palmira"]["people"]] == ["Ana"]  # Eli está rechazada
    assert groups["Palmira"]["totals"][str(adultas.id)] == 2
    assert res.data["totals"][str(adultas.id)] == 3
    assert {o["name"]: o["answer"] for o in res.data["others"]} == {"Cata": "Aún no sé", "Dora": "No"}


def test_summary_without_filter_and_only_approved(api, cierre):
    event, _, adultas, sede = cierre
    res = api.get(f"/api/admin/events/{event.id}/summary/", {"group_by": sede.id, "only_approved": "1"})
    assert res.data["people"] == 1 and res.data["totals"][str(adultas.id)] == 1


def test_summary_rejects_field_of_other_event_and_non_staff(api, cierre):
    event, *_ = cierre
    other = Event.objects.create(name="Otro", starts_on=datetime.date(2026, 12, 21))
    foreign = EventField.objects.create(event=other, label="X", kind="choice", options=["a", "b"])
    assert api.get(f"/api/admin/events/{event.id}/summary/", {"group_by": foreign.id}).status_code == 400
    assert APIClient().get(f"/api/admin/events/{event.id}/summary/").status_code in (401, 403)


def test_team_adds_and_edits_people(api, cierre):
    event, asistira, adultas, sede = cierre
    res = api.post(f"/api/admin/events/{event.id}/add-person/", {"name": "Fabi", "answers": {str(asistira.id): "Si", str(adultas.id): 2, str(sede.id): "Cali"}}, format="json")
    assert res.status_code == 201
    added = EventRegistration.objects.get(pk=res.data["id"])
    assert added.status == "approved" and added.whatsapp == "" and added.admin_notes == "Agregada por el equipo."
    summary = api.get(f"/api/admin/events/{event.id}/summary/", {"group_by": sede.id, "filter_field": asistira.id, "filter_values": ["Si"]}).data
    cali = next(g for g in summary["groups"] if g["name"] == "Cali")
    assert [p["name"] for p in cali["people"]] == ["Bea", "Fabi"] and cali["totals"][str(adultas.id)] == 3

    # «Ya no va»: cambia su respuesta y sale del conteo.
    assert api.post(f"/api/admin/event-registrations/{added.id}/edit-person/", {"answers": {str(asistira.id): "No"}}, format="json").status_code == 200
    summary = api.get(f"/api/admin/events/{event.id}/summary/", {"group_by": sede.id, "filter_field": asistira.id, "filter_values": ["Si"]}).data
    assert next(g for g in summary["groups"] if g["name"] == "Cali")["totals"][str(adultas.id)] == 1


def test_team_entry_validates(api, cierre):
    event, asistira, adultas, _ = cierre
    url = f"/api/admin/events/{event.id}/add-person/"
    assert api.post(url, {"name": ""}, format="json").status_code == 400
    assert api.post(url, {"name": "X", "answers": {str(asistira.id): "Quizás"}}, format="json").status_code == 400
    assert api.post(url, {"name": "X", "whatsapp": "123"}, format="json").status_code == 400
    assert api.post(url, {"name": "X", "whatsapp": "3001234567"}, format="json").status_code == 201
    assert APIClient().post(url, {"name": "X"}, format="json").status_code in (401, 403)


def test_team_adds_a_member_with_name_and_whatsapp_from_the_page(api, cierre):
    event, asistira, adultas, sede = cierre
    member = get_user_model().objects.create_user(email="mar@x.com", password="ClaveSegura123", first_name="María", last_name="Pérez", whatsapp="+57 300 111 2233")
    found = api.get(f"/api/admin/events/{event.id}/find-members/", {"q": "maria pe"}).json()
    assert [m["name"] for m in found] == ["María Pérez"] and found[0]["already"] is False
    assert [m["id"] for m in api.get(f"/api/admin/events/{event.id}/find-members/", {"q": "3001112233"}).json()] == [member.id]
    assert api.get(f"/api/admin/events/{event.id}/find-members/", {"q": "m"}).json() == []

    res = api.post(f"/api/admin/events/{event.id}/add-person/", {"user": member.id, "name": "Otro nombre", "whatsapp": "999", "answers": {str(asistira.id): "Si"}}, format="json")
    assert res.status_code == 201
    registration = EventRegistration.objects.get(pk=res.data["id"])
    assert (registration.user, registration.name, registration.whatsapp) == (member, "María Pérez", "+57 300 111 2233")
    # No se repite la misma persona en el evento.
    assert api.post(f"/api/admin/events/{event.id}/add-person/", {"user": member.id}, format="json").status_code == 400
    assert api.get(f"/api/admin/events/{event.id}/find-members/", {"q": "maria"}).json()[0]["already"] is True
    assert api.post(f"/api/admin/events/{event.id}/add-person/", {"user": 99999}, format="json").status_code == 400
