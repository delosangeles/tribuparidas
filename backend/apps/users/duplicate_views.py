"""/api/admin/duplicates/ — cuentas repetidas. Solo el Super Admin."""

from django.shortcuts import get_object_or_404
from rest_framework import serializers, status
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core.models import log_activity
from apps.core.permissions import IsSuperAdmin

from .duplicates import CHOOSABLE, candidates_queryset, find_pairs, merge_users, related_counts, suggested_keep
from .models import DuplicateDismissal, MemberProfile, UserMerge


def summary(user, request):
    photo = request.build_absolute_uri(user.photo.url) if user.photo else None
    return {
        "id": user.id,
        "name": user.get_full_name(),
        **{f: str(getattr(user, f) or "") for f in CHOOSABLE if f != "photo"},
        "photo": photo,
        "last_login": user.last_login,
        "created_at": user.created_at,
        "is_active": user.is_active,
        "is_staff": user.is_staff,
        "from_excel": MemberProfile.objects.filter(user=user, form_submitted_at__isnull=False).exists(),
        "registered": user.registration_status == "registered",
        "children": [{"name": c.name, "birth_date": c.birth_date} for c in user.children.all()],
    }


class DuplicateListView(APIView):
    permission_classes = [IsSuperAdmin]

    def get(self, request):
        return Response(
            [
                {
                    "reasons": sorted(reasons),
                    "keep": suggested_keep(a, b).id,
                    "accounts": [summary(a, request), summary(b, request)],
                }
                for a, b, reasons in find_pairs()
            ]
        )


class PairSerializer(serializers.Serializer):
    a = serializers.IntegerField(min_value=1)
    b = serializers.IntegerField(min_value=1)

    def validate(self, attrs):
        if attrs["a"] == attrs["b"]:
            raise serializers.ValidationError({"detail": "Elige dos cuentas distintas."})
        return attrs


def get_pair(data):
    pair = PairSerializer(data=data)
    pair.is_valid(raise_exception=True)
    return [get_object_or_404(candidates_queryset(), pk=pair.validated_data[key]) for key in ("a", "b")]


class DuplicateCompareView(APIView):
    """GET ?a=&b= — las dos cuentas lado a lado, con lo que tiene cada una."""

    permission_classes = [IsSuperAdmin]

    def get(self, request):
        a, b = get_pair(request.query_params)
        return Response(
            {"keep": suggested_keep(a, b).id, "accounts": [{**summary(u, request), "counts": related_counts(u)} for u in (a, b)]}
        )


class DuplicateMergeView(APIView):
    """POST {keep, remove, choices} — fusiona; la cuenta retirada queda desactivada."""

    permission_classes = [IsSuperAdmin]

    class Input(serializers.Serializer):
        keep = serializers.IntegerField(min_value=1)
        remove = serializers.IntegerField(min_value=1)
        choices = serializers.DictField(child=serializers.CharField(), required=False)

    def post(self, request):
        data = self.Input(data=request.data)
        data.is_valid(raise_exception=True)
        keep, record = merge_users(data.validated_data["keep"], data.validated_data["remove"], request.user, data.validated_data.get("choices"))
        log_activity(request.user, "users_merged", f"{request.user.email} fusionó la cuenta #{record.removed_id} en {keep.email}.", target=keep)
        left = {name: len(ids) for name, ids in record.details["left"].items()}
        return Response({"kept": keep.id, "left": left}, status=status.HTTP_201_CREATED)


class DuplicateDismissView(APIView):
    """POST {a, b} — «no son la misma persona»: no se vuelve a sugerir."""

    permission_classes = [IsSuperAdmin]

    def post(self, request):
        a, b = sorted(get_pair(request.data), key=lambda u: u.id)
        DuplicateDismissal.objects.get_or_create(first=a, second=b, defaults={"dismissed_by": request.user})
        return Response(status=status.HTTP_204_NO_CONTENT)


class DuplicateHistoryView(APIView):
    permission_classes = [IsSuperAdmin]

    def get(self, request):
        rows = UserMerge.objects.select_related("kept", "removed")[:100]
        return Response(
            [
                {
                    "id": r.id,
                    "kept": {"id": r.kept_id, "name": r.kept.get_full_name(), "email": r.kept.email},
                    "removed": {"id": r.removed_id, "name": r.removed.get_full_name(), "email": r.removed.email},
                    "created_at": r.created_at,
                }
                for r in rows
            ]
        )
