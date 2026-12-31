from rest_framework.test import APITestCase
from rest_framework_simplejwt.tokens import AccessToken

from apps.academics.models import Classroom, Subject, TeachingAssignment
from apps.accounts.models import Role, User
from apps.common.testing import default_school
from apps.monitoring.models import LeadershipAccess, Position
from apps.schools.models import Level, School

from .models import AccessChange, AccessGrant
from .modules import CODES, FULL_CODES
from .services import modules_for

PASSWORD = "Rahasia#2026"


class AccessTests(APITestCase):
    def setUp(self):
        self.school = default_school()
        self.other_school = School.objects.create(code="mtsnj", name="MTs", level=Level.MTS)
        self.boss = self.make("bos", Role.FOUNDATION)
        self.admin = self.make("admin1", Role.ADMIN)
        self.teacher = self.make("guru1", Role.TEACHER)
        self.colleague = self.make("guru2", Role.TEACHER)
        self.student = self.make("siswa1", Role.STUDENT)
        fields = {"school": self.school, "grade": "X", "academic_year": "2026/2027"}
        self.mine = Classroom.objects.create(name="X RPL 1", **fields)
        self.foreign = Classroom.objects.create(name="X RPL 2", **fields)
        subject = Subject.objects.create(school=self.school, code="MTK", name="Matematika")
        TeachingAssignment.objects.create(teacher=self.teacher, subject=subject, classroom=self.mine)

    def make(self, username, role):
        user = User.objects.create_user(username, password=PASSWORD, full_name=username, role=role)
        if role != Role.FOUNDATION:
            user.schools.add(self.school)
        return user

    def grant(self, *modules, user=None, position="", **extra):
        if not position:
            user = user or self.teacher
        return AccessGrant.objects.create(
            school=self.school, user=user, position=position, modules=list(modules), **extra
        )

    def call(self, method, path, user=None, mode="admin", school=None, data=None):
        # Token asli (bukan force_authenticate) agar autentikasi Mode Admin ikut diuji.
        headers = {
            "Authorization": f"Bearer {AccessToken.for_user(user or self.teacher)}",
            "X-School": str((school or self.school).pk),
        }
        if mode:
            headers["X-Mode"] = mode
        return getattr(self.client, method)(f"/api/{path}", data, format="json", headers=headers)

    # --- Mode Admin ---

    def test_header_without_grant_gives_nothing(self):
        self.assertEqual(self.call("get", "users/").status_code, 403)
        self.assertEqual(self.call("post", "subjects/", data={"code": "A", "name": "B"}).status_code, 403)
        self.assertEqual(self.call("get", "classrooms/").data["count"], 1)

    def test_grant_only_applies_in_admin_mode(self):
        self.grant("kelas")
        self.assertEqual(self.call("get", "classrooms/", mode=None).data["count"], 1)
        self.assertEqual(self.call("get", "classrooms/").data["count"], 2)

    def test_only_ticked_modules_open(self):
        self.grant("mapel")
        self.assertEqual(self.call("post", "subjects/", data={"code": "IPA", "name": "IPA"}).status_code, 201)
        for path in (
            "users/",
            "payments/",
            "dashboard/statistics/",
            "school-settings/",
            "reports/assessments/",
        ):
            self.assertEqual(self.call("get", path).status_code, 403, path)
        # Data dasar boleh dibaca, tetapi tidak diubah.
        self.assertEqual(self.call("get", "classrooms/").data["count"], 2)
        self.assertEqual(self.call("delete", f"classrooms/{self.foreign.pk}/").status_code, 403)

    def test_full_access_opens_every_admin_page_but_not_super_admin(self):
        self.grant(is_full=True)
        paths = (
            "users/ payments/ dashboard/ dashboard/live/ dashboard/statistics/ school-settings/ school-features/ "
            "subject-categories/ reports/assessments/ timetable/teacher-loads/ exam-events/ exam-committee/ "
            "assessments/question-bank/ learning-media/ announcements/ grade-types/ academic-years/promotion/ "
        ).split()
        for path in paths:
            expected = self.call("get", path, user=self.admin, mode=None).status_code
            self.assertEqual(self.call("get", path).status_code, expected, path)
        self.assertEqual(self.call("get", "dashboard/").data["role"], Role.ADMIN)
        for path in ("access/", "schools/summary/", "auth/impersonate/"):
            self.assertEqual(self.call("get", path).status_code, 403, path)
        self.assertEqual(self.call("post", "schools/", data={"code": "x", "name": "x"}).status_code, 403)
        response = self.call("put", "school-features/kuis_qr/", data={"is_active": True})
        self.assertEqual(response.status_code, 403)

    def test_revoking_applies_immediately(self):
        grant = self.grant("pengguna")
        self.assertEqual(self.call("get", "users/").status_code, 200)
        grant.delete()
        self.assertEqual(self.call("get", "users/").status_code, 403)

    def test_grant_is_per_school(self):
        self.teacher.schools.add(self.other_school)
        self.grant("pengguna")
        self.assertEqual(self.call("get", "users/", school=self.other_school).status_code, 403)

    def test_student_and_admin_accounts_are_not_affected(self):
        self.grant("pengguna", user=self.student)
        self.assertEqual(self.call("get", "users/", user=self.student).status_code, 403)
        self.assertEqual(self.call("get", "users/", user=self.admin).status_code, 200)

    def test_borrowed_role_is_never_saved(self):
        self.teacher.act_as_admin()
        self.teacher.full_name = "Nama Baru"
        self.teacher.save()
        self.assertTrue(self.teacher.is_admin_role)
        self.assertEqual(User.objects.get(pk=self.teacher.pk).role, Role.TEACHER)

    # --- Admin yang dibatasi ---

    def test_admin_has_everything_until_restricted(self):
        self.assertEqual(modules_for(self.admin, self.school), FULL_CODES)
        admin_column = self.save(user=self.teacher.pk, modules=[]).data["positions"][0]
        self.assertEqual((admin_column["code"], admin_column["is_full"]), ("admin", True))
        self.assertEqual(
            self.call("get", f"payments/?classroom={self.mine.pk}", user=self.admin).status_code, 200
        )

    def test_restricted_admin_only_opens_ticked_modules(self):
        self.save(position="admin", modules=["kelas"])
        get = lambda path: self.call("get", path, user=self.admin).status_code  # noqa: E731
        for path in (
            "payments/",
            "school-settings/",
            "dashboard/statistics/",
            "learning-media/",
            "gradebook/1/",
        ):
            self.assertEqual(get(path), 403, path)
        for path in (
            "classrooms/ users/ dashboard/ dashboard/live/ announcements/ school-settings/effective/ access/me/ "
            "auth/me/ schools/ exam-committee/access/ monitoring/letterhead/ chat/conversations/ tasks/"
        ).split():
            self.assertEqual(get(path), 200, path)
        self.assertEqual(self.call("delete", f"users/{self.student.pk}/", user=self.admin).status_code, 403)
        self.assertEqual(
            self.call("delete", f"classrooms/{self.foreign.pk}/", user=self.admin).status_code, 204
        )

    def test_admin_without_any_module(self):
        self.save(position="admin", modules=[])
        self.assertEqual(modules_for(self.admin, self.school), [])
        self.assertEqual(self.call("get", "dashboard/", user=self.admin).status_code, 200)
        self.assertEqual(self.call("get", "users/", user=self.admin).status_code, 403)
        self.save(position="admin", is_full=True)
        self.assertEqual(self.call("get", "users/", user=self.admin).status_code, 200)

    def test_admin_account_adds_to_admin_column(self):
        self.save(position="admin", modules=["kelas"])
        self.save(user=self.admin.pk, modules=["pembayaran"])
        self.assertEqual(modules_for(self.admin, self.school), ["kelas", "pembayaran"])
        self.assertEqual(
            self.call("get", f"payments/?classroom={self.mine.pk}", user=self.admin).status_code, 200
        )

    def test_restriction_is_per_school_and_not_for_super_admin(self):
        self.admin.schools.add(self.other_school)
        self.save(position="admin", modules=[])
        self.assertEqual(
            self.call("get", "users/", user=self.admin, school=self.other_school).status_code, 200
        )
        self.assertEqual(self.call("get", "users/", user=self.boss).status_code, 200)

    def test_restricted_admin_cannot_raise_own_access(self):
        self.save(position="admin", modules=["pengguna", "pengaturan"])
        other = self.make("admin2", Role.ADMIN)
        self.save(user=other.pk, is_full=True)
        call = lambda *args, **kw: self.call(*args, user=self.admin, **kw).status_code  # noqa: E731
        self.assertEqual(call("post", f"users/{other.pk}/reset-password/", data={}), 404)
        self.assertEqual(call("patch", f"users/{self.colleague.pk}/", data={"role": "admin"}), 400)
        leader = {"user": self.colleague.pk, "position": "kepala_sekolah"}
        self.assertEqual(call("post", "monitoring/leaders/", data=leader), 403)
        self.assertEqual(call("put", "access/", data={"position": "admin", "is_full": True}), 403)
        self.assertEqual(call("post", f"users/{self.student.pk}/reset-password/", data={}), 200)

    # --- Masuk sebagai Pengguna ---

    def enter(self, target, user=None, **kw):
        return self.call("post", "auth/impersonate/", user=user, data={"user": target.pk}, **kw)

    def inside(self, method, path, token, school=None, mode="admin", data=None):
        headers = {"Authorization": f"Bearer {token}", "X-Mode": mode}
        if school:
            headers["X-School"] = str(school.pk)
        return getattr(self.client, method)(f"/api/{path}", data, format="json", headers=headers)

    def test_impersonate_is_never_part_of_full_access(self):
        self.assertEqual(self.enter(self.student, user=self.admin).status_code, 403)
        self.save(position="admin", is_full=True)
        self.save(user=self.teacher.pk, is_full=True)
        for user in (self.admin, self.teacher):
            self.assertEqual(self.enter(self.student, user=user).status_code, 403)
            self.assertEqual(self.call("get", "auth/impersonate/", user=user).status_code, 403)
            self.assertEqual(self.call("get", "auth/impersonate/classrooms/", user=user).status_code, 403)

    def test_impersonate_ticked_next_to_full_access(self):
        res = self.save(position="admin", is_full=True, modules=["masuk_sebagai"])
        self.assertEqual(
            (res.data["positions"][0]["is_full"], res.data["positions"][0]["modules"]), (True, CODES)
        )
        self.assertEqual(
            AccessChange.objects.first().description, "Semua fitur admin, Masuk sebagai Pengguna"
        )
        self.assertTrue(self.call("get", "access/me/", user=self.admin).data["is_full"])
        self.assertEqual(self.enter(self.student, user=self.admin).status_code, 200)
        self.assertEqual(self.call("get", "users/", user=self.admin).status_code, 200)

    def test_impersonate_needs_admin_mode_and_only_offers_safe_accounts(self):
        self.save(user=self.teacher.pk, modules=["masuk_sebagai"])
        leader, granted, outsider, inactive = (
            self.make(name, Role.TEACHER) for name in ("kepsek", "operator", "luar", "lama")
        )
        LeadershipAccess.objects.create(school=self.school, user=leader, position="kepala_sekolah")
        self.grant("kelas", user=granted)
        outsider.schools.set([self.other_school])
        User.objects.filter(pk=inactive.pk).update(is_active=False)
        self.assertEqual(self.enter(self.student, mode=None).status_code, 403)
        rows = self.call("get", "auth/impersonate/").data["results"]
        self.assertEqual({row["username"] for row in rows}, {"guru2", "siswa1"})
        for target in (self.boss, self.admin, self.teacher, leader, granted, outsider, inactive):
            self.assertEqual(self.enter(target).status_code, 400, target.username)
        self.assertEqual(self.enter(self.colleague).status_code, 200)
        Classroom.objects.create(school=self.other_school, name="VII", grade="VII", academic_year="2026/2027")
        self.assertEqual(len(self.call("get", "auth/impersonate/classrooms/").data), 2)

    def test_impersonated_session_stays_in_school_without_admin_mode(self):
        self.save(user=self.teacher.pk, modules=["masuk_sebagai"])
        self.save(position="guru", modules=["pembayaran"])
        self.colleague.schools.add(self.other_school)
        tokens = self.enter(self.colleague).data
        tokens = self.client.post("/api/auth/refresh/", {"refresh": tokens["refresh"]}).data
        get = lambda path, **kw: self.inside("get", path, tokens["access"], **kw)  # noqa: E731
        self.assertEqual(get("auth/me/").data["impersonator"]["id"], self.teacher.pk)
        self.assertEqual([row["id"] for row in get("schools/").data], [self.school.pk])
        self.assertEqual(get("classrooms/", school=self.other_school).status_code, 403)
        self.assertEqual(get("access/me/").data, {"modules": [], "is_full": False})
        self.assertEqual(get(f"payments/?classroom={self.mine.pk}").status_code, 403)
        again = self.inside("post", "auth/impersonate/", tokens["access"], data={"user": self.student.pk})
        self.assertEqual(again.status_code, 403)

    def test_impersonated_session_ends_when_access_is_revoked(self):
        self.save(user=self.teacher.pk, modules=["masuk_sebagai"])
        token = self.enter(self.student).data["access"]
        self.assertEqual(self.inside("get", "auth/me/", token).status_code, 200)
        self.save(user=self.teacher.pk, modules=["kelas"])
        self.assertEqual(self.inside("get", "auth/me/", token).status_code, 401)

    # --- Tidak bisa menaikkan hak sendiri ---

    def test_cannot_create_or_promote_admin(self):
        self.grant("pengguna")
        data = {"username": "baru", "full_name": "Baru", "role": "admin", "password": PASSWORD}
        self.assertEqual(self.call("post", "users/", data=data).status_code, 400)
        self.assertEqual(self.call("post", "users/", data={**data, "role": "teacher"}).status_code, 201)
        response = self.call("patch", f"users/{self.colleague.pk}/", data={"role": "admin"})
        self.assertEqual(response.status_code, 400)
        response = self.call("patch", f"users/{self.teacher.pk}/", data={"role": "admin"})
        self.assertEqual(response.status_code, 404)

    def test_cannot_take_over_privileged_accounts(self):
        self.grant("pengguna")
        self.grant("rapor", user=self.colleague)
        headmaster = self.make("kepsek", Role.TEACHER)
        LeadershipAccess.objects.create(school=self.school, user=headmaster, position=Position.HEADMASTER)
        self.grant("laporan", position=Position.HEADMASTER)
        for target in (self.admin, self.colleague, headmaster):
            response = self.call("post", f"users/{target.pk}/reset-password/", data={})
            self.assertEqual(response.status_code, 404, target)
            self.assertEqual(self.call("delete", f"users/{target.pk}/").status_code, 404)
        cards = {"user_ids": [self.admin.pk], "reset_password": True}
        self.assertEqual(self.call("post", "users/account-cards/", data=cards).status_code, 400)
        response = self.call("post", f"users/{self.student.pk}/reset-password/", data={})
        self.assertEqual(response.status_code, 200)

    def test_cannot_assign_positions(self):
        self.grant(is_full=True)
        data = {"user": self.teacher.pk, "position": "kepala_sekolah"}
        self.assertEqual(self.call("post", "monitoring/leaders/", data=data).status_code, 403)

    # --- Gabungan jabatan + akun ---

    def test_modules_are_union_of_position_account_and_all_teachers(self):
        self.grant("statistik", position=Position.CURRICULUM)
        self.grant("mapel", position="guru")
        self.assertEqual(modules_for(self.teacher, self.school), ["mapel"])
        leader = LeadershipAccess.objects.create(
            school=self.school, user=self.teacher, position=Position.CURRICULUM
        )
        self.grant("pengguna")
        self.assertEqual(modules_for(self.teacher, self.school), ["pengguna", "mapel", "statistik"])
        leader.is_active = False
        leader.save()
        self.assertEqual(modules_for(self.teacher, self.school), ["pengguna", "mapel"])

    # --- Mengatur ceklis ---

    def test_only_super_admin_manages_access(self):
        data = {"user": self.teacher.pk, "modules": CODES}
        for user in (self.admin, self.teacher, self.student):
            self.assertEqual(self.call("get", "access/", user=user).status_code, 403)
            self.assertEqual(self.call("put", "access/", user=user, data=data).status_code, 403)

    def save(self, **data):
        return self.call("put", "access/", user=self.boss, mode=None, data=data)

    def test_save_and_revoke_with_history(self):
        response = self.save(user=self.teacher.pk, modules=["rapor", "mapel"])
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["accounts"][0]["modules"], ["mapel", "rapor"])
        self.assertEqual(
            self.call("get", "access/me/").data, {"modules": ["mapel", "rapor"], "is_full": False}
        )
        self.save(user=self.teacher.pk, is_full=True)
        self.assertTrue(self.call("get", "access/me/").data["is_full"])
        self.save(position="kepala_sekolah", modules=["laporan"])
        self.assertEqual(self.save(user=self.teacher.pk, modules=[]).data["accounts"], [])
        self.assertEqual(AccessGrant.objects.count(), 1)
        self.assertEqual(
            list(AccessChange.objects.values_list("description", flat=True)),
            ["Dicabut", "Laporan Nilai", "Semua fitur admin", "Mata Pelajaran, Rapor & Buku Induk"],
        )

    def test_invalid_targets(self):
        outsider = User.objects.create_user("luar", password=PASSWORD, full_name="Luar", role=Role.TEACHER)
        for data in (
            {"modules": ["mapel"]},
            {"user": self.student.pk, "modules": ["mapel"]},
            {"user": outsider.pk, "modules": ["mapel"]},
            {"user": self.teacher.pk, "position": "guru", "modules": ["mapel"]},
            {"position": "guru", "modules": ["superadmin"]},
        ):
            self.assertEqual(self.save(**data).status_code, 400, data)
