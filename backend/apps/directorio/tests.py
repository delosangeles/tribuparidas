from django.utils import timezone
from datetime import timedelta
import pytest
from django.contrib.auth import get_user_model
from django.core.cache import cache
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import RefreshToken

from apps.access.models import ModuleAccess
from apps.core.models import FeatureFlag
from apps.directorio.models import Contact, ContactCategory
from apps.directorio.phone import normalize_phone

User = get_user_model()
pytestmark = pytest.mark.django_db
API = "/api/directory"
ADMIN = "/api/admin/directory"


def set_flag(live):
    FeatureFlag.objects.update_or_create(key="directorio_module", defaults={"label": "Directorio", "activate_at": None, "is_forced_active": live})


@pytest.fixture(autouse=True)
def launched(settings):
    cache.clear()
    settings.MODULES_PUBLIC_UNTIL = None
    set_flag(True)


def make_user(email, **kwargs):
    kwargs.setdefault("first_name", "Marta")
    kwargs.setdefault("last_name", "Ruiz")
    return User.objects.create_user(email=email, password="ClaveSegura123", **kwargs)


def client(user):
    api = APIClient()  # JWT real: así también aplican las reglas de cuentas sin aprobar o solo portal
    api.credentials(HTTP_AUTHORIZATION=f"Bearer {RefreshToken.for_user(user).access_token}")
    return api


_team = iter(range(1000))


def team(**perms):
    user = make_user(f"equipo{next(_team)}@x.com")
    ModuleAccess.objects.create(user=user, module="directorio", **perms)
    return client(user)


def cat(slug="domicilios-y-mensajeria"):
    return ContactCategory.objects.get(slug=slug).id


def add(api, **data):
    payload = {"name": "Juan Pérez", "phone": "300 111 2233", "category": cat(), "service": "Domiciliario en moto", **data}
    return api.post(f"{API}/contacts/", payload, format="json")


def listed(api, **params):
    return api.get(f"{API}/contacts/", params).json()


def test_phone_normalization():
    assert normalize_phone("300 111 2233") == ("+57 300 111 2233", "573001112233")
    assert normalize_phone("+57 300-111-2233") == ("+57 300 111 2233", "573001112233")
    assert normalize_phone("573001112233")[1] == "573001112233"
    assert normalize_phone("(300) 111 22 33")[0] == "+57 300 111 2233"
    assert normalize_phone("+1 415 555 0100") == ("+14155550100", "14155550100")
    for bad in ("12345", "abc", "", "300 111"):
        with pytest.raises(Exception):
            normalize_phone(bad)


def test_categories_are_seeded():
    assert set(ContactCategory.objects.values_list("slug", flat=True)) >= {"domicilios-y-mensajeria", "transporte-y-motocarros", "alquiler-de-sillas-y-mesas"}


def test_only_approved_members_can_read():
    assert APIClient().get(f"{API}/contacts/").status_code == 401
    assert client(make_user("sin@x.com", is_approved=False)).get(f"{API}/contacts/").status_code == 403
    assert client(make_user("portal@x.com", account_type="portal")).get(f"{API}/contacts/").status_code == 403
    assert client(make_user("ok@x.com")).get(f"{API}/contacts/").status_code == 200


def test_member_contacts_wait_for_review_and_are_recommended_by_their_author():
    mine = client(make_user("ana@x.com"))
    reader = client(make_user("lee@x.com"))
    made = add(mine)
    assert made.status_code == 201, made.json()
    assert made.json()["status"] == "pending" and made.json()["phone"] == "+57 300 111 2233" and made.json()["added_by_name"] == "Marta R."
    assert listed(reader)["count"] == 0
    assert team(can_approve=True).post(f"{ADMIN}/contacts/{made.json()['id']}/approve/").json()["recommendations_count"] == 1
    assert listed(reader)["count"] == 1
    assert add(team(can_add=True), name="Directo", phone="311 222 3344").json()["status"] == "published"


def test_duplicate_numbers_are_caught_with_a_useful_message():
    mine = client(make_user("ana@x.com"))
    first = add(mine)
    again = add(client(make_user("otra@x.com")), name="Otro nombre", phone="+57 3001112233")
    assert again.status_code == 400 and "por revisar" in again.json()["phone"][0]
    team(can_approve=True).post(f"{ADMIN}/contacts/{first.json()['id']}/approve/")
    published = add(client(make_user("tercera@x.com")), phone="573001112233")
    assert published.status_code == 400 and "Juan Pérez" in published.json()["phone"][0]
    # Un rechazado libera el número.
    other = add(mine, phone="311 000 1111").json()
    team(can_approve=True).post(f"{ADMIN}/contacts/{other['id']}/reject/", {"note": "Faltan datos"}, format="json")
    assert add(mine, phone="311 000 1111").status_code == 201


