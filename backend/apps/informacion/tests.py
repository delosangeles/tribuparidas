from datetime import timedelta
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

from apps.access.models import ModuleAccess
from apps.core.models import FeatureFlag
from apps.informacion.models import InfoCategory, InfoPost

User = get_user_model()
pytestmark = pytest.mark.django_db
API = "/api/info"
ADMIN = "/api/admin/info"
TODAY = timezone.localdate()


def set_flag(live):
    FeatureFlag.objects.update_or_create(key="informacion_module", defaults={"label": "Info", "activate_at": None, "is_forced_active": live})


@pytest.fixture(autouse=True)
def launched(settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path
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


def madrina(**perms):
    user = make_user("madrina@x.com")
    ModuleAccess.objects.create(user=user, module="informacion", **perms)
    return client(user)


def png(name="foto.png"):
    buffer = io.BytesIO()
    Image.new("RGB", (4, 4), "green").save(buffer, "PNG")
    return SimpleUploadedFile(name, buffer.getvalue(), content_type="image/png")


def category(slug="ofertas-de-trabajo"):
    return InfoCategory.objects.get(slug=slug)


def submit(api, **data):
    payload = {"category": category().id, "title": "Auxiliar administrativa", "description": "Medio tiempo en Cali.", **data}
    return api.post(f"{API}/posts/", payload, format="multipart")


def test_categories_are_seeded():
    assert set(InfoCategory.objects.values_list("slug", flat=True)) >= {"ofertas-de-trabajo", "inmuebles-en-alquiler", "colegios-y-jardines", "tv-y-contenido-para-ninos"}


def test_only_approved_members_can_read():
    assert APIClient().get(f"{API}/posts/").status_code == 401
    assert client(make_user("sin@x.com", is_approved=False)).get(f"{API}/posts/").status_code == 403
    assert client(make_user("portal@x.com", account_type="portal")).get(f"{API}/posts/").status_code == 403
    assert client(make_user("ok@x.com")).get(f"{API}/posts/").status_code == 200


def test_member_posts_wait_for_review_and_team_posts_go_live():
    mine = client(make_user("ana@x.com"))
    reader = client(make_user("lee@x.com"))
    made = submit(mine, contact_whatsapp="300 111 2233", link="https://ejemplo.com/vacante")
    assert made.status_code == 201, made.json()
    assert made.json()["status"] == "pending" and made.json()["contact_whatsapp"] == "+57 300 111 2233"
    assert made.json()["author_name"] == "Marta R." and made.json()["is_mine"] is True
    assert reader.get(f"{API}/posts/").json()["count"] == 0
    assert reader.get(f"{API}/posts/{made.json()['id']}/").status_code == 404
    assert mine.get(f"{API}/posts/mine/").json()["count"] == 1

    direct = submit(madrina(can_add=True))
    assert direct.json()["status"] == "published"
    assert reader.get(f"{API}/posts/").json()["count"] == 1


def test_team_approves_and_rejects_with_a_reason():
    mine = client(make_user("ana@x.com"))
    post = submit(mine).json()
    team = madrina(can_approve=True)
    assert team.post(f"{ADMIN}/posts/{post['id']}/reject/", {}, format="json").status_code == 400
    assert team.post(f"{ADMIN}/posts/{post['id']}/reject/", {"note": "Falta el contacto"}, format="json").status_code == 200
    seen = mine.get(f"{API}/posts/mine/").json()["results"][0]
    assert (seen["status"], seen["review_note"]) == ("rejected", "Falta el contacto")
    assert team.post(f"{ADMIN}/posts/{post['id']}/approve/").json()["status"] == "published"
    assert client(make_user("lee@x.com")).get(f"{API}/posts/").json()["count"] == 1


def test_editing_a_published_post_sends_it_back_to_review_and_only_by_its_author():
    mine = client(make_user("ana@x.com"))
    other = client(make_user("otra@x.com"))
    post = submit(mine).json()
    madrina(can_approve=True).post(f"{ADMIN}/posts/{post['id']}/approve/")
    assert other.patch(f"{API}/posts/{post['id']}/", {"title": "Cambiada"}, format="json").status_code == 400
    assert other.delete(f"{API}/posts/{post['id']}/").status_code == 400
    edited = mine.patch(f"{API}/posts/{post['id']}/", {"title": "Auxiliar contable"}, format="json")
    assert edited.status_code == 200 and edited.json()["status"] == "pending" and edited.json()["title"] == "Auxiliar contable"
    assert client(make_user("lee@x.com")).get(f"{API}/posts/").json()["count"] == 0
    assert mine.delete(f"{API}/posts/{post['id']}/").status_code == 204


def test_expired_posts_disappear_but_stay_for_the_team():
    team = madrina(can_add=True)
    made = submit(team, expires_on=(TODAY + datetime.timedelta(days=5)).isoformat()).json()
    reader = client(make_user("lee@x.com"))
    assert reader.get(f"{API}/posts/").json()["count"] == 1
    InfoPost.objects.filter(pk=made["id"]).update(expires_on=TODAY - datetime.timedelta(days=1))
    assert reader.get(f"{API}/posts/").json()["count"] == 0
    assert reader.get(f"{API}/posts/{made['id']}/").status_code == 404
    assert team.get(f"{ADMIN}/posts/").json()["results"][0]["is_expired"] is True
    assert submit(team, expires_on=(TODAY - datetime.timedelta(days=1)).isoformat()).status_code == 400


def test_images_are_limited_and_validated():
    mine = client(make_user("ana@x.com"))
    assert submit(mine, new_images=[png() for _ in range(6)]).status_code == 400
    bad = SimpleUploadedFile("falsa.png", b"<html></html>", content_type="image/png")
    assert submit(mine, new_images=[bad]).status_code == 400
    made = submit(mine, new_images=[png("a.png"), png("b.png")])
    assert made.status_code == 201, made.json()
    images = made.json()["images"]
    assert len(images) == 2 and "a.png" not in images[0]["image"]
    changed = mine.patch(f"{API}/posts/{made.json()['id']}/", {"remove_images": [images[0]["id"]], "new_images": [png("c.png")]}, format="multipart")
    assert changed.status_code == 200 and len(changed.json()["images"]) == 2
    assert mine.patch(f"{API}/posts/{made.json()['id']}/", {"new_images": [png() for _ in range(4)]}, format="multipart").status_code == 400


def test_pending_limit_per_member():
    mine = client(make_user("ana@x.com"))
    assert [submit(mine).status_code for _ in range(6)] == [201] * 5 + [400]


def test_search_and_category_filters():
    team = madrina(can_add=True)
    submit(team, title="Apartamento en Chipichape", description="Dos alcobas", category=InfoCategory.objects.get(slug="inmuebles-en-alquiler").id)
    submit(team, title="Cajera", description="Turno de tarde")
    reader = client(make_user("lee@x.com"))
    assert reader.get(f"{API}/posts/", {"category": "inmuebles-en-alquiler"}).json()["count"] == 1
    assert reader.get(f"{API}/posts/", {"q": "chipichape"}).json()["count"] == 1
    assert reader.get(f"{API}/posts/", {"q": "alcobas turno"}).json()["count"] == 0
    cats = {c["slug"]: c["posts_count"] for c in reader.get(f"{API}/categories/").json()}
    assert cats["inmuebles-en-alquiler"] == 1 and cats["ofertas-de-trabajo"] == 1 and cats["otros"] == 0


def test_before_launch_only_the_team_sees_it():
    team = madrina(can_add=True, can_approve=True)
    submit(team)
    set_flag(False)
    member = client(make_user("lee@x.com"))
    assert member.get(f"{API}/posts/").status_code == 404
    assert member.get(f"{API}/categories/").status_code == 404
    assert submit(member).status_code == 404
    assert team.get(f"{API}/posts/").status_code == 200


def test_admin_permissions_are_per_action():
    staff = client(make_user("admin@x.com", is_staff=True))
    viewer = madrina()  # sin ninguna acción marcada: no hay fila válida en la práctica, pero no puede nada
    nobody = client(make_user("nadie@x.com"))
    assert nobody.get(f"{ADMIN}/posts/").status_code == 403
    assert viewer.post(f"{ADMIN}/posts/", {"category": category().id, "title": "Algo", "description": "x"}, format="multipart").status_code == 403
    post = submit(client(make_user("ana@x.com"))).json()
    assert viewer.post(f"{ADMIN}/posts/{post['id']}/approve/").status_code == 403
    assert viewer.delete(f"{ADMIN}/posts/{post['id']}/").status_code == 403
    assert staff.get(f"{ADMIN}/posts/summary/").json() == {"pending": 1, "published": 0, "rejected": 0}
    assert staff.delete(f"{ADMIN}/posts/{post['id']}/").status_code == 204


def test_categories_are_managed_by_the_team():
    staff = client(make_user("admin@x.com", is_staff=True))
    created = staff.post(f"{ADMIN}/categories/", {"name": "Salud y bienestar", "order": 9}, format="json")
    assert created.status_code == 201 and created.json()["slug"] == "salud-y-bienestar"
    submit(staff, category=created.json()["id"])
    assert staff.delete(f"{ADMIN}/categories/{created.json()['id']}/").status_code == 400  # tiene publicaciones
    assert staff.patch(f"{ADMIN}/categories/{created.json()['id']}/", {"is_active": False}, format="json").status_code == 200
    assert client(make_user("lee@x.com")).get(f"{API}/categories/").json()[-1]["slug"] != "salud-y-bienestar"
    assert submit(client(make_user("ana@x.com")), category=created.json()["id"]).status_code == 400


# ---------------------------------------------------------------- Apertura temporal sin sesión


def test_public_window_allows_reading_only(settings):
    settings.MODULES_PUBLIC_UNTIL = (timezone.now() + timedelta(days=1)).isoformat()
    guest = APIClient()
    assert guest.get(f"{API}/posts/").status_code == 200
    assert client(make_user("pendiente@x.com", is_approved=False)).get(f"{API}/posts/").status_code == 200
    assert client(make_user("tienda@x.com", account_type="portal")).get(f"{API}/posts/").status_code == 200
    assert guest.get(f"{API}/posts/mine/").status_code == 401
    assert guest.post(f"{API}/posts/", {}, format="json").status_code == 401
    flag = [f for f in guest.get("/api/feature-flags/").data["results"] if f["key"] == "informacion_module"][0]
    assert flag["is_public"] is True


def test_public_window_closes_by_itself(settings):
    settings.MODULES_PUBLIC_UNTIL = (timezone.now() - timedelta(minutes=1)).isoformat()
    assert APIClient().get(f"{API}/posts/").status_code == 401
    assert client(make_user("pendiente@x.com", is_approved=False)).get(f"{API}/posts/").status_code == 403
