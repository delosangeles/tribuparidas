import datetime
import io

import pytest
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.utils import timezone
from openpyxl import load_workbook
from PIL import Image
from rest_framework.test import APIClient

from apps.core.models import FeatureFlag
from apps.events.models import Event, EventRegistration
from apps.tesoreria.models import Account, Movement, TesoreriaAccess

User = get_user_model()
pytestmark = pytest.mark.django_db
BASE = "/api/admin/treasury"


def set_flag(live):
    FeatureFlag.objects.update_or_create(key="tesoreria_module", defaults={"label": "Tesorería", "activate_at": None, "is_forced_active": live})


@pytest.fixture(autouse=True)
def launched(settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path / "media"
    settings.PRIVATE_MEDIA_ROOT = tmp_path / "private"
    set_flag(True)


def make_user(email, **kwargs):
    return User.objects.create_user(email=email, password="ClaveSegura123", **kwargs)


def client(user):
    api = APIClient()
    api.force_authenticate(user)
    return api


def boss():
    return client(make_user("super@x.com", is_staff=True, is_superuser=True))


def member(email="teso@x.com", staff=False, **perms):
    user = make_user(email, is_staff=staff)
    TesoreriaAccess.objects.create(user=user, **perms)
    return user


def account(name="Laura", entity="Nequi", opening=0, **kwargs):
    return Account.objects.create(holder_name=name, entity=entity, opening_balance=opening, **kwargs)


def move(api, **data):
    payload = {"kind": "income", "date": timezone.localdate().isoformat(), "amount": 1000, "concept": "Aporte", **data}
    return api.post(f"{BASE}/movements/", payload, format="json")


def balances(api):
    return {a["id"]: a["balance"] for a in api.get(f"{BASE}/accounts/").json()}


def png():
    buffer = io.BytesIO()
    Image.new("RGB", (4, 4), "red").save(buffer, "PNG")
    return SimpleUploadedFile("factura.png", buffer.getvalue(), content_type="image/png")


def test_being_admin_is_not_enough():
    admin = client(make_user("admin@x.com", is_staff=True))
    visitor = APIClient()
    for url in ("accounts/", "movements/", "movements/export/", "options/", "event-payments/", "events-report/", "access/"):
        assert admin.get(f"{BASE}/{url}").status_code == 403, url
        assert visitor.get(f"{BASE}/{url}").status_code == 401, url
    assert admin.get("/api/me/").json()["treasury_access"] is None


def test_each_permission_is_separate():
    pocket = account()
    viewer = client(member("ver@x.com"))
    adder = client(member("add@x.com", can_add=True))
    assert viewer.get(f"{BASE}/accounts/").status_code == 200
    assert move(viewer, account=pocket.id).status_code == 403
    assert viewer.post(f"{BASE}/accounts/", {"holder_name": "X", "entity": "Y"}).status_code == 403

    created = move(adder, account=pocket.id)
    assert created.status_code == 201
    url = f"{BASE}/movements/{created.json()['id']}/"
    assert adder.patch(url, {"amount": 5}).status_code == 403
    assert adder.post(f"{url}void/", {"reason": "x"}).status_code == 403
    assert adder.delete(url).status_code in (403, 405)
    assert adder.get(f"{BASE}/access/").status_code == 403


def test_only_super_admin_grants_access():
    api = boss()
    someone = make_user("nueva@x.com")
    assert api.put(f"{BASE}/access/{someone.id}/", {"can_add": True}, format="json").status_code == 200
    assert client(someone).get("/api/me/").json()["treasury_access"] == {"add": True, "edit": False, "void": False}
    assert api.delete(f"{BASE}/access/{someone.id}/").status_code == 204
    assert client(User.objects.get(pk=someone.pk)).get(f"{BASE}/accounts/").status_code == 403


def test_before_launch_only_super_admin():
    set_flag(False)
    assert client(member(can_add=True)).get(f"{BASE}/accounts/").status_code == 403
    assert boss().get(f"{BASE}/accounts/").status_code == 200


def test_balances_with_income_expense_transfer_and_void():
    api = boss()
    nequi, cash = account(opening=100_000), account("Ana", "Efectivo")
    move(api, account=nequi.id, amount=50_000)
    expense = move(api, kind="expense", account=nequi.id, amount=30_000).json()
    assert move(api, kind="transfer", account=nequi.id, to_account=cash.id, amount=20_000).status_code == 201
    assert balances(api) == {nequi.id: 100_000, cash.id: 20_000}

    url = f"{BASE}/movements/{expense['id']}/"
    assert api.post(f"{url}void/", {}).status_code == 400  # sin motivo no se anula
    assert api.post(f"{url}void/", {"reason": "Duplicado"}).status_code == 200
    assert balances(api)[nequi.id] == 130_000
    assert api.patch(url, {"amount": 1}).status_code == 400
    assert Movement.objects.count() == 3  # nada se borra


def test_movement_validation():
    api = boss()
    pocket, closed = account(), account("Vieja", "Banco", is_active=False)
    tomorrow = (timezone.localdate() + datetime.timedelta(days=1)).isoformat()
    assert move(api, account=pocket.id, amount=0).status_code == 400
    assert move(api, account=pocket.id, date=tomorrow).status_code == 400
    assert move(api, account=closed.id).status_code == 400
    assert move(api, kind="transfer", account=pocket.id).status_code == 400
    assert move(api, kind="transfer", account=pocket.id, to_account=pocket.id).status_code == 400
    assert api.get(f"{BASE}/movements/", {"account": "abc"}).status_code == 400
    assert api.get(f"{BASE}/movements/", {"date_from": "2026-13-40"}).status_code == 400


def test_account_with_movements_is_not_deleted():
    api = boss()
    pocket = account()
    created = api.post(f"{BASE}/accounts/", {"holder_name": "Ana", "entity": "Efectivo", "opening_balance": 7000}, format="json")
    assert created.status_code == 201 and created.json()["balance"] == 7000
    assert api.patch(f"{BASE}/accounts/{created.json()['id']}/", {"opening_balance": 9000}, format="json").json()["balance"] == 9000
    move(api, account=pocket.id)
    assert api.delete(f"{BASE}/accounts/{pocket.id}/").status_code == 400
    assert api.delete(f"{BASE}/accounts/{created.json()['id']}/").status_code == 204


def test_receipt_is_private():
    api = boss()
    pocket = account()
    data = {"kind": "expense", "date": timezone.localdate().isoformat(), "amount": 10, "concept": "Sillas", "account": pocket.id, "receipt": png()}
    response = api.post(f"{BASE}/movements/", data, format="multipart")
    assert response.status_code == 201, response.json()
    assert response.json()["has_receipt"] and "receipt" not in response.json()
    movement = Movement.objects.get()
    assert movement.receipt.path.startswith(str(movement.receipt.storage.location))
    assert "private" in movement.receipt.path and "factura" not in movement.receipt.name
    url = f"{BASE}/movements/{movement.id}/receipt/"
    download = api.get(url)
    assert download.status_code == 200 and b"".join(download.streaming_content).startswith(b"\x89PNG")
    assert client(make_user("admin@x.com", is_staff=True)).get(url).status_code == 403

    data["receipt"] = SimpleUploadedFile("falso.png", b"<html></html>", content_type="image/png")
    assert api.post(f"{BASE}/movements/", data, format="multipart").status_code == 400


def test_holder_confirms_own_balance():
    holder = member("tiene@x.com")
    mine, other = account(opening=5000, holder=holder), account("Otra", "Banco")
    api = client(holder)
    done = api.post(f"{BASE}/accounts/{mine.id}/confirm/", {"declared_balance": 4500, "note": "Faltan 500"}, format="json")
    assert done.status_code == 201 and done.json()["difference"] == -500
    assert api.post(f"{BASE}/accounts/{other.id}/confirm/", {"declared_balance": 0}, format="json").status_code == 403
    row = next(a for a in api.get(f"{BASE}/accounts/").json() if a["id"] == mine.id)
    assert row["last_confirmation"]["system_balance"] == 5000 and row["can_confirm"]
    assert row["balance"] == 5000  # confirmar no mueve dinero


def make_registration(**kwargs):
    event = Event.objects.create(name="Fest", starts_on=timezone.localdate(), has_fee=True, fee_amount=40_000)
    return EventRegistration.objects.create(
        event=event, name="Marta", whatsapp="+57 3001112233", payment_proof="events/proofs/x.png",
        payment_status=EventRegistration.PaymentStatus.UPLOADED, **kwargs,
    )


def review(api, registration, action, data=None):
    return api.post(f"/api/admin/event-registrations/{registration.id}/{action}/", data or {}, format="json")


def test_verifying_a_payment_creates_the_income():
    api = boss()
    pocket, registration = account(), make_registration()
    assert review(api, registration, "verify-payment", {"treasury": {"account": pocket.id}}).status_code == 200
    movement = Movement.objects.get()
    assert (movement.amount, movement.event, movement.registration) == (40_000, registration.event, registration)
    assert api.get(f"{BASE}/event-payments/").json() == []
    # No se duplica.
    assert review(api, registration, "verify-payment", {"treasury": {"account": pocket.id}}).status_code == 400
    assert Movement.objects.count() == 1
    # Si el comprobante se rechaza, la entrada se anula.
    assert review(api, registration, "reject-payment").status_code == 200
    movement.refresh_from_db()
    assert movement.voided_at and balances(api)[pocket.id] == 0


def test_events_team_without_treasury_leaves_it_pending():
    admin = client(make_user("admin@x.com", is_staff=True))
    pocket, registration = account(), make_registration()
    assert review(admin, registration, "verify-payment", {"treasury": {"account": pocket.id}}).status_code == 403
    registration.refresh_from_db()
    assert registration.payment_status == "uploaded"
    assert review(admin, registration, "verify-payment").status_code == 200

    api = boss()
    pending = api.get(f"{BASE}/event-payments/").json()
    assert [p["registration"] for p in pending] == [registration.id]
    assert api.get(f"{BASE}/events-report/").json()[0]["pending_payments"] == 1
    done = api.post(f"{BASE}/event-payments/", {"registration": registration.id, "account": pocket.id, "amount": 35_000}, format="json")
    assert done.status_code == 201
    move(api, kind="expense", account=pocket.id, amount=10_000, event=registration.event_id)
    report = api.get(f"{BASE}/events-report/").json()[0]
    assert (report["income"], report["expense"], report["balance"], report["pending_payments"]) == (35_000, 10_000, 25_000, 0)
    # La entrada de una inscripción no cambia de evento ni de tipo.
    assert api.patch(f"{BASE}/movements/{done.json()['id']}/", {"kind": "expense"}, format="json").status_code == 400


def test_failed_treasury_record_does_not_verify():
    api = boss()
    closed, registration = account(is_active=False), make_registration()
    assert review(api, registration, "verify-payment", {"treasury": {"account": closed.id}}).status_code == 400
    registration.refresh_from_db()
    assert registration.payment_status == "uploaded"


def test_excel_export():
    api = boss()
    pocket = account(opening=1000)
    move(api, account=pocket.id, amount=500, concept="=1+1")
    response = api.get(f"{BASE}/movements/export/")
    assert response.status_code == 200
    book = load_workbook(io.BytesIO(response.content))
    assert book["Saldos"]["F2"].value == 1500
    cell = book["Movimientos"]["C2"]
    assert cell.value == "=1+1" and cell.data_type == "s"
