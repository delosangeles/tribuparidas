"""«Recuerdos»: reseñas y galería de los eventos realizados."""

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
from apps.events.models import Event, EventMemory, EventPhoto

User = get_user_model()
pytestmark = pytest.mark.django_db


def set_flag(live):
    FeatureFlag.objects.update_or_create(key="events_module", defaults={"label": "Eventos", "activate_at": None, "is_forced_active": live})


@pytest.fixture(autouse=True)
def launched(settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path
    cache.clear()
    set_flag(True)


def past_event(**kwargs):
    defaults = {
        "name": "Festival", "starts_on": timezone.localdate() - datetime.timedelta(days=5), "show_memories": True,
        "recap": "Fue hermoso", "memories_visibility": "public",
    }
    return Event.objects.create(**{**defaults, **kwargs})


def jpeg(with_gps=True, name="foto.jpg"):
    buffer = io.BytesIO()
    image = Image.new("RGB", (8, 6), "blue")
    exif = Image.Exif()
    if with_gps:
        exif[0x010F] = "CelularPrueba"
    image.save(buffer, "JPEG", exif=exif)
    return SimpleUploadedFile(name, buffer.getvalue(), content_type="image/jpeg")


def client(email="u@x.com", **extra):
    extra.setdefault("is_approved", True)
    user = User.objects.create_user(email=email, password="ClaveSegura123", **extra)
    api = APIClient()
    api.credentials(HTTP_AUTHORIZATION=f"Bearer {RefreshToken.for_user(user).access_token}")
    return api, user


def url(event):
    return f"/api/events/{event.slug}/memories/"


def test_only_past_published_events_are_listed_and_flag_hides_everything():
    shown = past_event()
    hidden = past_event(name="Oculto", show_memories=False)
    future = past_event(name="Futuro", starts_on=timezone.localdate() + datetime.timedelta(days=5))
    assert [e["slug"] for e in APIClient().get("/api/events/memories/").json()["events"]] == [shown.slug]
    assert APIClient().get(url(hidden)).status_code == 404
    assert APIClient().get(url(future)).status_code == 404
    set_flag(False)
    assert APIClient().get("/api/events/memories/").status_code == 404
    assert APIClient().get(url(shown)).status_code == 404
    admin, _ = client("a@x.com", is_staff=True)
    assert admin.get(url(shown)).json()["preview"] is True


def test_user_memory_is_published_only_after_approval_and_photo_loses_exif():
    event = past_event()
    api, user = client(first_name="Laura", last_name="Gómez")
    assert APIClient().post(url(event), {"text": "Hola"}, format="multipart").status_code == 401
    assert api.post(url(event), {"text": ""}, format="multipart").status_code == 400
    fake = SimpleUploadedFile("x.jpg", b"<script>", content_type="image/jpeg")
    assert api.post(url(event), {"photos": [fake]}, format="multipart").status_code == 400
    assert not EventMemory.objects.exists()

    sent = api.post(url(event), {"text": "Me encantó", "photos": [jpeg(), jpeg(name="mi casa.jpg")]}, format="multipart")
    assert sent.status_code == 201, sent.content
    memory = EventMemory.objects.get()
    assert memory.status == "pending" and memory.photos.count() == 2
    photo = memory.photos.first()
    assert "casa" not in photo.image.name
    with Image.open(photo.image) as saved:
        assert not dict(saved.getexif())

    public = APIClient().get(url(event)).json()
    assert public["memories"] == [] and public["photos"] == [] and public["event"]["recap"] == "Fue hermoso"
    assert APIClient().get("/api/events/memories/").json()["events"][0]["photos_count"] == 0

    admin, _ = client("a@x.com", is_staff=True)
    assert admin.get(f"/api/admin/events/{event.id}/").json()["memories_pending"] == 1
    assert admin.post(f"/api/admin/event-memories/{memory.id}/approve/").status_code == 200
    public = APIClient().get(url(event)).json()
    assert public["memories"][0]["author"] == "Laura G." and len(public["memories"][0]["photos"]) == 2
    admin.post(f"/api/admin/event-memories/{memory.id}/reject/")
    assert APIClient().get(url(event)).json()["memories"] == []


def test_pending_and_photo_limits():
    event = past_event()
    api, _ = client()
    assert api.post(url(event), {"photos": [jpeg() for _ in range(7)]}, format="multipart").status_code == 400
    for _ in range(3):
        assert api.post(url(event), {"text": "Uno"}, format="multipart").status_code == 201
    assert api.post(url(event), {"text": "Otro"}, format="multipart").status_code == 400


def test_team_gallery_and_madrina_scope():
    mine, other = past_event(), past_event(name="Ajeno")
    madrina, user = client("m@x.com")
    ModuleAccess.objects.create(user=user, module="eventos", can_edit=True).events.set([mine])
    ok = madrina.post("/api/admin/event-photos/", {"event": mine.id, "image": jpeg(), "caption": "Stands"}, format="multipart")
    assert ok.status_code == 201, ok.content
    assert madrina.post("/api/admin/event-photos/", {"event": other.id, "image": jpeg()}, format="multipart").status_code == 400
    assert APIClient().get(url(mine)).json()["photos"][0]["caption"] == "Stands"

    author, author_user = client("w@x.com")
    memory = EventMemory.objects.create(event=mine, user=author_user, text="x")
    assert madrina.post(f"/api/admin/event-memories/{memory.id}/approve/").status_code == 403  # sin permiso de aprobar
    assert author.get("/api/admin/event-memories/").status_code == 403
    assert author.post("/api/admin/event-photos/", {"event": mine.id, "image": jpeg()}, format="multipart").status_code == 403
    assert madrina.delete(f"/api/admin/event-photos/{EventPhoto.objects.get().id}/").status_code == 204


def test_private_memory_is_only_for_the_tribe():
    event = past_event(memories_visibility="private")
    assert Event.objects.create(name="Nuevo", starts_on=timezone.localdate()).memories_visibility == "private"
    outsiders = [APIClient(), client("sin@x.com", is_approved=False)[0], client("portal@x.com", account_type="portal")[0]]
    for api in outsiders:
        assert api.get(url(event)).status_code == 403
        assert api.get("/api/events/memories/").json()["events"] == []
    assert outsiders[1].post(url(event), {"text": "x"}, format="multipart").status_code == 403
    member, _ = client("ok@x.com")
    assert member.get(url(event)).status_code == 200
    assert [e["slug"] for e in member.get("/api/events/memories/").json()["events"]] == [event.slug]
    event.memories_visibility = "public"
    event.save()
    assert APIClient().get(url(event)).status_code == 200


def test_like_once_per_person_and_respects_visibility():
    event = past_event(memories_visibility="public")
    like = f"/api/events/{event.slug}/like/"
    assert APIClient().post(like).status_code == 401
    api, _ = client()
    api.post(like)
    assert api.post(like).json() == {"likes_count": 1, "liked": True}
    assert api.get(url(event)).json()["liked"] is True
    assert APIClient().get("/api/events/memories/").json()["events"][0]["likes_count"] == 1
    assert api.delete(like).json() == {"likes_count": 0, "liked": False}
    event.memories_visibility = "private"
    event.save()
    portal, _ = client("p@x.com", account_type="portal")
    assert portal.post(like).status_code == 403
    set_flag(False)
    assert api.post(like).status_code == 404


def test_stats_gather_form_registrations_memory_and_exhibitors():
    from apps.businesses.models import Business
    from apps.categories.models import Category
    from apps.core.models import PageView
    from apps.events.models import EventField, EventLike, EventParticipant, EventRegistration
    from apps.portal.models import CardVisit

    event = past_event(starts_on=timezone.localdate(), has_fee=True)
    sede = EventField.objects.create(event=event, label="Sede", kind="choice", options=["Cali", "Palmira"])
    people = EventField.objects.create(event=event, label="Personas", kind="number")
    for name, site, count, state in (("A", "Cali", 2, "approved"), ("B", "Cali", 3, "pending"), ("C", "Palmira", 9, "rejected")):
        EventRegistration.objects.create(event=event, name=name, whatsapp="+57 3000000000", status=state, answers={str(sede.id): site, str(people.id): count})
    for session, path in (("1", ""), ("1", "/"), ("2", "?x=1")):
        PageView.objects.create(session_id=session, path=f"/eventos/{event.slug}/recuerdos{path}")
    PageView.objects.create(session_id="3", path=f"/eventos/{event.slug}-2/recuerdos")  # otro evento
    api, user = client()
    EventLike.objects.create(event=event, user=user)
    business = Business.objects.create(owner=user, name="Expo", category=Category.objects.create(name="C"), city="Cali", department="Valle")
    EventParticipant.objects.create(event=event, brand_name="Expo", business=business)
    CardVisit.objects.create(business=business)

    assert api.get(f"/api/admin/events/{event.id}/stats/").status_code == 403
    admin, _ = client("a@x.com", is_staff=True)
    data = admin.get(f"/api/admin/events/{event.id}/stats/").json()
    assert data["registrations"]["total"] == 3 and data["registrations"]["status"]["rejected"] == 1
    by_label = {a["label"]: a for a in data["answers"]}
    assert by_label["Personas"]["total"] == 5  # la rechazada no suma
    assert by_label["Sede"]["options"] == [{"label": "Cali", "count": 2}, {"label": "Palmira", "count": 0}]
    assert data["memory"]["views"] == 3 and data["memory"]["visitors"] == 2 and data["memory"]["likes"] == 1
    assert data["exhibitors"]["ranking"][0] == {"id": business.id, "name": "Expo", "visits": 1, "clicks": 0, "discounts": 0}
