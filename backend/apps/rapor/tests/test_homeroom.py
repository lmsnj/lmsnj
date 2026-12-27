import io
from datetime import date, datetime

from django.test import SimpleTestCase
from django.urls import reverse
from django.utils import timezone
from openpyxl import load_workbook
from rest_framework.test import APITestCase

from apps.academics.models import TeachingAssignment
from apps.accounts.models import Role
from apps.attendance.models import Attendance
from apps.schedule.models import TeachingSession

from .. import homeroom, services
from ..models import (
    ClassMember,
    DescriptionBank,
    Extracurricular,
    Predicate,
    PrintTemplate,
    ReportGrade,
    ReportState,
    ReportStatus,
    SemesterRecord,
    Student,
)
from .helpers import RaporFixture, make_user


class DaysAbsentTests(SimpleTestCase):
    def test_counts_days_not_sessions(self):
        d1, d2, d3, d4 = date(2026, 2, 2), date(2026, 2, 3), date(2026, 2, 4), date(2026, 2, 5)
        entries = [
            (d1, "S"), (d1, "S"), (d1, "S"),  # 3 sesi sakit = 1 hari sakit
            (d2, "I"), (d2, "H"),  # pernah hadir hari itu = tidak dihitung
            (d3, "A"), (d3, "I"), (d3, "A"),  # terbanyak alpa
            (d4, "S"), (d4, "I"),  # seri: sakit didahulukan
        ]  # fmt: skip
        self.assertEqual(homeroom.days_absent(entries), {"sick": 2, "permit": 0, "absent": 1})
        self.assertEqual(homeroom.days_absent([]), {"sick": 0, "permit": 0, "absent": 0})


