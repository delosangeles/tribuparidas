from django.urls import path
from rest_framework.routers import DefaultRouter
from rest_framework_simplejwt.views import TokenRefreshView

from .duplicate_views import DuplicateCompareView, DuplicateDismissView, DuplicateHistoryView, DuplicateListView, DuplicateMergeView
from .views import (
    AdminUserViewSet,
    ChangePasswordView,
    CustomTokenObtainPairView,
    LogoutView,
    MeChildPhotoView,
    MePhotoView,
    MeView,
    NotificationViewSet,
    PasswordResetRequestView,
    RequestAccessView,
    RegisterView,
)

admin_router = DefaultRouter()
admin_router.register("admin/users", AdminUserViewSet, basename="admin-user")
admin_router.register("admin/notifications", NotificationViewSet, basename="admin-notification")

urlpatterns = [
    path("auth/register/", RegisterView.as_view(), name="auth-register"),
    path("auth/login/", CustomTokenObtainPairView.as_view(), name="auth-login"),
    path("auth/refresh/", TokenRefreshView.as_view(), name="auth-refresh"),
    path("auth/logout/", LogoutView.as_view(), name="auth-logout"),
    path("auth/password-reset-request/", PasswordResetRequestView.as_view(), name="auth-password-reset-request"),
    path("me/", MeView.as_view(), name="me"),
    path("me/request-access/", RequestAccessView.as_view(), name="me-request-access"),
    path("me/photo/", MePhotoView.as_view(), name="me-photo"),
    path("me/children/<int:pk>/photo/", MeChildPhotoView.as_view(), name="me-child-photo"),
    path("me/change-password/", ChangePasswordView.as_view(), name="me-change-password"),
    path("admin/duplicates/", DuplicateListView.as_view(), name="duplicates"),
    path("admin/duplicates/compare/", DuplicateCompareView.as_view(), name="duplicates-compare"),
    path("admin/duplicates/merge/", DuplicateMergeView.as_view(), name="duplicates-merge"),
    path("admin/duplicates/dismiss/", DuplicateDismissView.as_view(), name="duplicates-dismiss"),
    path("admin/duplicates/history/", DuplicateHistoryView.as_view(), name="duplicates-history"),
    *admin_router.urls,
]
