"""Panitia ujian (committee.py): admin memilih guru panitia; guru panitia memakai menu panitia untuk
SEMUA asesmen sekolah, guru biasa tidak."""

from django.urls import reverse

from apps.assessments.test_proctoring import ProctoringBase

from .models import ExamCommittee

COMMITTEE = "/api/exam-committee/"


class ExamCommitteeTests(ProctoringBase):
    """`self.assessment` milik Siti; Budi (other_teacher) tidak mengajarnya."""

    def make_budi_committee(self):
        self.client.force_authenticate(self.admin)
        response = self.client.post(COMMITTEE, {"user": self.other_teacher.id, "note": "Sekretaris"})
        self.assertEqual(response.status_code, 201, response.data)
        self.client.force_authenticate(self.other_teacher)

    def test_admin_manages_members(self):
        self.make_budi_committee()
        self.client.force_authenticate(self.admin)
        members = self.client.get(COMMITTEE).data
        self.assertEqual([(m["full_name"], m["note"]) for m in members], [("budi", "Sekretaris")])
        # Bukan guru / sudah terdaftar = ditolak.
        self.assertEqual(self.client.post(COMMITTEE, {"user": self.ani.id}).status_code, 400)
        self.assertEqual(self.client.post(COMMITTEE, {"user": self.other_teacher.id}).status_code, 400)
        # Guru (panitia sekalipun) tidak boleh mengubah daftar panitia.
        self.client.force_authenticate(self.other_teacher)
        self.assertEqual(self.client.get(COMMITTEE).status_code, 403)
        self.assertEqual(self.client.post(COMMITTEE, {"user": self.teacher.id}).status_code, 403)
        # Hapus = tidak lagi panitia.
        self.client.force_authenticate(self.admin)
        self.assertEqual(self.client.delete(f"{COMMITTEE}{members[0]['id']}/").status_code, 204)
        self.assertFalse(ExamCommittee.objects.exists())

    def test_access_endpoint(self):
        for user, allowed in ((self.admin, True), (self.teacher, False)):
            self.client.force_authenticate(user)
            self.assertEqual(self.client.get(f"{COMMITTEE}access/").data["allowed"], allowed)
        self.make_budi_committee()
        self.assertTrue(self.client.get(f"{COMMITTEE}access/").data["allowed"])

    def test_regular_teacher_forbidden(self):
        self.client.force_authenticate(self.other_teacher)
        data = {"assessments": [self.assessment.id], "duration_minutes": 30}
        self.assertEqual(
            self.client.post(reverse("assessment-schedule"), data, format="json").status_code, 403
        )
        self.assertEqual(self.client.get("/api/assessments/question-collection/").status_code, 403)
        listed = self.client.get(reverse("assessment-list"), {"committee": 1}).data["results"]
        self.assertEqual(listed, [])  # guru biasa: tetap hanya asesmen tim-nya

    def test_committee_teacher_uses_committee_menus_for_all_assessments(self):
        self.make_budi_committee()
        listed = self.client.get(reverse("assessment-list"), {"committee": 1}).data["results"]
        self.assertEqual([a["id"] for a in listed], [self.assessment.id])
        self.assertEqual(self.client.get(reverse("assessment-list")).data["results"], [])  # tanpa ?committee

        data = {"assessments": [self.assessment.id], "duration_minutes": 30}
        self.assertEqual(
            self.client.post(reverse("assessment-schedule"), data, format="json").status_code, 200
        )
        self.assessment.refresh_from_db()
        self.assertEqual(self.assessment.duration_minutes, 30)
        self.assertEqual(self.assessment.scheduled_by, self.other_teacher)

        settings = {"assessments": [self.assessment.id], "settings": {"shuffle_questions": True}}
        response = self.client.post(reverse("assessment-bulk-settings"), settings, format="json")
        self.assertEqual(response.status_code, 200, response.data)
        publish = {"assessments": [self.assessment.id], "publish": False}
        self.assertEqual(
            self.client.post(reverse("assessment-publish"), publish, format="json").status_code, 200
        )
        self.assertEqual(self.client.get("/api/assessments/question-collection/").status_code, 200)
        self.assertEqual(self.client.get("/api/assessments/participation/").status_code, 200)
        self.assertEqual(self.client.get("/api/assessments/schedule/import-template/").status_code, 200)
        # Pengawasan: semua asesmen sekolah.
        self.assessment.is_published = True
        self.assessment.save()
        proctoring = self.client.get(reverse("assessment-proctoring")).data
        self.assertEqual([a["id"] for a in proctoring], [self.assessment.id])
        self.assertEqual(self.client.get(self.url("monitor")).status_code, 200)

    def test_committee_membership_is_per_school(self):
        from apps.schools.models import School

        other = School.objects.create(code="mts", name="MTs", level="mts")
        ExamCommittee.objects.create(school=other, user=self.other_teacher)
        self.client.force_authenticate(self.other_teacher)
        self.assertFalse(self.client.get(f"{COMMITTEE}access/").data["allowed"])
