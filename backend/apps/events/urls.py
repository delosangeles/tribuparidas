from django.urls import path
from rest_framework.routers import DefaultRouter

from .memory_views import AdminEventPhotoViewSet, AdminMemoryViewSet, EventLikeView, EventMemoriesListView, EventMemoriesView
from .public_views import EventRegistrationEditView, EventRegistrationFormView

from .views import AdminEventFieldViewSet, AdminEventViewSet, AdminRegistrationViewSet

router = DefaultRouter()
router.register("admin/events", AdminEventViewSet, basename="admin-event")
router.register("admin/event-fields", AdminEventFieldViewSet, basename="admin-event-field")
router.register("admin/event-registrations", AdminRegistrationViewSet, basename="admin-event-registration")

router.register("admin/event-photos", AdminEventPhotoViewSet, basename="admin-event-photo")
router.register("admin/event-memories", AdminMemoryViewSet, basename="admin-event-memory")

urlpatterns = [
    path("events/memories/", EventMemoriesListView.as_view(), name="event-memories-list"),
    path("events/<slug:slug>/like/", EventLikeView.as_view(), name="event-like"),
    path("events/<slug:slug>/memories/", EventMemoriesView.as_view(), name="event-memories"),
    path("events/registrations/<str:token>/", EventRegistrationEditView.as_view(), name="event-registration-edit"),
    path("events/<slug:slug>/registration/", EventRegistrationFormView.as_view(), name="event-registration-form"),
] + router.urls
