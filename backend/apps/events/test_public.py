"""Formulario público de inscripción y su enlace desde las noticias."""

import datetime
import io
import json

import pytest
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile
from django.utils import timezone
from PIL import Image
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import RefreshToken

from apps.businesses.models import Business
from apps.categories.models import Category
from apps.core.models import FeatureFlag
from apps.events.models import Event, EventField, EventRegistration
from apps.news.models import News
from apps.portal.models import BusinessOwner

User = get_user_model()
pytestmark = pytest.mark.django_db


def set_flag(live):
    FeatureFlag.objects.update_or_create(key="events_module", defaults={"label": "Eventos", "activate_at": None, "is_forced_active": live})


@pytest.fixture(autouse=True)
def launched(settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path
    cache.clear()  # contadores de límite de envíos
    set_flag(True)


def make_event(**kwargs):
    defaults = {"name": "Taller", "starts_on": timezone.localdate() + datetime.timedelta(days=10), "registration_open": True}
    return Event.objects.create(**{**defaults, **kwargs})


def png(name="pago.png"):
    buffer = io.BytesIO()
    Image.new("RGB", (4, 4), "red").save(buffer, "PNG")
    return SimpleUploadedFile(name, buffer.getvalue(), content_type="image/png")


def jwt_client(user):
    api = APIClient()  # con JWT real: así también se prueban las cuentas limitadas
    api.credentials(HTTP_AUTHORIZATION=f"Bearer {RefreshToken.for_user(user).access_token}")
    return api


def form_url(event):
    return f"/api/events/{event.slug}/registration/"


def submit(api, event, **data):
    payload = {"name": "Ana", "whatsapp": "300 111 2233", **data}
    if isinstance(payload.get("answers"), dict):
        payload["answers"] = json.dumps(payload["answers"])
    return api.post(form_url(event), payload, format="multipart")


def test_before_launch_only_the_team_sees_the_form():
    set_flag(False)
    event = make_event()
    assert APIClient().get(form_url(event)).status_code == 404
    assert submit(APIClient(), event).status_code == 404
    normal = User.objects.create_user(email="n@x.com", password="ClaveSegura123", is_approved=True)
    assert jwt_client(normal).get(form_url(event)).status_code == 404
    admin = User.objects.create_user(email="a@x.com", password="ClaveSegura123", is_staff=True)
    response = jwt_client(admin).get(form_url(event))
    assert response.status_code == 200 and response.json()["preview"] is True


def test_visitor_registers_pending_and_answers_are_validated():
    event = make_event()
    sede = EventField.objects.create(event=event, label="Sede", kind="choice", options=["Cali", "Palmira"], required=True)
    people = EventField.objects.create(event=event, label="Personas", kind="number")
    attend = EventField.objects.create(event=event, label="¿Vas?", kind="yes_no", required=True)
    EventField.objects.create(event=event, label="Oculto", kind="text", required=True, is_active=False)

    bad = submit(APIClient(), event, whatsapp="123", answers={str(sede.id): "Bogotá", str(people.id): "dos"})
    assert bad.status_code == 400
    assert {"whatsapp", f"field_{sede.id}", f"field_{people.id}", f"field_{attend.id}"} <= set(bad.json())
    assert not EventRegistration.objects.exists()

    ok = submit(APIClient(), event, answers={str(sede.id): "Cali", str(people.id): "3", str(attend.id): False, "999": "colado"})
    assert ok.status_code == 201, ok.content
    registration = EventRegistration.objects.get()
    assert registration.status == "pending" and registration.user is None
    assert registration.whatsapp == "+57 300 111 2233"
    assert registration.answers == {str(sede.id): "Cali", str(people.id): 3, str(attend.id): False}
    assert ok.json()["registration"]["edit_token"] == registration.edit_token
    # Nadie ve inscripciones ajenas al abrir el formulario.
    assert APIClient().get(form_url(event)).json()["registration"] is None


def test_closed_form_and_honeypot_reject_submissions():
    assert submit(APIClient(), make_event(registration_open=False)).status_code == 400
    assert submit(APIClient(), make_event(), website="http://spam").status_code == 400
    assert not EventRegistration.objects.exists()


def test_proof_only_with_fee_and_can_be_uploaded_later():
    free = make_event(name="Gratis")
    assert submit(APIClient(), free, payment_proof=png()).status_code == 400

    paid = make_event(name="Pago", has_fee=True, fee_amount=20000)
    token = submit(APIClient(), paid).json()["registration"]["edit_token"]
    registration = EventRegistration.objects.get(edit_token=token)
    assert registration.payment_status == "missing"
    registration.status = "approved"
    registration.save()

    url = f"/api/events/registrations/{token}/"
    fake = SimpleUploadedFile("virus.html", b"<script>alert(1)</script>", content_type="image/png")
    assert APIClient().patch(url, {"payment_proof": fake}, format="multipart").status_code == 400

    # Se puede subir aunque las inscripciones ya estén cerradas, sin perder la aprobación.
    paid.registration_open = False
    paid.save()
    done = APIClient().patch(url, {"payment_proof": png("mi pago.html")}, format="multipart")
    assert done.status_code == 200, done.content
    registration.refresh_from_db()
    assert registration.payment_status == "uploaded" and registration.status == "approved"
    assert registration.payment_proof.name.endswith(".png") and "mi pago" not in registration.payment_proof.name
    assert APIClient().patch(url, {"name": "Otra"}, format="multipart").status_code == 400  # cerradas

    registration.payment_status = "verified"
    registration.save()
    assert APIClient().patch(url, {"payment_proof": png()}, format="multipart").status_code == 400


def test_editing_data_returns_to_pending_and_rejected_is_locked():
    event = make_event()
    token = submit(APIClient(), event).json()["registration"]["edit_token"]
    registration = EventRegistration.objects.get()
    registration.status = "approved"
    registration.save()
    url = f"/api/events/registrations/{token}/"

    same = APIClient().patch(url, {"name": "Ana", "whatsapp": registration.whatsapp}, format="multipart")
    assert same.json()["registration"]["status"] == "approved"
    changed = APIClient().patch(url, {"name": "Ana María"}, format="multipart")
    assert changed.json()["registration"]["status"] == "pending"

    registration.refresh_from_db()
    registration.status = "rejected"
    registration.save()
    assert APIClient().patch(url, {"name": "Otra"}, format="multipart").status_code == 400
    assert APIClient().get("/api/events/registrations/no-existe/").status_code == 404


def test_required_file_field():
    event = make_event()
    doc = EventField.objects.create(event=event, label="Documento", kind="file", required=True)
    assert submit(APIClient(), event).status_code == 400
    ok = submit(APIClient(), event, **{f"file_{doc.id}": png()})
    assert ok.status_code == 201 and str(doc.id) in ok.json()["registration"]["files"]


@pytest.mark.parametrize("extra", [{"is_approved": True}, {"is_approved": False}, {"is_approved": True, "account_type": "portal"}])
def test_any_account_can_register_once(extra):
    event = make_event()
    user = User.objects.create_user(email="u@x.com", password="ClaveSegura123", **extra)
    api = jwt_client(user)
    assert submit(api, event).status_code == 201
    assert submit(api, event).status_code == 400  # una por cuenta
    assert EventRegistration.objects.get().user == user
    assert api.get(form_url(event)).json()["registration"]["name"] == "Ana"


def test_news_banner_exposes_event_only_when_form_is_available():
    admin = User.objects.create_user(email="a@x.com", password="ClaveSegura123", is_staff=True)
    event = make_event()
    now = timezone.now()
    News.objects.create(
        title="Inscríbete", image_desktop="a.png", image_mobile="b.png", visibility="public", event=event,
        published_at=now - datetime.timedelta(days=1), expires_at=now + datetime.timedelta(days=1), created_by=admin,
    )
    assert APIClient().get("/api/news/active/").json()[0]["event_slug"] == event.slug
    set_flag(False)
    assert APIClient().get("/api/news/active/").json()[0]["event_slug"] is None
    assert jwt_client(admin).get("/api/news/active/").json()[0]["event_slug"] == event.slug
    # El admin puede vincular y desvincular el evento.
    news = News.objects.get()
    assert jwt_client(admin).patch(f"/api/news/{news.id}/", {"event": ""}, format="multipart").status_code == 200
    news.refresh_from_db()
    assert news.event is None


def test_form_prefills_from_the_account_and_never_for_visitors():
    event = make_event()
    user = User.objects.create_user(
        email="p@x.com", password="ClaveSegura123", first_name="Paula", last_name="Ríos", whatsapp="+57 300 999 8877", is_approved=True
    )
    assert jwt_client(user).get(form_url(event)).json()["prefill"] == {"name": "Paula Ríos", "whatsapp": "+57 300 999 8877"}
    assert APIClient().get(form_url(event)).json()["prefill"] is None


def test_system_fields_offer_and_accept_only_real_data():
    category = Category.objects.create(name="Repostería")
    owner = User.objects.create_user(email="d@x.com", password="ClaveSegura123", is_approved=True)
    other = User.objects.create_user(email="o@x.com", password="ClaveSegura123", is_approved=True)

    def business(name, user, status="approved"):
        return Business.objects.create(owner=user, name=name, category=category, city="Cali", department="Valle", status=status)

    mine = business("Mío", owner)
    pending = business("En espera", owner, status="pending")
    assigned = business("Asignado", other)
    selling = business("Solo vendo", other)
    BusinessOwner.objects.create(user=owner, business=assigned, role="owner")
    BusinessOwner.objects.create(user=owner, business=selling, role="seller")

    event = make_event()
    field = EventField.objects.create(event=event, label="Tu emprendimiento", kind="my_business", required=True)
    directory = EventField.objects.create(event=event, label="¿Quién te invitó?", kind="business")

    # Visitante: no recibe ningún emprendimiento propio y no puede colar uno ajeno.
    visitor = APIClient().get(form_url(event)).json()["fields"]
    assert visitor[0]["choices"] == [] and {c["name"] for c in visitor[1]["choices"]} == {"Mío", "Asignado", "Solo vendo"}
    assert submit(APIClient(), event, answers={str(field.id): mine.id}).status_code == 400

    api = jwt_client(owner)
    assert {c["name"] for c in api.get(form_url(event)).json()["fields"][0]["choices"]} == {"Mío", "Asignado"}
    for foreign in (selling.id, pending.id, 999999, "abc"):
        assert submit(api, event, answers={str(field.id): foreign}).status_code == 400
    ok = submit(api, event, answers={str(field.id): mine.id, str(directory.id): selling.id})
    assert ok.status_code == 201, ok.content
    registration = EventRegistration.objects.get()
    assert registration.answers[str(field.id)] == {"id": mine.id, "name": "Mío"}

    # El admin ve el nombre.
    admin = User.objects.create_user(email="a@x.com", password="ClaveSegura123", is_staff=True)
    row = jwt_client(admin).get(f"/api/admin/event-registrations/{registration.id}/").json()
    assert [a["value"] for a in row["answers_display"]] == ["Mío", "Solo vendo"]


def test_private_edit_token_is_never_stored_in_analytics():
    from apps.core.models import PageView

    response = APIClient().post(
        "/api/analytics/pageview/", {"session_id": "s", "path": "/eventos/x/inscripcion?token=SECRETO&ref=qr"}, format="json"
    )
    assert response.status_code == 201, response.content
    APIClient().post("/api/analytics/pageview/", {"session_id": "s", "path": "/eventos/x/inscripcion/?token=SECRETO"}, format="json")
    assert sorted(PageView.objects.values_list("path", flat=True)) == ["/eventos/x/inscripcion/", "/eventos/x/inscripcion?ref=qr"]
