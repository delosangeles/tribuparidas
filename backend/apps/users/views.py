import secrets

from django.db import transaction
from django.db.models import ProtectedError
from django.shortcuts import get_object_or_404
from rest_framework import generics, mixins, permissions, serializers, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.views import TokenObtainPairView

from apps.access.services import can, module_permission
from apps.core.models import log_activity
from apps.core.permissions import IsSuperAdmin

from .filters import FROM_EXCEL, AdminUserFilter
from .models import Child, Notification, User
from .serializers import (
    AdminUserCreateSerializer,
    AdminUserSerializer,
    ChangePasswordSerializer,
    ChildSerializer,
    CustomTokenObtainPairSerializer,
    MeUpdateSerializer,
    NotificationSerializer,
    PasswordResetRequestSerializer,
    PhotoUploadSerializer,
    RegisterSerializer,
    UserSerializer,
    user_role,
)


class RegisterView(generics.CreateAPIView):
    """POST /api/auth/register/ — acepta a todas: la cuenta queda activa y
    aprobada (puede iniciar sesión y usar la página, sin tokens: no hay
    auto-login), pero marcada "pendiente de revisar" para que el equipo admin
    confirme que pertenece al grupo de WhatsApp."""

    queryset = User.objects.all()
    serializer_class = RegisterSerializer
    permission_classes = [permissions.AllowAny]

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        if user.needs_review:
            detail = "¡Registro recibido! Tu cuenta ya está activa, puedes iniciar sesión."
        elif user.is_approved:
            detail = "¡Listo! Ya activaste tu contraseña, puedes iniciar sesión."
        else:
            detail = (
                "¡Registro recibido! Ya puedes iniciar sesión. Para entrar a la página, un administrador debe "
                "confirmar que perteneces al grupo de WhatsApp de la tribu."
            )
        return Response(
            {"detail": detail, "user": UserSerializer(user).data},
            status=status.HTTP_201_CREATED,
        )


class CustomTokenObtainPairView(TokenObtainPairView):
    """POST /api/auth/login/"""

    serializer_class = CustomTokenObtainPairSerializer


class LogoutView(APIView):
    """POST /api/auth/logout/ — invalida el refresh token (blacklist)."""

    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        refresh_token = request.data.get("refresh")
        if not refresh_token:
            return Response({"detail": "El campo 'refresh' es requerido."}, status=status.HTTP_400_BAD_REQUEST)
        try:
            token = RefreshToken(refresh_token)
            token.blacklist()
        except TokenError:
            return Response({"detail": "Token inválido o ya expirado."}, status=status.HTTP_400_BAD_REQUEST)
        return Response(status=status.HTTP_205_RESET_CONTENT)


class PasswordResetRequestView(APIView):
    """POST /api/auth/password-reset-request/ — no hay email: solo le avisa
    al equipo admin (notificación interna) para que resetee la contraseña a mano."""

    permission_classes = [permissions.AllowAny]

    def post(self, request):
        serializer = PasswordResetRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(
            {"detail": "Le avisamos al equipo. Te contactarán por WhatsApp para ayudarte a recuperar el acceso."},
            status=status.HTTP_200_OK,
        )


class RequestAccessView(APIView):
    """POST /api/me/request-access/ — una cuenta sin aprobar avisa al equipo admin
    que pide acceso (para que confirmen que pertenece al grupo de WhatsApp)."""

    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        user = request.user
        if user.is_approved:
            return Response({"detail": "Tu cuenta ya está aprobada."}, status=status.HTTP_400_BAD_REQUEST)
        already = Notification.objects.filter(
            type=Notification.Type.ACCESS_REQUEST, related_user=user, is_read=False
        ).exists()
        if not already:
            Notification.objects.create(
                type=Notification.Type.ACCESS_REQUEST,
                related_user=user,
                message=f"{user.get_full_name()} ({user.email}) pide que aprueben su acceso: confirmar que está en el grupo de WhatsApp.",
            )
        return Response(
            {"detail": "Listo, le avisamos al equipo. Te aprobarán cuando confirmen que estás en el grupo."}, status=202
        )


