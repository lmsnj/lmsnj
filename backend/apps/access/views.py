from rest_framework import serializers
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.models import Role, User
from apps.accounts.permissions import IsFoundation
from apps.monitoring.models import LeadershipAccess
from apps.schools.context import active_school, require_school

from .models import POSITION_CHOICES, SCHOOL_ADMIN, AccessChange, AccessGrant
from .modules import CODES, MODULES, is_full_access
from .services import codes_of, modules_for, save_grant

HISTORY_LIMIT = 30
GRANTABLE_ROLES = (Role.TEACHER, Role.ADMIN)


class MyAccessView(APIView):
    """Fitur admin milik akun ini di sekolah aktif (menentukan tombol Mode Admin & menunya)."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        # Akun yang sedang dimasuki orang lain (bukan Super Admin) tidak punya Mode Admin.
        locked = request.user.locked_school_id
        codes = [] if locked else modules_for(request.user, active_school(request))
        return Response({"modules": codes, "is_full": is_full_access(codes)})


class GrantSerializer(serializers.Serializer):
    position = serializers.ChoiceField(choices=POSITION_CHOICES, required=False)
    user = serializers.PrimaryKeyRelatedField(queryset=User.objects.none(), required=False)
    modules = serializers.ListField(child=serializers.ChoiceField(choices=CODES), default=list)
    is_full = serializers.BooleanField(default=False)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["user"].queryset = User.objects.filter(
            role__in=GRANTABLE_ROLES, schools=self.context["school"]
        )
        self.fields["user"].error_messages["does_not_exist"] = "Pilih akun guru atau admin di sekolah ini."

    def validate(self, attrs):
        if ("position" in attrs) == ("user" in attrs):
            raise serializers.ValidationError("Pilih satu jabatan atau satu akun.")
        return attrs


class AccessMatrixView(APIView):
    """GET: ceklis hak akses sekolah aktif. PUT {position | user, modules, is_full}: simpan satu kolom / akun."""

    permission_classes = [IsFoundation]

    def get(self, request):
        school = require_school(request)
        grants = list(AccessGrant.objects.filter(school=school).select_related("user"))
        by_position = {grant.position: grant for grant in grants if grant.user_id is None}
        holders = {}
        leaders = LeadershipAccess.objects.filter(school=school, is_active=True).select_related("user")
        for leader in leaders.order_by("user__full_name"):
            holders.setdefault(leader.position, []).append(leader.user.full_name)

        def access(grant):
            return {"modules": codes_of(grant) if grant else [], "is_full": bool(grant and grant.is_full)}

        by_position.setdefault(SCHOOL_ADMIN, AccessGrant(is_full=True))  # belum diatur = semua fitur

        return Response(
            {
                "modules": [
                    {
                        "code": m.code,
                        "label": m.label,
                        "info": m.info,
                        "group": m.group,
                        "explicit": m.explicit,
                    }
                    for m in MODULES
                ],
                "positions": [
                    {
                        "code": code,
                        "label": label,
                        "holders": holders.get(code, []),
                        **access(by_position.get(code)),
                    }
                    for code, label in POSITION_CHOICES
                ],
                "accounts": sorted(
                    (
                        {
                            "user": g.user_id,
                            "name": g.user.full_name,
                            "username": g.user.username,
                            "role": g.user.get_role_display(),
                            **access(g),
                        }
                        for g in grants
                        # Akun yang sudah bukan guru / admin tidak memakai baris ini lagi.
                        if g.user_id and g.user.role in GRANTABLE_ROLES
                    ),
                    key=lambda row: row["name"],
                ),
                "history": [
                    {
                        "id": change.id,
                        "target": change.target,
                        "description": change.description,
                        "changed_by": change.changed_by.full_name if change.changed_by else None,
                        "changed_at": change.changed_at,
                    }
                    for change in AccessChange.objects.filter(school=school).select_related("changed_by")[
                        :HISTORY_LIMIT
                    ]
                ],
            }
        )

    def put(self, request):
        school = require_school(request)
        serializer = GrantSerializer(data=request.data, context={"school": school})
        serializer.is_valid(raise_exception=True)
        save_grant(school, request.user, **serializer.validated_data)
        return self.get(request)
