from django.urls import path
from rest_framework.routers import DefaultRouter

from .views import AccessDetailView, AccessListView, AccountViewSet, EventPaymentsView, EventsReportView, MovementViewSet, OptionsView

router = DefaultRouter()
router.register("admin/treasury/accounts", AccountViewSet, basename="treasury-account")
router.register("admin/treasury/movements", MovementViewSet, basename="treasury-movement")

urlpatterns = [
    path("admin/treasury/options/", OptionsView.as_view(), name="treasury-options"),
    path("admin/treasury/event-payments/", EventPaymentsView.as_view(), name="treasury-event-payments"),
    path("admin/treasury/events-report/", EventsReportView.as_view(), name="treasury-events-report"),
    path("admin/treasury/access/", AccessListView.as_view(), name="treasury-access"),
    path("admin/treasury/access/<int:user_id>/", AccessDetailView.as_view(), name="treasury-access-detail"),
] + router.urls
