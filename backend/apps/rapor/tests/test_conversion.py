"""Dua versi nilai rapor: Nilai Murni & Nilai Rapor Resmi (RPT-I01..I05)."""

import io

from django.test import SimpleTestCase
from django.urls import reverse
from openpyxl import load_workbook
from rest_framework.exceptions import ValidationError
from rest_framework.test import APITestCase

from apps.accounts.models import Role
from apps.monitoring.models import LeadershipAccess

from .. import analysis, conversion, grades, services
from ..models import (
    AuditLog,
    ClassMember,
    ConversionRule,
    OfficialSource,
    PklGrade,
    PklObjective,
    PklPlacement,
    ReportGrade,
    ReportState,
    ReportStatus,
    Student,
)
from .helpers import RaporFixture, make_user

MIN_75 = [{"kind": "min_threshold", "params": {"threshold": 75, "replacement": 75}}]
SCALE_70 = [{"kind": "scale", "params": {"from_min": 0, "from_max": 100, "to_min": 70, "to_max": 100}}]
JANUARY = "2026-01-01"  # sebelum akhir semester Genap 2025/2026 di fixture


class StepTests(SimpleTestCase):
    def apply(self, steps, score):
        return conversion.apply_steps(score, conversion.clean_steps(steps))

    def test_minimum_threshold(self):
        self.assertEqual(self.apply(MIN_75, 46), 75)
        self.assertEqual(self.apply(MIN_75, 83), 83)
        self.assertEqual(self.apply(MIN_75, 74), 75)
        self.assertEqual(self.apply(MIN_75, 75), 75)
        self.assertIsNone(self.apply(MIN_75, None))

    def test_linear_scale(self):
        self.assertEqual(self.apply(SCALE_70, 50), 85)
        self.assertEqual(self.apply(SCALE_70, 0), 70)
        self.assertEqual(self.apply(SCALE_70, 100), 100)
        self.assertEqual(self.apply(SCALE_70, 45), 84)  # 83,5 -> 84 (setengah ke atas)
        partial = [{"kind": "scale", "params": {"from_min": 40, "from_max": 74, "to_min": 75, "to_max": 79}}]
        self.assertEqual(self.apply(partial, 20), 75)  # di bawah rentang = batas bawah

    def test_rounding_and_chain(self):
        up5 = [{"kind": "round", "params": {"mode": "up", "step": 5}}]
        self.assertEqual(self.apply(up5, 81), 85)
        self.assertEqual(self.apply(up5, 85), 85)
        self.assertEqual(self.apply([{"kind": "round", "params": {"mode": "nearest", "step": 10}}], 85), 90)
        chain = SCALE_70 + up5  # skala lalu pembulatan
        self.assertEqual(self.apply(chain, 51), 90)  # 85,3 -> 90
        self.assertEqual(self.apply([{"kind": "same"}], 46), 46)

    def test_invalid_steps(self):
        with self.assertRaises(ValidationError):
            conversion.clean_steps([])
        with self.assertRaises(ValidationError):
            conversion.clean_steps(
                [{"kind": "min_threshold", "params": {"threshold": 120, "replacement": 75}}]
            )
        with self.assertRaises(ValidationError):
            conversion.clean_steps([{"kind": "scale", "params": {"from_min": 80, "from_max": 50, "to_min": 0,
                                                                  "to_max": 100}}])  # fmt: skip
        with self.assertRaises(ValidationError):
            conversion.clean_steps([{"kind": "entah"}])


