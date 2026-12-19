from collections import Counter
from datetime import date, timedelta

from django.db.models import Count
from django.db.models.functions import ExtractHour, TruncDate
from django.utils import timezone
from rest_framework import generics, permissions, status, viewsets
from rest_framework.response import Response
from rest_framework.throttling import UserRateThrottle
from rest_framework.views import APIView

from apps.core.validators import validate_phone_with_country_code

from .models import (
    BOOLEAN_SITE_SETTINGS,
    SITE_SETTING_KEYS,
    ActivityLog,
    FeatureFlag,
    MonthlyReport,
    PageView,
    SiteSetting,
    UsageEvent,
    get_site_settings,
    log_activity,
)
from .module_stats import deployments, module_stats
from .permissions import IsSuperAdmin
from .reports import ANALYTICS_EXCLUDED_PATHS, ensure_previous_month_report
from .serializers import ActivityLogSerializer, FeatureFlagSerializer, MonthlyReportSerializer, PageViewCreateSerializer



class SiteSettingsView(APIView):
    """GET /api/site-settings/ — público (la pantalla de acceso pendiente lo lee);
    PATCH — solo el equipo admin cambia los ajustes generales del sitio."""

    def get_permissions(self):
        if self.request.method == "GET":
            return [permissions.AllowAny()]
        return [permissions.IsAdminUser()]

    def get(self, request):
        return Response(get_site_settings())

    def patch(self, request):
        unknown = set(request.data) - set(SITE_SETTING_KEYS)
        if unknown:
            return Response({"detail": f"Ajuste desconocido: {', '.join(sorted(unknown))}."}, status=400)
        errors = {}
        values = {}
        for key, raw in request.data.items():
            value = str(raw if raw is not None else "").strip()
            if key in BOOLEAN_SITE_SETTINGS:
                if value.lower() not in ("1", "0", "true", "false"):
                    errors[key] = ["Debe ser verdadero o falso."]
                    continue
                value = "1" if value.lower() in ("1", "true") else "0"
            if key == "access_whatsapp" and value:
                try:
                    validate_phone_with_country_code(value)
                except Exception:
                    errors[key] = ["Escribe el número con el código de país, ej: +57 300 000 0000."]
                    continue
            values[key] = value
        if errors:
            return Response(errors, status=400)
        for key, value in values.items():
            setting, _ = SiteSetting.objects.get_or_create(key=key)
            if setting.value != value:
                old = setting.value
                setting.value = value
                setting.save()
                log_activity(
                    request.user, "site_setting_changed",
                    f"{request.user.email} cambió «{SITE_SETTING_KEYS[key]}»: {old or 'vacío'} → {value or 'vacío'}.",
                )
        return Response(get_site_settings())


class ActivityLogViewSet(viewsets.ReadOnlyModelViewSet):
    """/api/admin/activity-log/ — historial de acciones de moderación admin."""

    queryset = ActivityLog.objects.all().select_related("actor", "content_type")
    serializer_class = ActivityLogSerializer
    permission_classes = [permissions.IsAdminUser]
    filterset_fields = ["action", "actor"]
    search_fields = ["description", "actor__email"]
    ordering_fields = ["created_at"]

    # Grupos de acciones para filtrar el historial (?group=descuentos): los descuentos aplicados a usuarias y a clientes externos.
    ACTION_GROUPS = {"descuentos": ["discount_redeemed", "external_discount_redeemed"]}

    def get_queryset(self):
        queryset = super().get_queryset()
        group = self.request.query_params.get("group")
        if group in self.ACTION_GROUPS:
            queryset = queryset.filter(action__in=self.ACTION_GROUPS[group])
        return queryset


class PageViewCreateView(generics.CreateAPIView):
    """POST /api/analytics/pageview/ — registra una vista de página. Público
    (hay páginas públicas como / y /login) pero guarda el usuario si hay sesión."""

    queryset = PageView.objects.all()
    serializer_class = PageViewCreateSerializer
    permission_classes = [permissions.AllowAny]

    def perform_create(self, serializer):
        user = self.request.user if self.request.user.is_authenticated else None
        serializer.save(user=user)


