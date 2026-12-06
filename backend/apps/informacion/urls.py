from rest_framework.routers import DefaultRouter

from .views import AdminCategoryViewSet, AdminPostViewSet, CategoryViewSet, PostViewSet

router = DefaultRouter()
router.register("info/categories", CategoryViewSet, basename="info-category")
router.register("info/posts", PostViewSet, basename="info-post")
router.register("admin/info/categories", AdminCategoryViewSet, basename="admin-info-category")
router.register("admin/info/posts", AdminPostViewSet, basename="admin-info-post")

urlpatterns = router.urls