class ConversionTests(RaporFixture, APITestCase):
    def setUp(self):
        self.make_base()
        services.create_starters(self.school)  # predikat 80-100 / 50-79 / 0-49
        self.waka = make_user("waka", Role.TEACHER)
        LeadershipAccess.objects.create(school=self.school, user=self.waka, position="waka_kurikulum")
        self.mtk = self.make_curriculum("MTK", "Matematika", teacher=self.guru)
        self.pai = self.make_curriculum("PAI", "Pendidikan Agama", order=1)
        self.ani_user = make_user("ani", Role.STUDENT)
        self.ani = self.member("Ani", 1, user=self.ani_user)
        self.budi = self.member("Budi", 2)
        self.grade(self.ani, self.mtk, 46)
        self.grade(self.ani, self.pai, 83)
        self.grade(self.budi, self.mtk, 50)

    def member(self, name, number, user=None):
        student = Student.objects.create(school=self.school, full_name=name, user=user)
        ClassMember.objects.create(school=self.school, class_group=self.group, student=student, number=number)
        return student

    def grade(self, student, curriculum, score):
        return ReportGrade.objects.create(school=self.school, student=student, curriculum=curriculum,
                                          term=self.term, class_group=self.group, score=score)  # fmt: skip

    def get(self, student, curriculum):
        return ReportGrade.objects.get(student=student, curriculum=curriculum, term=self.term)

    def save_rule(self, user, steps, scope="school", effective_from=JANUARY, **target):
        self.client.force_authenticate(user)
        return self.client.put(reverse("rpt-conversion-rules"),
                               {"scope": scope, "effective_from": effective_from, "steps": steps, **target},
                               format="json")  # fmt: skip

    # --- aturan & perhitungan ---

    def test_default_rule_is_same(self):
        self.assertFalse(ConversionRule.objects.exists())
        self.assertEqual(self.get(self.ani, self.mtk).official_score, 46)
        self.assertEqual(self.get(self.ani, self.mtk).official_source, OfficialSource.RULE)

    def test_minimum_rule_recomputes_without_touching_pure_scores(self):
        res = self.save_rule(self.waka, MIN_75)
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual(res.data["recompute"]["updated"], 2)  # 46 & 50 naik; 83 tetap
        ani_mtk, ani_pai = self.get(self.ani, self.mtk), self.get(self.ani, self.pai)
        self.assertEqual((ani_mtk.score, ani_mtk.official_score), (46, 75))
        self.assertEqual((ani_pai.score, ani_pai.official_score), (83, 83))
        log = AuditLog.objects.get(action="aturan_konversi")
        self.assertEqual(log.user, self.waka)
        self.assertIsNone(log.old_value)
        self.assertEqual(log.new_value, MIN_75)
        self.assertIn("Jika murni < 75 maka resmi = 75", log.note)

    def test_scale_rule(self):
        self.save_rule(self.admin, SCALE_70)
        self.assertEqual(self.get(self.budi, self.mtk).official_score, 85)
        self.assertEqual(self.get(self.budi, self.mtk).score, 50)

    def test_rule_permissions_and_preview(self):
        self.assertEqual(self.save_rule(self.guru, MIN_75).status_code, 403)
        self.assertEqual(self.save_rule(self.wali, MIN_75).status_code, 403)
        self.client.force_authenticate(self.guru)
        res = self.client.post(reverse("rpt-conversion-rules-preview"), {"steps": SCALE_70, "samples": [45, 50]},
                               format="json")  # fmt: skip
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual(res.data["rows"], [{"pure": 45, "official": 84}, {"pure": 50, "official": 85}])
        self.assertFalse(ConversionRule.objects.exists())  # pratinjau tidak menyimpan
        self.assertEqual(self.client.get(reverse("rpt-conversion-rules")).status_code, 200)
        bad = self.save_rule(self.waka, [{"kind": "min_threshold", "params": {"threshold": 75}}])
        self.assertEqual(bad.status_code, 400)
        self.assertIn("Nilai pengganti", str(bad.data))

    def test_most_specific_scope_and_effective_date(self):
        self.save_rule(self.waka, MIN_75)  # sekolah
        self.save_rule(self.waka, SCALE_70, scope="subject", subject=self.mtk.subject_id)
        self.assertEqual(self.get(self.ani, self.mtk).official_score, 84)  # mapel menang: skala 46 -> 83,8
        self.assertEqual(self.get(self.ani, self.pai).official_score, 83)  # aturan sekolah
        self.save_rule(self.waka, [{"kind": "same"}], scope="program", program=self.program.id)
        self.assertEqual(self.get(self.ani, self.pai).official_score, 83)
        self.assertEqual(self.get(self.ani, self.mtk).official_score, 84)  # mapel tetap lebih khusus
        # aturan yang berlaku sesudah semester berakhir tidak dipakai untuk semester ini
        self.save_rule(self.waka, [{"kind": "same"}], scope="subject", subject=self.mtk.subject_id,
                       effective_from="2026-08-01")  # fmt: skip
        self.assertEqual(self.get(self.ani, self.mtk).official_score, 84)
        self.save_rule(self.waka, MIN_75, scope="grade", grade="X")
        self.assertEqual(self.get(self.budi, self.mtk).official_score, 85)  # mapel tetap menang atas tingkat

    def test_rule_chain_edit_and_delete(self):
        self.save_rule(self.waka, SCALE_70 + [{"kind": "round", "params": {"mode": "up", "step": 5}}])
        self.assertEqual(self.get(self.ani, self.mtk).official_score, 85)  # 83,8 -> 85
        self.client.force_authenticate(self.waka)
        listed = self.client.get(reverse("rpt-conversion-rules")).data["rule_sets"]
        self.assertEqual(len(listed), 1)
        self.assertEqual(len(listed[0]["steps"]), 2)
        res = self.client.post(reverse("rpt-conversion-rules-delete"),
                               {"scope": "school", "effective_from": JANUARY}, format="json")  # fmt: skip
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual(self.get(self.ani, self.mtk).official_score, 46)
        self.assertEqual(AuditLog.objects.filter(action="aturan_konversi").count(), 2)

    def test_pure_change_recomputes_official(self):
        self.save_rule(self.waka, MIN_75)
        self.client.force_authenticate(self.guru)
        res = self.client.put(reverse("rpt-grades"), {"class_group": self.group.id, "term": self.term.id,
                              "records": [{"student": self.ani.id, "curriculum": self.mtk.id, "score": 90}]},
                              format="json")  # fmt: skip
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual(
            (self.get(self.ani, self.mtk).score, self.get(self.ani, self.mtk).official_score), (90, 90)
        )
        res = self.client.put(reverse("rpt-grades"), {"class_group": self.group.id, "term": self.term.id,
                              "records": [{"student": self.ani.id, "curriculum": self.mtk.id, "score": 30}]},
                              format="json")  # fmt: skip
        self.assertEqual(self.get(self.ani, self.mtk).official_score, 75)

    # --- nilai resmi manual ---

    def override(self, user, value, reason="Keputusan rapat dewan guru", **extra):
        self.client.force_authenticate(user)
        return self.client.post(reverse("rpt-official-grades"),
                                {"class_group": self.group.id, "term": self.term.id, "student": self.ani.id,
                                 "curriculum": self.mtk.id, "official_score": value, "reason": reason, **extra},
                                format="json")  # fmt: skip

    def test_manual_override_kept_after_rule_change_and_logged(self):
        self.assertEqual(self.override(self.guru, 78).status_code, 403)
        self.assertEqual(self.override(self.wali, 78).status_code, 403)
        self.assertEqual(self.override(self.waka, 78, reason="  ").status_code, 400)  # alasan wajib
        res = self.override(self.waka, 78)
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual(res.data["official_source"], "manual")
        self.save_rule(self.waka, SCALE_70)  # aturan berubah: nilai manual tetap
        grade = self.get(self.ani, self.mtk)
        self.assertEqual((grade.score, grade.official_score, grade.official_source), (46, 78, "manual"))
        self.assertFalse(grade.official_stale)
        log = AuditLog.objects.get(action="nilai_resmi_manual")
        self.assertEqual((log.old_value["official_score"], log.new_value["official_score"]), (46, 78))
        self.assertIn("Keputusan rapat dewan guru", log.note)
        self.assertEqual(log.user, self.waka)
        # nilai murni berubah sesudahnya: nilai resmi tetap, ditandai perlu ditinjau
        grade.score = 60
        grade.save()
        grade.refresh_from_db()
        self.assertEqual(grade.official_score, 78)
        self.assertTrue(grade.official_stale)
        # kembali ke aturan
        res = self.override(self.waka, None, clear=True)
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual(
            (res.data["official_score"], res.data["official_source"]), (88, "rule")
        )  # skala: 70 + 60% x 30
        self.assertEqual(AuditLog.objects.filter(action="nilai_resmi_manual").count(), 2)

    def test_locked_report_not_recomputed_until_unlocked(self):
        status = ReportStatus.objects.create(school=self.school, class_group=self.group, term=self.term,
                                             state=ReportState.FINAL)  # fmt: skip
        res = self.save_rule(self.waka, MIN_75)
        self.assertEqual(res.data["recompute"]["locked"], 2)
        self.assertEqual(self.get(self.ani, self.mtk).official_score, 46)
        self.assertEqual(self.override(self.waka, 80).status_code, 400)  # rombel Final terkunci
        self.client.force_authenticate(self.admin)
        res = self.client.post(reverse("rpt-report-status"), {"class_group": self.group.id, "term": self.term.id,
                               "action": "unlock", "note": "Perbaikan nilai resmi"}, format="json")  # fmt: skip
        self.assertEqual(res.status_code, 200, res.data)
        status.refresh_from_db()
        self.assertEqual(status.state, ReportState.DRAFT)
        self.assertEqual(self.get(self.ani, self.mtk).official_score, 75)

    # --- tampilan & dokumen ---

    def test_leger_both_versions_and_exports(self):
        self.save_rule(self.waka, MIN_75)
        self.client.force_authenticate(self.wali)
        data = self.client.get(
            reverse("rpt-leger"), {"class_group": self.group.id, "term": self.term.id}
        ).data
        ani = next(s for s in data["students"] if s["id"] == self.ani.id)
        cell = ani["cells"][str(self.mtk.id)]
        self.assertEqual((cell["pure_score"], cell["official_score"], cell["score"]), (46, 75, 75))
        self.assertEqual((ani["pure_average"], ani["official_average"]), (64.5, 79))
        pure = self.client.get(reverse("rpt-leger"), {"class_group": self.group.id, "term": self.term.id,
                                                     "versi": "murni"}).data  # fmt: skip
        self.assertEqual(next(s for s in pure["students"] if s["id"] == self.ani.id)["cells"][str(self.mtk.id)]
                         ["score"], 46)  # fmt: skip
        # ekspor e-Rapor/Dapodik = nilai resmi
        res = self.client.get(
            reverse("rpt-leger-export"), {"class_group": self.group.id, "term": self.term.id}
        )
        sheet = load_workbook(io.BytesIO(res.content)).active
        self.assertEqual(sheet["A1"].value, "LEGER RAPOR")
        self.assertEqual(sheet.cell(11, 3).value, 75)  # sel nilai MTK Ani
        res = self.client.get(reverse("rpt-leger-export"), {"class_group": self.group.id, "term": self.term.id,
                                                           "versi": "murni"})  # fmt: skip
        sheet = load_workbook(io.BytesIO(res.content)).active
        self.assertIn("INTERNAL", sheet["A1"].value)
        self.assertEqual(sheet.cell(11, 3).value, 46)
        bad = self.client.get(reverse("rpt-leger"), {"class_group": self.group.id, "versi": "dinas"})
        self.assertEqual(bad.status_code, 400)

    def test_predicate_and_description_per_version(self):
        self.save_rule(self.waka, MIN_75)
        students, _ = grades.sheet(self.group, self.term, [self.mtk], "resmi")
        cell = next(s for s in students if s["id"] == self.ani.id)["cells"][str(self.mtk.id)]
        self.assertEqual((cell["score"], cell["predicate"]), (75, "Baik"))
        students, _ = grades.sheet(self.group, self.term, [self.mtk])
        cell = next(s for s in students if s["id"] == self.ani.id)["cells"][str(self.mtk.id)]
        self.assertEqual((cell["score"], cell["predicate"]), (46, "Perlu Bimbingan"))

    def report_print(self, user, **params):
        self.client.force_authenticate(user)
        return self.client.get(reverse("rpt-report-print"),
                               {"class_group": self.group.id, "term": self.term.id, **params})  # fmt: skip

    def test_print_versions_watermark_flag_and_qr(self):
        self.save_rule(self.waka, MIN_75)
        ReportStatus.objects.create(school=self.school, class_group=self.group, term=self.term,
                                    state=ReportState.FINAL)  # fmt: skip
        official = self.report_print(self.wali).data
        self.assertEqual(official["version"], "resmi")
        ani = next(s for s in official["students"] if s["id"] == self.ani.id)
        self.assertEqual(ani["groups"][0]["subjects"][0]["score"], 75)
        self.assertIn("verification", ani)  # Final + resmi = ber-QR
        pure = self.report_print(self.wali, versi="murni").data
        self.assertEqual(pure["version"], "murni")  # halaman cetak memasang watermark internal
        ani = next(s for s in pure["students"] if s["id"] == self.ani.id)
        self.assertEqual(ani["groups"][0]["subjects"][0]["score"], 46)
        self.assertNotIn("verification", ani)  # internal: tanpa QR
        from ..models import DocumentIssue

        self.assertEqual(DocumentIssue.objects.count(), 2)  # hanya dari cetak resmi (2 siswa)

    def test_identity_rule_keeps_existing_document_codes(self):
        """Tanpa aturan (sama), cetak resmi identik dengan sebelumnya: kode verifikasi lama tidak diterbitkan ulang."""
        ReportStatus.objects.create(school=self.school, class_group=self.group, term=self.term,
                                    state=ReportState.FINAL)  # fmt: skip
        first = self.report_print(self.wali).data["students"][0]["verification"]["code"]
        again = self.report_print(self.wali).data["students"][0]["verification"]["code"]
        self.assertEqual(first, again)

    def test_student_sees_only_official(self):
        self.save_rule(self.waka, MIN_75)
        ReportStatus.objects.create(school=self.school, class_group=self.group, term=self.term,
                                    state=ReportState.FINAL, released_at="2026-06-20T08:00:00Z")  # fmt: skip
        self.client.force_authenticate(self.ani_user)
        res = self.client.get(reverse("rpt-my-report-print"),
                              {"class_group": self.group.id, "term": self.term.id, "versi": "murni"})  # fmt: skip
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual(res.data["version"], "resmi")
        self.assertEqual(res.data["students"][0]["groups"][0]["subjects"][0]["score"], 75)
        self.assertEqual(self.client.get(reverse("rpt-conversion-rules")).status_code, 403)

    def test_analysis_uses_pure_scores(self):
        self.save_rule(self.waka, MIN_75)
        data = analysis.build(self.group, self.term, grades.curricula_for(self.group, self.term))
        mtk = next(s for s in data["subjects"] if s["id"] == self.mtk.id)
        self.assertEqual(mtk["lowest"], 46)

    def test_pkl_print_official_version(self):
        self.save_rule(self.waka, MIN_75)
        objective = PklObjective.objects.create(school=self.school, program=self.program, order=1,
                                                statement="Menerapkan K3")  # fmt: skip
        placement = PklPlacement.objects.create(school=self.school, student=self.ani, term=self.term,
                                                class_group=self.group, place="PT Contoh")  # fmt: skip
        PklGrade.objects.create(school=self.school, placement=placement, objective=objective, score=60)
        self.client.force_authenticate(self.wali)
        params = {"class_group": self.group.id, "term": self.term.id, "student": self.ani.id}
        official = self.client.get(reverse("rpt-pkl-print"), params).data
        pure = self.client.get(reverse("rpt-pkl-print"), {**params, "versi": "murni"}).data
        self.assertEqual(official["students"][0]["objectives"][0]["score"], 75)
        self.assertEqual(pure["students"][0]["objectives"][0]["score"], 60)
        self.assertEqual(pure["version"], "murni")

    def test_tabulation_transcript_both_versions(self):
        from .. import graduation

        self.save_rule(self.waka, MIN_75)
        official, pure = graduation.tabulation(self.group), graduation.tabulation(self.group, "murni")

        def mtk_semester(data):
            row = next(s for s in data["students"] if s["id"] == self.ani.id)
            item = next(i for i in row["transcript"]["subjects"] if i["subject_id"] == self.mtk.subject_id)
            return item["semesters"]["2"]

        self.assertEqual((official["version"], mtk_semester(official)), ("resmi", 75))
        self.assertEqual((pure["version"], mtk_semester(pure)), ("murni", 46))

    def test_learning_result_print_versions(self):
        self.save_rule(self.waka, MIN_75)
        self.client.force_authenticate(self.wali)
        params = {"class_group": self.group.id, "kind": "hasil-belajar", "student": self.ani.id}
        official = self.client.get(reverse("rpt-graduation-print"), params).data
        pure = self.client.get(reverse("rpt-graduation-print"), {**params, "versi": "murni"}).data
        score = lambda data: data["students"][0]["scores"][str(self.mtk.subject_id)]["semesters"][
            "2"
        ]  # noqa: E731
        self.assertEqual((score(official), score(pure)), (75, 46))
        self.assertIn("verification", official["students"][0])
        self.assertNotIn("verification", pure["students"][0])
        self.assertEqual(pure["version"], "murni")