class AnalyticsSummaryView(APIView):
    """GET /api/admin/analytics/summary/ — solo Super Admin: cuándo se
    conecta la gente, qué páginas visitan y hasta dónde llegan."""

    permission_classes = [IsSuperAdmin]

    def get(self, request):
        since = timezone.now() - timedelta(days=14)
        qs = PageView.objects.filter(created_at__gte=since).exclude(ANALYTICS_EXCLUDED_PATHS)

        # "Vistas por día" se filtra en el frontend (semana/mes), así que
        # necesita más historial que el resto de las métricas de 14 días.
        since_by_day = timezone.now() - timedelta(days=31)
        qs_by_day = PageView.objects.filter(created_at__gte=since_by_day).exclude(ANALYTICS_EXCLUDED_PATHS)
        by_day = list(
            qs_by_day.annotate(day=TruncDate("created_at")).values("day").annotate(count=Count("id")).order_by("day")
        )
        by_hour = list(
            qs.annotate(hour=ExtractHour("created_at")).values("hour").annotate(count=Count("id")).order_by("hour")
        )
        top_pages = list(qs.values("path").annotate(count=Count("id")).order_by("-count")[:10])

        # Última página vista por sesión = hasta dónde llegó esa visita.
        recent = qs.order_by("session_id", "-created_at").values("session_id", "path")
        last_page_by_session = {}
        for row in recent:
            last_page_by_session.setdefault(row["session_id"], row["path"])
        last_pages = [{"path": path, "count": count} for path, count in Counter(last_page_by_session.values()).most_common(10)]

        return Response(
            {
                "total_pageviews": qs.count(),
                "unique_sessions": qs.values("session_id").distinct().count(),
                "unique_users": qs.exclude(user__isnull=True).values("user_id").distinct().count(),
                "by_day": by_day,
                "by_hour": by_hour,
                "top_pages": top_pages,
                "last_pages": last_pages,
            }
        )


# Qué se puede anotar desde la página: solo estas acciones de estos módulos.
USAGE_ACTIONS = {
    "directorio": {"whatsapp", "call", "share", "copy"},
    "festejos": {"share"},
    "informacion": {"whatsapp", "link"},
}


class UsageEventThrottle(UserRateThrottle):
    scope = "usage_event"


class UsageEventCreateView(APIView):
    """POST /api/analytics/event/ {module, action, object_id?} — anota algo que hizo una usuaria en un
    módulo (tocar «WhatsApp», compartir un festejo…). No guarda quién fue."""

    permission_classes = [permissions.IsAuthenticated]
    throttle_classes = [UsageEventThrottle]

    def post(self, request):
        module, action = request.data.get("module"), request.data.get("action")
        if action not in USAGE_ACTIONS.get(module, ()):
            return Response({"detail": "Acción no válida."}, status=status.HTTP_400_BAD_REQUEST)
        object_id = request.data.get("object_id")
        UsageEvent.objects.create(module=module, action=action, object_id=object_id if isinstance(object_id, int) and object_id > 0 else None)
        return Response(status=status.HTTP_204_NO_CONTENT)


class ModuleStatsView(APIView):
    """GET /api/admin/analytics/modules/?year=&month= — solo Super Admin: estadísticas por módulo del mes
    (por defecto el mes en curso) y los despliegues de ese mes."""

    permission_classes = [IsSuperAdmin]

    def get(self, request):
        today = timezone.localdate()
        try:
            year, month = int(request.query_params.get("year", today.year)), int(request.query_params.get("month", today.month))
            date(year, month, 1)
        except (TypeError, ValueError):
            return Response({"detail": "Mes no válido."}, status=status.HTTP_400_BAD_REQUEST)
        return Response({"year": year, "month": month, "modules": module_stats(year, month), "deployments": deployments(year, month)})


class FeatureFlagViewSet(viewsets.ModelViewSet):
    """/api/feature-flags/ — cualquiera puede leer (el sitio es abierto y los
    visitantes también necesitan saber si un módulo ya está activo); solo un
    Super Admin puede editar la fecha de activación. Sin create/delete: los
    flags se precargan por migración."""

    queryset = FeatureFlag.objects.all()
    serializer_class = FeatureFlagSerializer
    lookup_field = "key"
    http_method_names = ["get", "patch", "head", "options"]

    def get_permissions(self):
        if self.request.method in permissions.SAFE_METHODS:
            return [permissions.AllowAny()]
        return [IsSuperAdmin()]

    def perform_update(self, serializer):
        flag = serializer.save()
        log_activity(
            self.request.user,
            "feature_flag_updated",
            f"{self.request.user.email} programó «{flag.label}» para "
            f"{flag.activate_at.isoformat() if flag.activate_at else 'sin fecha'}"
            f"{' (forzado activo)' if flag.is_forced_active else ''}.",
            target=flag,
        )


class MonthlyReportViewSet(viewsets.ReadOnlyModelViewSet):
    """/api/admin/reports/monthly/ — solo Super Admin. Reportes ya generados
    (uno por mes, inmutables). Al listar se asegura que exista el del mes
    anterior, así no depende de que corra un cron el día 1."""

    queryset = MonthlyReport.objects.all()
    serializer_class = MonthlyReportSerializer
    permission_classes = [IsSuperAdmin]
    pagination_class = None

    def list(self, request, *args, **kwargs):
        ensure_previous_month_report()
        return super().list(request, *args, **kwargs)
