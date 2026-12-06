from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView

admin.site.site_header = "Tribu Paridas — Administración"
admin.site.site_title = "Tribu Paridas Admin"
admin.site.index_title = "Panel de administración"

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/schema/", SpectacularAPIView.as_view(), name="schema"),
    path("api/docs/", SpectacularSwaggerView.as_view(url_name="schema"), name="api-docs"),
    path("api/", include("apps.core.urls")),
    path("api/", include("apps.users.urls")),
    path("api/", include("apps.categories.urls")),
    path("api/", include("apps.businesses.urls")),
    path("api/", include("apps.questions.urls")),
    path("api/", include("apps.reviews.urls")),
    path("api/", include("apps.news.urls")),
    path("api/", include("apps.blog.urls")),
    path("api/", include("apps.festejos.urls")),
    path("api/", include("apps.access.urls")),
    path("api/", include("apps.portal.urls")),
    path("api/", include("apps.alimentacion.urls")),
    path("api/", include("apps.events.urls")),
    path("api/", include("apps.tesoreria.urls")),
    path("api/", include("apps.prestamos.urls")),
    path("api/", include("apps.informacion.urls")),
    path("api/", include("apps.directorio.urls")),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
