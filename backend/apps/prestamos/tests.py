import datetime
import io

import pytest
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile
from django.utils import timezone
from PIL import Image
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import RefreshToken

from apps.core.models import FeatureFlag
from apps.prestamos.models import Loan, Payment, PrestamosAccess
from apps.prestamos.services import add_months, split
from apps.tesoreria.models import TesoreriaAccess

User = get_user_model()
pytestmark = pytest.mark.django_db
ADMIN = "/api/admin/loans"
TODAY = timezone.localdate()


def set_flag(live):
    FeatureFlag.objects.update_or_create(key="prestamos_module", defaults={"label": "Préstamos", "activate_at": None, "is_forced_active": live})


@pytest.fixture(autouse=True)
def launched(settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path / "media"
    settings.PRIVATE_MEDIA_ROOT = tmp_path / "private"
    cache.clear()
    set_flag(True)


def make_user(email, **kwargs):
    return User.objects.create_user(email=email, password="ClaveSegura123", **kwargs)


def client(user):
    api = APIClient()  # JWT real: así también aplican las reglas de cuentas limitadas
    api.credentials(HTTP_AUTHORIZATION=f"Bearer {RefreshToken.for_user(user).access_token}")
    return api


def boss():
    return client(make_user("super@x.com", is_staff=True, is_superuser=True))


def manager(email="gestora@x.com", **perms):
    user = make_user(email)
    PrestamosAccess.objects.create(user=user, **perms)
    return client(user)


def borrower(email="deudora@x.com"):
    return make_user(email, first_name="Marta", last_name="Ruiz")


def create_loan(api, user=None, **data):
    start = TODAY - datetime.timedelta(days=40)
    payload = {
        "borrower": user.id if user else None, "amount": 1_000_000, "total_interest": 100_000, "installments_count": 3,
        "frequency": "monthly", "disbursed_on": start.isoformat(), "first_due_date": (start + datetime.timedelta(days=30)).isoformat(), **data,
    }
    return api.post(f"{ADMIN}/items/", payload, format="json")


def png(name="pago.png"):
    buffer = io.BytesIO()
    Image.new("RGB", (4, 4), "blue").save(buffer, "PNG")
    return SimpleUploadedFile(name, buffer.getvalue(), content_type="image/png")


def report(api, loan_id, amount=1000, **data):
    payload = {"date": TODAY.isoformat(), "amount": amount, "receipt": png(), **data}
    return api.post(f"/api/me/loans/{loan_id}/payments/", payload, format="multipart")


def test_split_and_months():
    assert split(100, 3) == [33, 33, 34]
    assert split(0, 2) == [0, 0]
    assert add_months(datetime.date(2027, 1, 31), 1) == datetime.date(2027, 2, 28)
    assert add_months(datetime.date(2026, 12, 15), 2) == datetime.date(2027, 2, 15)


def test_schedule_divides_amount_and_interest():
    user = borrower()
    data = create_loan(boss(), user).json()
    assert data["borrower_name"] == "Marta Ruiz" and data["total"] == 1_100_000
    rows = data["installments"]
    assert [r["principal"] for r in rows] == [333_333, 333_333, 333_334]
    assert [r["interest"] for r in rows] == [33_333, 33_333, 33_334]
    assert sum(r["amount"] for r in rows) == 1_100_000
    assert rows[0]["status"] == "overdue" and rows[0]["days_late"] == 10 and data["status"] == "overdue"


def test_payments_fill_installments_in_order():
    api = boss()
    loan = create_loan(api, borrower_name="Externa").json()
    url = f"{ADMIN}/items/{loan['id']}/payments/"
    data = api.post(url, {"date": TODAY.isoformat(), "amount": 400_000}, format="json").json()
    first, second = data["installments"][:2]
    assert (first["status"], first["paid_on"], second["paid"]) == ("paid", TODAY.isoformat(), 33_334)
    assert data["balance"] == 700_000 and data["status"] == "active"
    assert api.post(url, {"date": TODAY.isoformat(), "amount": 700_001}, format="json").status_code == 400
    data = api.post(url, {"date": TODAY.isoformat(), "amount": 700_000}, format="json").json()
    assert data["status"] == "paid" and data["next_due_date"] is None

    payment = Payment.objects.order_by("id").last()
    voided = api.post(f"{ADMIN}/payments/{payment.id}/void/", {"reason": "Error"}, format="json").json()
    assert voided["balance"] == 700_000


def test_borrower_sees_only_her_loan_and_uploads_receipt():
    api = boss()
    user, other = borrower(), borrower("otra@x.com")
    loan = create_loan(api, user, notes="secreto").json()
    mine = client(user)
    listed = mine.get("/api/me/loans/").json()
    assert [row["id"] for row in listed] == [loan["id"]]
    assert "notes" not in listed[0] and "borrower_email" not in listed[0]
    assert mine.get("/api/me/").json()["has_loans"] is True
    assert client(other).get("/api/me/loans/").json() == []
    assert report(client(other), loan["id"]).status_code == 404

    assert report(mine, loan["id"], receipt="").status_code == 400  # sin comprobante no
    sent = report(mine, loan["id"], 366_666)
    assert sent.status_code == 201, sent.json()
    assert sent.json()["paid"] == 0 and sent.json()["pending_review"] == 1  # no cuenta hasta aprobar
    payment = Payment.objects.get()
    receipt = f"/api/me/loan-payments/{payment.id}/receipt/"
    assert mine.get(receipt).status_code == 200
    assert client(other).get(receipt).status_code == 404
    assert client(other).get(f"{ADMIN}/payments/{payment.id}/receipt/").status_code == 403

    approved = api.post(f"{ADMIN}/payments/{payment.id}/approve/").json()
    assert approved["paid"] == 366_666 and approved["installments"][0]["status"] == "paid"
    assert api.post(f"{ADMIN}/payments/{payment.id}/approve/").status_code == 400


def test_rejection_needs_reason_and_borrower_sees_it():
    api, user = boss(), borrower()
    loan = create_loan(api, user).json()
    report(client(user), loan["id"])
    payment = Payment.objects.get()
    assert api.post(f"{ADMIN}/payments/{payment.id}/reject/", {}, format="json").status_code == 400
    assert api.post(f"{ADMIN}/payments/{payment.id}/reject/", {"note": "No se ve"}, format="json").status_code == 200
    seen = client(user).get("/api/me/loans/").json()[0]["payments"][0]
    assert (seen["status"], seen["review_note"]) == ("rejected", "No se ve") and "reviewed_by_name" not in seen


def test_pending_uploads_are_limited():
    user = borrower()
    loan = create_loan(boss(), user).json()
    mine = client(user)
    assert [report(mine, loan["id"]).status_code for _ in range(4)] == [201, 201, 201, 400]


def test_access_is_separate_from_admin_and_treasury():
    admin = make_user("admin@x.com", is_staff=True)
    TesoreriaAccess.objects.create(user=admin, can_add=True, can_edit=True, can_void=True)
    api = client(admin)
    for url in ("items/", "summary/", "people/?search=ma", "access/"):
        assert api.get(f"{ADMIN}/{url}").status_code == 403, url
    assert api.get("/api/me/").json()["loans_access"] is None
    assert APIClient().get("/api/me/loans/").status_code == 401


def test_each_permission_is_separate():
    loan = create_loan(boss(), borrower()).json()
    viewer = manager("ver@x.com")
    assert viewer.get(f"{ADMIN}/items/").status_code == 200
    assert create_loan(viewer, borrower_name="X").status_code == 403
    adder = manager("add@x.com", can_add=True)
    url = f"{ADMIN}/items/{loan['id']}/"
    done = adder.post(f"{url}payments/", {"date": TODAY.isoformat(), "amount": 1000}, format="json")
    assert done.status_code == 201 and done.json()["paid"] == 0  # sin «aprobar», queda por revisar
    payment = Payment.objects.get()
    assert adder.post(f"{ADMIN}/payments/{payment.id}/approve/").status_code == 403
    assert adder.patch(url, {"notes": "x"}, format="json").status_code == 403
    assert adder.post(f"{url}void/", {"reason": "x"}, format="json").status_code == 403


def test_plan_locked_once_there_are_payments_but_dates_move():
    api = boss()
    loan = create_loan(api, borrower_name="Externa").json()
    url = f"{ADMIN}/items/{loan['id']}/"
    changed = api.patch(url, {"installments_count": 2}, format="json")
    assert changed.status_code == 200 and len(changed.json()["installments"]) == 2
    api.post(f"{url}payments/", {"date": TODAY.isoformat(), "amount": 1000}, format="json")
    assert api.patch(url, {"amount": 5}, format="json").status_code == 400
    assert api.patch(url, {"notes": "ok", "amount": 1_000_000}, format="json").status_code == 200

    later = (TODAY + datetime.timedelta(days=90)).isoformat()
    moved = api.post(f"{url}due-dates/", {"dates": {"2": later}}, format="json")
    assert moved.status_code == 200 and moved.json()["installments"][1]["due_date"] == later
    assert api.post(f"{url}due-dates/", {"dates": {"1": (TODAY + datetime.timedelta(days=200)).isoformat()}}, format="json").status_code == 400
    assert api.post(f"{url}void/", {"reason": "x"}, format="json").status_code == 400  # tiene pagos aprobados


def test_voided_loan_disappears_for_borrower():
    api, user = boss(), borrower()
    loan = create_loan(api, user).json()
    assert api.post(f"{ADMIN}/items/{loan['id']}/void/", {"reason": "Duplicado"}, format="json").json()["status"] == "voided"
    assert client(user).get("/api/me/loans/").json() == []
    assert api.get(f"{ADMIN}/summary/").json()["lent"] == 0
    assert Loan.objects.count() == 1


def test_before_launch_only_super_admin():
    api, user = boss(), borrower()
    loan = create_loan(api, user).json()
    gestora = manager(can_add=True)
    set_flag(False)
    assert gestora.get(f"{ADMIN}/items/").status_code == 403
    assert client(user).get("/api/me/loans/").json() == []
    assert report(client(user), loan["id"]).status_code == 404
    assert api.get(f"{ADMIN}/items/").status_code == 200


def test_validation():
    api = boss()
    assert create_loan(api).status_code == 400  # sin persona
    assert create_loan(api, borrower_name="X", amount=0).status_code == 400
    assert create_loan(api, borrower_name="X", installments_count=0).status_code == 400
    assert create_loan(api, borrower_name="X", first_due_date="2000-01-01").status_code == 400
    portal = make_user("portal@x.com", account_type="portal")
    assert create_loan(api, portal).status_code == 400
