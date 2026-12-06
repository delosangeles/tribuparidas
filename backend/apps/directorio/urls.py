from django.urls import path
from rest_framework.routers import DefaultRouter

from .views import AdminCategoryViewSet, AdminContactViewSet, ContactViewSet, FacetsView

router = DefaultRouter()
router.register("directory/contacts", ContactViewSet, basename="directory-contact")
router.register("admin/directory/contacts", AdminContactViewSet, basename="admin-directory-contact")
router.register("admin/directory/categories", AdminCategoryViewSet, basename="admin-directory-category")

urlpatterns = [path("directory/facets/", FacetsView.as_view(), name="directory-facets")] + router.urls