class MeView(generics.RetrieveUpdateAPIView):
    """GET/PUT/PATCH /api/me/"""

    permission_classes = [permissions.IsAuthenticated]

    def get_object(self):
        return self.request.user

    def get_serializer_class(self):
        if self.request.method in ("PUT", "PATCH"):
            return MeUpdateSerializer
        return UserSerializer

    def get_serializer_context(self):
        return {**super().get_serializer_context(), "request": self.request}

    def update(self, request, *args, **kwargs):
        super().update(request, *args, **kwargs)
        return Response(UserSerializer(request.user, context=self.get_serializer_context()).data)


class MePhotoView(APIView):
    """POST /api/me/photo/ (multipart, campo `photo`) sube o reemplaza la foto
    de perfil; DELETE la quita. Se usa en el perfil, en los comentarios del
    blog y en los festejos de cumpleaños de la madre."""

    permission_classes = [permissions.IsAuthenticated]
    parser_classes = [MultiPartParser, FormParser]

    def post(self, request):
        serializer = PhotoUploadSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = request.user
        if user.photo:
            user.photo.delete(save=False)
        user.photo = serializer.validated_data["photo"]
        user.save(update_fields=["photo", "updated_at"])
        return Response(UserSerializer(user, context={"request": request}).data)

    def delete(self, request):
        user = request.user
        if user.photo:
            user.photo.delete(save=False)
            user.photo = None
            user.save(update_fields=["photo", "updated_at"])
        return Response(UserSerializer(user, context={"request": request}).data)


class MeChildPhotoView(APIView):
    """POST/DELETE /api/me/children/<id>/photo/ — la foto de un hijo/a propio.
    Solo la ven usuarias con sesión (en festejos aprobados) y el equipo admin."""

    permission_classes = [permissions.IsAuthenticated]
    parser_classes = [MultiPartParser, FormParser]

    def get_child(self, request, pk):
        return get_object_or_404(Child, pk=pk, user=request.user)

    def post(self, request, pk):
        child = self.get_child(request, pk)
        serializer = PhotoUploadSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        if child.photo:
            child.photo.delete(save=False)
        child.photo = serializer.validated_data["photo"]
        child.save(update_fields=["photo"])
        return Response(ChildSerializer(child, context={"request": request}).data)

    def delete(self, request, pk):
        child = self.get_child(request, pk)
        if child.photo:
            child.photo.delete(save=False)
            child.photo = None
            child.save(update_fields=["photo"])
        return Response(ChildSerializer(child, context={"request": request}).data)


class ChangePasswordView(APIView):
    """POST /api/me/change-password/ — autoservicio: la usuaria cambia su
    propia contraseña conociendo la actual (distinto del reset que hace un admin)."""

    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        serializer = ChangePasswordSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response({"detail": "Contraseña actualizada."})


UsersModulePermission = module_permission(
    "usuarios",
    {
        "list": "view",
        "retrieve": "view",
        "summary": "view",
        "update": ["edit", "approve"],
        "partial_update": ["edit", "approve"],
        "reset_password": "edit",
        "destroy": "delete",
    },
)


