from django.urls import path
from rest_framework.routers import DefaultRouter

from .views import AccessDetailView, AccessListView, LoanViewSet, MyLoansView, MyPaymentView, MyReceiptView, PaymentViewSet, PeopleView, SummaryView

router = DefaultRouter()
router.register("admin/loans/items", LoanViewSet, basename="loan")
router.register("admin/loans/payments", PaymentViewSet, basename="loan-payment")

urlpatterns = [
    path("admin/loans/summary/", SummaryView.as_view(), name="loans-summary"),
    path("admin/loans/people/", PeopleView.as_view(), name="loans-people"),
    path("admin/loans/access/", AccessListView.as_view(), name="loans-access"),
    path("admin/loans/access/<int:user_id>/", AccessDetailView.as_view(), name="loans-access-detail"),
    path("me/loans/", MyLoansView.as_view(), name="my-loans"),
    path("me/loans/<int:pk>/payments/", MyPaymentView.as_view(), name="my-loan-payment"),
    path("me/loan-payments/<int:pk>/receipt/", MyReceiptView.as_view(), name="my-loan-receipt"),
] + router.urls
