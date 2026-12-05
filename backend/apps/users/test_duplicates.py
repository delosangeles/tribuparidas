import datetime

import pytest
from django.contrib.auth import get_user_model
from django.utils import timezone
from rest_framework.test import APIClient

from apps.businesses.models import Business
from apps.categories.models import Category
from apps.festejos.models import Festejo
from apps.reviews.models import Favorite, Review
from apps.users.duplicates import HISTORY, MOVES, SPECIAL, find_pairs
from apps.users.models import Child, MemberProfile, UserMerge

User = get_user_model()
pytestmark = pytest.mark.django_db
BASE = "/api/admin/duplicates"
BIRTH = datetime.date(2025, 3, 10)


def make_user(email, first="Marta", last="Ruiz", **kwargs):
    return User.objects.create_user(email=email, password="ClaveSegura123", first_name=first, last_name=last, **kwargs)


def client(user):
    api = APIClient()
    api.force_authenticate(user)
    return api


@pytest.fixture
def boss():
    return make_user("super@x.com", "Super", "Admin", is_staff=True, is_superuser=True)


def pair():
    """La que entra (se registró sola) y la precargada desde el Excel."""
    real = make_user("marta@x.com", whatsapp="+57 300 111 2233", last_login=timezone.now())
    old = make_user("marta.excel@x.com", whatsapp="+573001112233", city="Cali", document_id="123", birth_date=datetime.date(1990, 5, 1), is_active=False, registration_status="pending_registration")
    return real, old


def merge(api, keep, remove, **choices):
    return api.post(f"{BASE}/merge/", {"keep": keep.id, "remove": remove.id, "choices": choices}, format="json")


def test_every_relation_to_users_is_classified():
    """Si un módulo nuevo apunta a las usuarias, hay que decidir qué hace la fusión con él."""
    known = {(label, field) for label, field, _ in MOVES} | SPECIAL | HISTORY
    found = {
        (f.related_model._meta.label, f.field.name)
        for f in User._meta.get_fields(include_hidden=True)
        if f.auto_created and f.is_relation and not f.concrete and not f.related_model._meta.auto_created
    }
    assert found - known == set()


def test_only_super_admin(boss):
    real, old = pair()
    admin = client(make_user("admin@x.com", "Ana", "Gil", is_staff=True))
    assert admin.get(f"{BASE}/").status_code == 403
    assert merge(admin, real, old).status_code == 403
    assert admin.post(f"{BASE}/dismiss/", {"a": real.id, "b": old.id}).status_code == 403
    assert admin.get(f"{BASE}/history/").status_code == 403


def test_suggests_pairs_and_remembers_dismissals(boss):
    real, old = pair()
    make_user("otra@x.com", "Luz", "Paz")
    api = client(boss)
    listed = api.get(f"{BASE}/").json()
    assert len(listed) == 1
    assert listed[0]["reasons"] == ["name", "whatsapp"] and listed[0]["keep"] == real.id
    assert api.post(f"{BASE}/dismiss/", {"a": old.id, "b": real.id}).status_code == 204
    assert api.get(f"{BASE}/").json() == [] and find_pairs() == []


def test_merge_combines_everything_without_deleting(boss):
    real, old = pair()
    mine = Child.objects.create(user=real, name="Tomás")
    twin = Child.objects.create(user=old, name="Tomas Ruiz", birth_date=BIRTH)
    sister = Child.objects.create(user=old, name="Sara", birth_date=BIRTH)
    MemberProfile.objects.create(user=real, occupation="Diseñadora")
    MemberProfile.objects.create(user=old, occupation="Otra", location="Sur")
    day = datetime.date(2026, 3, 10)
    pending = Festejo.objects.create(kind="child_birthday", user=real, child=mine, event_date=day)
    Festejo.objects.create(kind="child_birthday", user=old, child=twin, event_date=day, status="approved", note="Nota")
    Festejo.objects.create(kind="child_birthday", user=old, child=sister, event_date=day)
    category = Category.objects.create(name="Varios")
    owner = make_user("dueno@x.com", "Pia", "Sol")
    shop = Business.objects.create(owner=old, name="Tienda", category=category, city="Cali", department="Valle")
    other_shop = Business.objects.create(owner=owner, name="Otra", category=category, city="Cali", department="Valle")
    Favorite.objects.create(business=other_shop, user=real)
    clash = Favorite.objects.create(business=other_shop, user=old)
    review = Review.objects.create(business=other_shop, user=old, rating=4)

    response = merge(client(boss), real, old)
    assert response.status_code == 201, response.json()
    assert response.json()["left"] == {"emprendimientos favoritos": 1}
    real.refresh_from_db()
    old.refresh_from_db()
    assert (real.city, real.document_id, real.email, real.birth_date.year) == ("Cali", "123", "marta@x.com", 1990)
    assert old.merged_into == real and not old.is_active and old.document_id is None
    assert real.registration_status == "registered" and real.is_active

    assert sorted(c.name for c in real.children.all()) == ["Sara", "Tomás"]
    assert real.children.get(name="Tomás").birth_date == BIRTH
    pending.refresh_from_db()
    assert pending.status == "approved" and pending.note == "Nota"
    assert Festejo.objects.filter(user=real).count() == 2  # sin repetir el mismo cumpleaños
    assert real.member_profile.occupation == "Diseñadora" and real.member_profile.location == "Sur"
    shop.refresh_from_db()
    clash.refresh_from_db()
    review.refresh_from_db()
    assert shop.owner == real and review.user == real
    assert clash.user == old  # lo que choca se conserva donde estaba
    assert User.objects.count() == 4 and UserMerge.objects.get().details["removed_before"]["city"] == "Cali"


def test_choices_and_email_swap(boss):
    real, old = pair()
    old.first_name = "Martha"
    old.save()
    assert merge(client(boss), real, old, first_name="remove", email="remove").status_code == 201
    real.refresh_from_db()
    old.refresh_from_db()
    assert (real.first_name, real.email, old.email) == ("Martha", "marta.excel@x.com", "marta@x.com")
    assert real.check_password("ClaveSegura123")


def test_merged_account_disappears_and_cannot_be_reused(boss):
    real, old = pair()
    api = client(boss)
    merge(api, real, old)
    ids = [u["id"] for u in api.get("/api/admin/users/").json()["results"]]
    assert real.id in ids and old.id not in ids
    assert api.get("/api/admin/users/summary/").json()["all"] == 2
    assert api.get(f"{BASE}/").json() == []
    assert merge(api, real, old).status_code == 400
    assert api.patch(f"/api/admin/users/{old.id}/", {"is_active": True}, format="json").status_code == 404
    # Tampoco se puede «reclamar» registrándose con su correo.
    again = APIClient().post("/api/auth/register/", {"email": old.email, "password": "ClaveSegura123"}, format="json")
    assert again.status_code == 400 and "email" in again.json()
    history = api.get(f"{BASE}/history/").json()
    assert history[0]["removed"]["id"] == old.id


def test_admin_accounts_are_protected(boss):
    real, _ = pair()
    api = client(boss)
    admin = make_user("admin@x.com", "Ana", "Gil", is_staff=True)
    assert merge(api, real, admin).status_code == 400
    assert merge(api, real, boss).status_code == 400
    assert merge(api, real, real).status_code == 400
    assert merge(api, real, make_user("z@x.com"), is_staff="remove").status_code == 400
    assert merge(api, admin, real).status_code == 201