def test_search_ignores_accents_matches_parts_and_phone_digits():
    admin = team(can_add=True)
    add(admin, name="Juan Pérez", phone="300 111 2233", service="Domiciliario en moto", city="Cali")
    add(admin, name="Sillas Doña Rosa", phone="311 222 3344", service="Alquiler de sillas y mesas", category=cat("alquiler-de-sillas-y-mesas"), city="Cali")
    add(admin, name="Carlos", phone="312 333 4455", service="Motocarro para trasteos", category=cat("transporte-y-motocarros"), city="Palmira")
    reader = client(make_user("lee@x.com"))
    names = lambda **p: sorted(c["name"] for c in listed(reader, **p)["results"])  # noqa: E731
    assert names(q="perez") == ["Juan Pérez"]
    assert names(q="DOMICIL") == ["Juan Pérez"]
    assert names(q="sillas mesas") == ["Sillas Doña Rosa"]
    assert names(q="moto") == ["Carlos", "Juan Pérez"]
    assert names(q="moto cali") == ["Juan Pérez"]
    assert names(q="222 3344") == ["Sillas Doña Rosa"]  # el número escrito con espacios también se encuentra
    assert names(q="999") == []
    assert names(q="3112223344") == ["Sillas Doña Rosa"]
    assert names(q="222") == ["Sillas Doña Rosa"]
    assert names(category="transporte-y-motocarros") == ["Carlos"]
    assert names(city="cali") == ["Juan Pérez", "Sillas Doña Rosa"]
    assert names(q="fotografo") == []


def test_facets_count_for_the_current_search():
    admin = team(can_add=True)
    add(admin, name="Ana Uno", phone="300 000 0001", service="moto")
    add(admin, name="Beto Dos", phone="300 000 0002", service="moto", category=cat("transporte-y-motocarros"), city="Palmira")
    add(admin, name="Cata Tres", phone="300 000 0003", service="mesas", category=cat("alquiler-de-sillas-y-mesas"))
    reader = client(make_user("lee@x.com"))
    data = reader.get(f"{API}/facets/").json()
    counts = {c["slug"]: c["contacts_count"] for c in data["categories"]}
    assert counts["domicilios-y-mensajeria"] == 1 and counts["transporte-y-motocarros"] == 1 and data["total"] == 3 and data["cities"] == ["Palmira"]
    assert reader.get(f"{API}/facets/", {"q": "moto"}).json()["total"] == 2


def test_recommendations_toggle_and_order():
    admin = team(can_add=True)
    first = add(admin, name="Zeta", phone="300 000 0001").json()
    second = add(admin, name="Alfa", phone="300 000 0002").json()
    ana, lee = client(make_user("ana@x.com")), client(make_user("lee@x.com"))
    assert [c["name"] for c in listed(ana)["results"]] == ["Alfa", "Zeta"]  # empatan: por nombre
    assert ana.post(f"{API}/contacts/{first['id']}/recommend/").json()["recommendations_count"] == 1
    assert lee.post(f"{API}/contacts/{first['id']}/recommend/").json()["recommendations_count"] == 2
    assert ana.post(f"{API}/contacts/{first['id']}/recommend/").json()["recommendations_count"] == 2  # no se cuenta dos veces
    top = listed(ana)["results"]
    assert [c["name"] for c in top] == ["Zeta", "Alfa"] and top[0]["recommended_by_me"] is True
    assert [c["name"] for c in listed(ana, orden="nombre")["results"]] == ["Alfa", "Zeta"]
    assert lee.delete(f"{API}/contacts/{first['id']}/recommend/").json()["recommendations_count"] == 1
    assert ana.post(f"{API}/contacts/{second['id']}/recommend/").status_code == 200


def test_cannot_recommend_what_is_not_published():
    pending = add(client(make_user("ana@x.com"))).json()
    assert client(make_user("lee@x.com")).post(f"{API}/contacts/{pending['id']}/recommend/").status_code == 404


def test_pagination_and_page_size():
    admin = team(can_add=True)
    for i in range(30):
        add(admin, name=f"Contacto {i:02d}", phone=f"300 100 {i:04d}")
    reader = client(make_user("lee@x.com"))
    first = listed(reader, orden="nombre")
    assert first["count"] == 30 and len(first["results"]) == 12 and first["next"]
    assert len(listed(reader, page_size=24)["results"]) == 24
    assert len(listed(reader, page_size=100)["results"]) == 30


def test_editing_and_deleting_only_your_own_and_edits_go_back_to_review():
    mine, other = client(make_user("ana@x.com")), client(make_user("otra@x.com"))
    made = add(mine).json()
    team(can_approve=True).post(f"{ADMIN}/contacts/{made['id']}/approve/")
    url = f"{API}/contacts/{made['id']}/"
    assert other.patch(url, {"city": "Cali"}, format="json").status_code == 404
    assert other.delete(url).status_code == 404
    edited = mine.patch(url, {"city": "Cali", "notes": "Responde rápido"}, format="json")
    assert edited.status_code == 200 and edited.json()["status"] == "pending" and edited.json()["city"] == "Cali"
    assert listed(client(make_user("lee@x.com")))["count"] == 0
    assert mine.get(f"{API}/contacts/mine/").json()["count"] == 1
    assert mine.delete(url).status_code == 204


def test_pending_limit_per_member():
    mine = client(make_user("ana@x.com"))
    codes = [add(mine, phone=f"300 200 {i:04d}").status_code for i in range(11)]
    assert codes == [201] * 10 + [400]


