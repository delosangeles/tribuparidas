from django.urls import path
from rest_framework.routers import DefaultRouter

from .public_views import EventRegistrationEditView, EventRegistrationFormView

from .views import AdminEventFieldViewSet, AdminEventViewSet, AdminRegistrationViewSet

router = DefaultRouter()
router.register("admin/events", AdminEventViewSet, basename="admin-event")
router.register("admin/event-fields", AdminEventFieldViewSet, basename="admin-event-field")
router.register("admin/event-registrations", AdminRegistrationViewSet, basename="admin-event-registration")

urlpatterns = [
    path("events/registrations/<str:token>/", EventRegistrationEditView.as_view(), name="event-registration-edit"),
    path("events/<slug:slug>/registration/", EventRegistrationFormView.as_view(), name="event-registration-form"),
] + router.urls