class AdminUserViewSet(
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    mixins.UpdateModelMixin,
    mixins.DestroyModelMixin,
    viewsets.GenericViewSet,
):
    """/api/admin/users/ — el admin puede activar/desactivar cuentas y editar
    nombre/apellido/WhatsApp; el email y el rol no se tocan desde acá."""

    # Las cuentas fusionadas en otra ya no se listan ni se pueden reactivar.
    queryset = User.objects.filter(merged_into__isnull=True).order_by("-created_at")
    serializer_class = AdminUserSerializer
    permission_classes = [UsersModulePermission]
    filterset_class = AdminUserFilter
    search_fields = ["email", "first_name", "last_name", "document_id", "whatsapp", "city"]
    ordering_fields = ["created_at", "email"]
    http_method_names = ["get", "patch", "post", "delete", "head", "options"]

    def get_permissions(self):
        # Crear cuentas y cambiar roles sigue siendo solo del Super Admin.
        if self.action in ("create", "set_role"):
            return [IsSuperAdmin()]
        if self.action == "convert_to_member":
            return [permissions.IsAdminUser()]
        return super().get_permissions()

    def get_object(self):
        obj = super().get_object()
        # Las madrinas no tocan cuentas de administradoras.
        if not self.request.user.is_staff and (obj.is_staff or obj.is_superuser):
            raise PermissionDenied("No puedes administrar cuentas de administradoras.")
        return obj

    def create(self, request, *args, **kwargs):
        """POST /api/admin/users/ — solo Super Admin: crea la cuenta directo
        (ya activa, sin pasar por el registro público) y puede asignarle de
        una vez el rol Administrador."""
        serializer = AdminUserCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        log_activity(
            request.user,
            "user_created_by_admin",
            f"{request.user.email} creó la cuenta de {user.email} ({user_role(user)}).",
            target=user,
        )
        return Response(
            {**AdminUserSerializer(user).data, "new_password": user.generated_password},
            status=status.HTTP_201_CREATED,
        )

    def destroy(self, request, *args, **kwargs):
        """DELETE /api/admin/users/{id}/ — elimina la cuenta y todo lo suyo
        (comentarios, favoritos, hijos...). No se puede con la propia cuenta
        ni con cuentas de administradoras. Si la usuaria tiene contenido que no
        se puede borrar en cascada (ej. blogs publicados), se avisa y se
        sugiere desactivarla."""
        user = self.get_object()
        if user.pk == request.user.pk:
            return Response({"detail": "No puedes eliminar tu propia cuenta."}, status=status.HTTP_400_BAD_REQUEST)
        if user.is_staff or user.is_superuser:
            return Response(
                {"detail": "No se pueden eliminar cuentas de administradoras. Quítale primero el rol."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        label = f"{user.get_full_name()} ({user.email})"
        try:
            with transaction.atomic():
                user.delete()
        except ProtectedError:
            return Response(
                {"detail": "Esta cuenta tiene contenido propio (por ejemplo blogs) que no se puede borrar con ella. Desactívala o quítale la aprobación en su lugar."},
                status=status.HTTP_409_CONFLICT,
            )
        log_activity(request.user, "user_deleted", f"{request.user.email} eliminó la cuenta de {label}.")
        return Response(status=status.HTTP_204_NO_CONTENT)

    def perform_update(self, serializer):
        user_ = self.request.user
        if not user_.is_staff:
            # Activar/desactivar es "aprobar"; cambiar datos es "editar".
            changed = set(serializer.validated_data) - {"is_active", "is_approved", "needs_review"}
            if ({"is_active", "is_approved", "needs_review"} & set(serializer.validated_data)) and not can(user_, "usuarios", "approve"):
                raise PermissionDenied("No tienes permiso para aprobar usuarias.")
            if changed and not can(user_, "usuarios", "edit"):
                raise PermissionDenied("No tienes permiso para editar usuarias.")
        was_active = serializer.instance.is_active
        was_approved = serializer.instance.is_approved
        before = (serializer.instance.first_name, serializer.instance.last_name, serializer.instance.whatsapp)
        # Aprobar a alguien siempre la deja activa (ej. cuentas del portal, que nacen inactivas).
        extra = {"is_active": True} if serializer.validated_data.get("is_approved") else {}
        # Tomar una decisión (aprobar o quitar la aprobación) cierra la revisión pendiente.
        if "is_approved" in serializer.validated_data:
            extra["needs_review"] = False
        was_pending_review = serializer.instance.needs_review
        user = serializer.save(**extra)

        if was_pending_review and not user.needs_review and user.is_approved == was_approved:
            log_activity(self.request.user, "user_reviewed", f"{self.request.user.email} revisó la cuenta de {user.email}.", target=user)

        if user.is_approved != was_approved:
            action_name = "user_approved" if user.is_approved else "user_unapproved"
            verb = "aprobó a" if user.is_approved else "quitó la aprobación a"
            log_activity(self.request.user, action_name, f"{self.request.user.email} {verb} {user.email}.", target=user)

        if user.is_active != was_active and not (user.is_approved and not was_approved):
            action_name = "user_activated" if user.is_active else "user_deactivated"
            verb = "activó" if user.is_active else "desactivó"
            log_activity(self.request.user, action_name, f"{self.request.user.email} {verb} a {user.email}.", target=user)

        if (user.first_name, user.last_name, user.whatsapp) != before:
            log_activity(
                self.request.user, "user_info_updated", f"{self.request.user.email} editó los datos de {user.email}.", target=user
            )

    @action(detail=True, methods=["post"])
    def convert_to_member(self, request, pk=None):
        """Pasa una cuenta "solo portal" a usuaria de la página (ve todo el sitio)."""
        user = self.get_object()
        if user.account_type == "member":
            return Response({"detail": "La cuenta ya es de usuaria de la página."}, status=400)
        user.account_type = "member"
        user.save(update_fields=["account_type", "updated_at"])
        log_activity(
            request.user, "account_converted_to_member",
            f"{request.user.email} pasó a {user.email} de cuenta portal a usuaria de la página.", target=user,
        )
        return Response(AdminUserSerializer(user).data)

    @action(detail=False, methods=["get"])
    def summary(self, request):
        """Conteos para los filtros rápidos del panel de usuarios."""
        users = User.objects.filter(merged_into__isnull=True)
        return Response(
            {
                "all": users.count(),
                "active": users.filter(is_approved=True).count(),
                # Se registraron, ya usan la página y esperan que un admin las revise.
                "pending_review": users.filter(needs_review=True).count(),
                # Se registraron y esperan que un admin confirme que están en el grupo de WhatsApp.
                "pending_approval": users.filter(registration_status="registered", is_approved=False).count(),
                "unregistered": users.filter(registration_status="pending_registration").count(),
                "from_excel": users.filter(FROM_EXCEL).count(),
            }
        )

    @action(detail=True, methods=["post"])
    def reset_password(self, request, pk=None):
        """Genera una contraseña nueva y la devuelve para que el admin se la
        pase a la usuaria por WhatsApp (no hay envío de correo)."""
        user = self.get_object()
        new_password = secrets.token_urlsafe(9)
        user.set_password(new_password)
        user.save(update_fields=["password"])
        log_activity(
            request.user, "user_password_reset", f"{request.user.email} reseteó la contraseña de {user.email}.", target=user
        )
        return Response({"new_password": new_password})

    @action(detail=True, methods=["post"], permission_classes=[IsSuperAdmin])
    def set_role(self, request, pk=None):
        """Solo Super Admin: asciende a Administrador o degrada a Usuario.
        No otorga/quita superusuario — eso se maneja fuera de la API."""
        user = self.get_object()
        is_staff = request.data.get("is_staff")
        if not isinstance(is_staff, bool):
            raise serializers.ValidationError({"is_staff": "Debe ser true o false."})
        if user.is_superuser:
            raise serializers.ValidationError({"detail": "No se puede cambiar el rol de un Super Admin desde aquí."})

        user.is_staff = is_staff
        user.save(update_fields=["is_staff"])
        action_name = "user_promoted_admin" if is_staff else "user_demoted_admin"
        verb = "ascendió a Administrador" if is_staff else "quitó el rol de Administrador a"
        log_activity(request.user, action_name, f"{request.user.email} {verb} {user.email}.", target=user)
        return Response(AdminUserSerializer(user).data)


class NotificationViewSet(mixins.ListModelMixin, mixins.UpdateModelMixin, viewsets.GenericViewSet):
    """/api/admin/notifications/ — avisos internos para el equipo admin."""

    queryset = Notification.objects.all().select_related("related_user")
    serializer_class = NotificationSerializer
    permission_classes = [permissions.IsAdminUser]
    filterset_fields = ["is_read", "type"]
    http_method_names = ["get", "patch", "post", "head", "options"]

    @action(detail=False, methods=["post"])
    def mark_all_read(self, request):
        self.get_queryset().filter(is_read=False).update(is_read=True)
        return Response(status=status.HTTP_204_NO_CONTENT)