def test_before_launch_only_the_team_sees_it():
    admin = team(can_add=True)
    add(admin)
    set_flag(False)
    member = client(make_user("lee@x.com"))
    assert member.get(f"{API}/contacts/").status_code == 404
    assert member.get(f"{API}/facets/").status_code == 404
    assert add(member, phone="311 999 8888").status_code == 404
    assert admin.get(f"{API}/contacts/").status_code == 200


def test_admin_permissions_and_review():
    nobody = client(make_user("nadie@x.com"))
    viewer = team()
    assert nobody.get(f"{ADMIN}/contacts/").status_code == 403
    pending = add(client(make_user("ana@x.com"))).json()
    assert viewer.post(f"{ADMIN}/contacts/{pending['id']}/approve/").status_code == 403
    assert viewer.delete(f"{ADMIN}/contacts/{pending['id']}/").status_code == 403
    staff = client(make_user("admin@x.com", is_staff=True))
    assert staff.post(f"{ADMIN}/contacts/{pending['id']}/reject/", {}, format="json").status_code == 400
    assert staff.post(f"{ADMIN}/contacts/{pending['id']}/reject/", {"note": "Número equivocado"}, format="json").status_code == 200
    assert staff.get(f"{ADMIN}/contacts/summary/").json() == {"pending": 0, "published": 0, "rejected": 1}
    assert staff.delete(f"{ADMIN}/contacts/{pending['id']}/").status_code == 204


def test_bulk_import_skips_repeats_and_bad_numbers():
    staff = client(make_user("admin@x.com", is_staff=True))
    add(staff, name="Ya estaba", phone="300 111 2233")
    body = {
        "category": cat("transporte-y-motocarros"),
        "city": "Cali",
        "contacts": [
            {"name": "Nuevo Uno", "phone": "311 222 3344"},
            {"name": "Repetido", "phone": "+573001112233"},
            {"name": "Sin número bueno", "phone": "12345"},
            {"name": "Nuevo Dos", "phone": "3123334455", "service": "Motocarro"},
            {"name": "Mismo lote", "phone": "311 222 3344"},
        ],
    }
    done = staff.post(f"{ADMIN}/contacts/bulk/", body, format="json")
    assert done.status_code == 201, done.json()
    assert done.json()["created"] == 2 and [s["name"] for s in done.json()["skipped"]] == ["Repetido", "Sin número bueno", "Mismo lote"]
    assert Contact.objects.get(name="Nuevo Dos").city == "Cali"
    assert staff.post(f"{ADMIN}/contacts/bulk/", {**body, "category": 9999}, format="json").status_code == 400
    assert client(make_user("lee@x.com")).post(f"{ADMIN}/contacts/bulk/", body, format="json").status_code == 403


def test_categories_are_managed_and_renaming_keeps_search_working():
    staff = client(make_user("admin@x.com", is_staff=True))
    made = staff.post(f"{ADMIN}/categories/", {"name": "Plomeros", "order": 5}, format="json")
    assert made.status_code == 201 and made.json()["slug"] == "plomeros"
    add(staff, category=made.json()["id"], name="Don Pedro", phone="300 555 6666", service="")
    reader = client(make_user("lee@x.com"))
    assert listed(reader, q="plomeros")["count"] == 1
    staff.patch(f"{ADMIN}/categories/{made.json()['id']}/", {"name": "Fontaneros"}, format="json")
    assert listed(reader, q="plomeros")["count"] == 0 and listed(reader, q="fontaneros")["count"] == 1
    assert staff.delete(f"{ADMIN}/categories/{made.json()['id']}/").status_code == 400
    staff.patch(f"{ADMIN}/categories/{made.json()['id']}/", {"is_active": False}, format="json")
    assert add(client(make_user("ana@x.com")), category=made.json()["id"], phone="300 777 8888").status_code == 400


# ---------------------------------------------------------------- Apertura temporal sin sesión


def test_public_window_allows_reading_only(settings):
    settings.MODULES_PUBLIC_UNTIL = (timezone.now() + timedelta(days=1)).isoformat()
    guest = APIClient()
    assert guest.get(f"{API}/contacts/").status_code == 200
    assert client(make_user("pendiente@x.com", is_approved=False)).get(f"{API}/contacts/").status_code == 200
    assert client(make_user("tienda@x.com", account_type="portal")).get(f"{API}/contacts/").status_code == 200
    assert guest.get(f"{API}/contacts/mine/").status_code == 401
    assert guest.post(f"{API}/contacts/", {}, format="json").status_code == 401
    flag = [f for f in guest.get("/api/feature-flags/").data["results"] if f["key"] == "directorio_module"][0]
    assert flag["is_public"] is True


def test_public_window_closes_by_itself(settings):
    settings.MODULES_PUBLIC_UNTIL = (timezone.now() - timedelta(minutes=1)).isoformat()
    assert APIClient().get(f"{API}/contacts/").status_code == 401
    assert client(make_user("pendiente@x.com", is_approved=False)).get(f"{API}/contacts/").status_code == 403