class HomeroomTests(RaporFixture, APITestCase):
    def setUp(self):
        self.make_base()
        services.create_starters(self.school)
        self.leader = make_user("kepsek", Role.TEACHER)
        from apps.monitoring.models import LeadershipAccess

        LeadershipAccess.objects.create(school=self.school, user=self.leader, position="kepala_sekolah")
        self.pai = self.make_curriculum("PAI", "Pendidikan Agama")
        self.ani_user = make_user("ani", Role.STUDENT, classroom=self.classroom, nis="1")
        self.ani = Student.objects.create(school=self.school, full_name="Ani", nis="1", user=self.ani_user)
        self.budi = Student.objects.create(school=self.school, full_name="Budi", nis="2")
        for number, student in enumerate([self.ani, self.budi], 1):
            ClassMember.objects.create(
                school=self.school, class_group=self.group, student=student, number=number
            )
        ReportGrade.objects.create(
            school=self.school, student=self.ani, curriculum=self.pai, term=self.term, class_group=self.group,
            score=90,
        )  # fmt: skip
        DescriptionBank.objects.create(
            school=self.school, program=self.program, semester_number=2, curriculum=None, academic_year=self.term.academic_year,
            predicate=Predicate.objects.get(school=self.school, name="Sangat Baik"), text="Kokurikuler sangat baik.",
        )  # fmt: skip
        self.pramuka = Extracurricular.objects.create(school=self.school, name="Pramuka")
        self.pmr = Extracurricular.objects.create(school=self.school, name="PMR")

    def get(self, user):
        self.client.force_authenticate(user)
        res = self.client.get(reverse("rpt-homeroom"), {"class_group": self.group.pk})
        return res, (
            {s["full_name"]: s for s in res.data.get("students", [])} if res.status_code == 200 else {}
        )

    def put(self, user, records):
        self.client.force_authenticate(user)
        return self.client.put(
            reverse("rpt-homeroom"), {"class_group": self.group.pk, "records": records}, format="json"
        )

    def test_co_curricular_auto_then_edited_then_auto(self):
        res, rows = self.get(self.wali)
        self.assertEqual(res.status_code, 200)
        self.assertTrue(res.data["can_edit"])
        self.assertEqual(rows["Ani"]["co_curricular"], "Kokurikuler sangat baik.")
        self.assertEqual(rows["Budi"]["co_curricular"], "")  # belum ada nilai
        self.put(self.wali, [{"student": self.ani.pk, "co_curricular": "Teks wali."}])
        _, rows = self.get(self.wali)
        self.assertEqual(
            (rows["Ani"]["co_curricular"], rows["Ani"]["co_curricular_edited"]), ("Teks wali.", True)
        )
        self.put(self.wali, [{"student": self.ani.pk, "co_curricular": ""}])
        _, rows = self.get(self.wali)
        self.assertEqual(rows["Ani"]["co_curricular"], "Kokurikuler sangat baik.")

    def test_extras_attendance_note_and_leger(self):
        res = self.put(self.wali, [{
            "student": self.ani.pk, "sick": 2, "permit": "", "absent": 1, "homeroom_note": "Pertahankan.",
            "extras": [{"extracurricular": self.pramuka.pk, "score": 85, "description": "Aktif."},
                       {"extracurricular": self.pmr.pk, "score": 80, "description": "Rajin."}],
        }])  # fmt: skip
        self.assertEqual(res.status_code, 200, res.data)
        _, rows = self.get(self.wali)
        ani = rows["Ani"]
        self.assertEqual((ani["sick"], ani["permit"], ani["absent"]), (2, None, 1))
        self.assertEqual([e["name"] for e in ani["extras"]], ["Pramuka", "PMR"])
        self.client.force_authenticate(self.admin)
        res = self.client.get(reverse("rpt-leger-export"), {"class_group": self.group.pk})
        sheet = load_workbook(io.BytesIO(res.content)).active
        top = [c.value for c in sheet[8]]
        extra_col = top.index("EKSTRAKURIKULER") + 1
        row = {sheet.cell(r, 2).value: r for r in range(11, 13)}["Ani"]
        self.assertEqual(sheet.cell(row, extra_col).value, "Pramuka\nPMR")
        self.assertEqual(sheet.cell(row, extra_col + 1).value, "85\n80")
        self.assertEqual(
            [sheet.cell(row, extra_col + i).value for i in (3, 4, 5, 6)], [2, 0, 1, "Pertahankan."]
        )
        budi = {sheet.cell(r, 2).value: r for r in range(11, 13)}["Budi"]
        self.assertEqual(sheet.cell(budi, extra_col + 3).value, 0)  # kosong = 0 seperti leger lama

    def test_validation(self):
        dup = self.put(self.wali, [{"student": self.ani.pk, "extras": [
            {"extracurricular": self.pmr.pk}, {"extracurricular": self.pmr.pk}]}])  # fmt: skip
        self.assertEqual(dup.status_code, 400)
        self.assertEqual(self.put(self.wali, [{"student": self.ani.pk, "sick": -1}]).status_code, 400)
        PrintTemplate.objects.create(
            school=self.school, document_type="rapor_semester", options={"note_max_length": 10}
        )
        long = self.put(self.wali, [{"student": self.ani.pk, "homeroom_note": "x" * 11}])
        self.assertEqual(long.status_code, 400)
        self.assertIn("10 karakter", str(long.data))

    def test_access_and_lock(self):
        self.assertEqual(self.get(self.other_teacher)[0].status_code, 403)
        res, _ = self.get(self.leader)  # Kepala Sekolah: lihat saja
        self.assertEqual((res.status_code, res.data["can_edit"]), (200, False))
        self.assertEqual(self.put(self.leader, [{"student": self.ani.pk, "sick": 1}]).status_code, 403)
        ReportStatus.objects.create(
            school=self.school, class_group=self.group, term=self.term, state=ReportState.FINAL
        )
        res = self.put(self.wali, [{"student": self.ani.pk, "sick": 1}])
        self.assertEqual(res.status_code, 400)
        self.assertIn("final", str(res.data))
        self.client.force_authenticate(self.admin)
        res = self.client.put(reverse("rpt-grades"), {"class_group": self.group.pk, "records": [
            {"student": self.ani.pk, "curriculum": self.pai.pk, "score": 50}]}, format="json")  # fmt: skip
        self.assertEqual(res.status_code, 400)  # nilai ikut terkunci

    def test_pull_attendance_from_lms(self):
        assignment = TeachingAssignment.objects.create(
            teacher=self.guru, subject=self.pai.subject, classroom=self.classroom
        )

        def session(day, hour):
            return TeachingSession.objects.create(
                teaching_assignment=assignment, title="Sesi",
                starts_at=timezone.make_aware(datetime(2026, 2, day, hour)),
            )  # fmt: skip

        for day, hour, status in [(2, 7, "S"), (2, 9, "S"), (3, 7, "A"), (4, 7, "H"), (4, 9, "I")]:
            Attendance.objects.create(session=session(day, hour), student=self.ani_user, status=status)
        old = timezone.make_aware(datetime(2025, 11, 3, 7))  # semester ganjil: tidak dihitung
        Attendance.objects.create(
            session=TeachingSession.objects.create(teaching_assignment=assignment, title="Lama", starts_at=old),
            student=self.ani_user, status="A",
        )  # fmt: skip
        self.client.force_authenticate(self.wali)
        res = self.client.post(
            reverse("rpt-homeroom-attendance"), {"class_group": self.group.pk}, format="json"
        )
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual((res.data["updated"], res.data["without_account"]), (1, 1))
        record = SemesterRecord.objects.get(student=self.ani)
        self.assertEqual(
            (record.sick, record.permit, record.absent, record.attendance_source), (1, 0, 1, "lms")
        )
        # diubah wali kelas -> tidak ditimpa tarikan berikutnya, kecuali diminta reset
        self.put(self.wali, [{"student": self.ani.pk, "sick": 3}])
        res = self.client.post(
            reverse("rpt-homeroom-attendance"), {"class_group": self.group.pk}, format="json"
        )
        self.assertEqual(res.data["kept_manual"], 1)
        self.assertEqual(SemesterRecord.objects.get(student=self.ani).sick, 3)
        self.client.post(reverse("rpt-homeroom-attendance"), {"class_group": self.group.pk, "reset": [self.ani.pk]},
                         format="json")  # fmt: skip
        self.assertEqual(SemesterRecord.objects.get(student=self.ani).sick, 1)
