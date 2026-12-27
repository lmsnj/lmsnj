from django.test import TestCase

"""Kelulusan, Leger Tabulasi, Transkrip & SKL (Tahap 3 langkah 3b: RPT-D05, F02..F04)."""

import io
import os
from datetime import date
from pathlib import Path
from unittest import skipUnless

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import SimpleTestCase
from django.urls import reverse
from openpyxl import load_workbook
from rest_framework.test import APITestCase

from apps.academics.models import Subject

from .. import graduation, services
from ..models import (
    AcademicTerm,
    ClassGroup,
    ClassMember,
    Curriculum,
    DocumentIssue,
    Extracurricular,
    Graduation,
    GraduationStatus,
    ReportGrade,
    SchoolProfile,
    SemesterRecord,
    Signatory,
    Student,
    StudentExtra,
)
from .helpers import RaporFixture

SAMPLE_DIR = os.environ.get("RAPOR_SAMPLE_DIR", "")
XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


class PureTests(SimpleTestCase):
    def test_format_number(self):
        self.assertEqual(
            graduation.format_number("NJ-H/18/{urut}/A.IX/{bulan}.{tahun}", 54, date(2026, 5, 4)),
            "NJ-H/18/054/A.IX/05.2026",
        )
        self.assertEqual(graduation.format_number("{urut}/SKL/{bulan_romawi}/{tahun}", 7, date(2026, 9, 1)),
                         "007/SKL/IX/2026")  # fmt: skip

    def test_decimal_text_and_years(self):
        self.assertEqual(graduation.decimal_text(85.833333), "85,83")
        self.assertEqual(graduation.decimal_text(80.125), "80,13")  # setengah ke atas
        self.assertEqual(graduation.decimal_text(None), "")
        self.assertEqual(graduation.year_of_semester(2025, 1), "2025/2026")
        self.assertEqual(graduation.year_of_semester(2025, 4), "2026/2027")
        self.assertEqual(graduation.year_of_semester(2025, 6), "2027/2028")


class GraduationTests(RaporFixture, APITestCase):
    def setUp(self):
        self.make_base()  # X-RPL 2025/2026 + semester Genap aktif
        services.create_starters(self.school)
        SchoolProfile.objects.create(
            school=self.school, name="SMK Contoh", npsn="20500000", signing_city="Kota A"
        )
        Signatory.objects.create(school=self.school, position="Kepala Sekolah", name="Pak Kepala",
                                 id_label="NIUP", id_number="123", starts_on=date(2020, 1, 1))  # fmt: skip
        # Tiga tahun ajaran: X (2025/2026), XI (2026/2027), XII (2027/2028)
        self.groups = {"X": self.group}
        for grade, year in (("XI", "2026/2027"), ("XII", "2027/2028")):
            self.groups[grade] = ClassGroup.objects.create(
                school=self.school, academic_year=year, name=f"{grade}-RPL", grade=grade, phase="F",
                program=self.program, homeroom_teacher=self.wali,
            )  # fmt: skip
        self.xii = self.groups["XII"]
        self.terms = {}
        for year in ("2025/2026", "2026/2027", "2027/2028"):
            for semester in (1, 2):
                self.terms[(year, semester)], _ = AcademicTerm.objects.get_or_create(
                    school=self.school, academic_year=year, semester=semester
                )
        self.ani = Student.objects.create(school=self.school, full_name="Ani", nisn="0000000001",
                                          birth_place="Probolinggo", birth_date=date(2009, 3, 8))  # fmt: skip
        self.budi = Student.objects.create(school=self.school, full_name="Budi")
        for group in self.groups.values():
            for number, student in enumerate([self.ani, self.budi], 1):
                ClassMember.objects.create(
                    school=self.school, class_group=group, student=student, number=number
                )
        # PAI diajarkan 6 semester, Sejarah hanya semester 1 (kelompok Umum); Informatika semester 1-2 (Kejuruan)
        self.pai = self.subject_in("PAI", "Pendidikan Agama", self.general, range(1, 7))
        self.history = self.subject_in("SEJ", "Sejarah", self.general, [1], order=2)
        self.info = self.subject_in("INF", "Informatika", self.vocational, [1, 2])
        for number, score in enumerate([85, 86, 86, 86, 86, 86], 1):
            self.grade(self.ani, self.pai, number, score)
        self.grade(self.ani, self.info, 1, 80)
        self.grade(self.budi, self.pai, 1, 70)
        self.client.force_authenticate(self.admin)

    def subject_in(self, code, name, group, semesters, order=1):
        subject = Subject.objects.create(school=self.school, code=code, name=name)
        for number in semesters:
            Curriculum.objects.create(school=self.school, program=self.program, semester_number=number,
                                      subject=subject, subject_group=group, leger_code=code, order=order,
                                      academic_year=graduation.year_of_semester(2025, number))  # fmt: skip
        return subject

    def grade(self, student, subject, number, score):
        grade_name = ["X", "XI", "XII"][(number - 1) // 2]
        group = self.groups[grade_name]
        term = self.terms[(group.academic_year, 2 - number % 2)]
        curriculum = Curriculum.objects.get(program=self.program, subject=subject, semester_number=number)
        return ReportGrade.objects.create(school=self.school, student=student, curriculum=curriculum, term=term,
                                          class_group=group, score=score)  # fmt: skip

    def sheet(self, user=None, group=None):
        self.client.force_authenticate(user or self.admin)
        res = self.client.get(reverse("rpt-graduation"), {"class_group": (group or self.xii).pk})
        self.assertEqual(res.status_code, 200, res.data)
        return res.data, {s["full_name"]: s for s in res.data["students"]}

    def put(self, records, user=None, group=None):
        self.client.force_authenticate(user or self.admin)
        return self.client.put(reverse("rpt-graduation"),
                               {"class_group": (group or self.xii).pk, "records": records}, format="json")  # fmt: skip

    def test_final_scores_and_averages(self):
        data, rows = self.sheet()
        self.assertEqual(data["semesters"], 6)
        self.assertEqual(
            [s["name"] for s in data["subjects"]], ["Pendidikan Agama", "Sejarah", "Informatika"]
        )
        ani = {i["subject_id"]: i for i in rows["Ani"]["transcript"]["subjects"]}
        # RPT-F04: rata-rata semester berisi nilai, 2 desimal berkoma
        self.assertEqual(ani[self.pai.id]["final_text"], "85,83")
        self.assertEqual(ani[self.pai.id]["final_round"], 86)
        # Informatika hanya dinilai semester 1 (semester 2 kosong tidak dihitung)
        self.assertEqual(ani[self.info.id]["final"], 80)
        self.assertIsNone(ani[self.info.id]["semesters"]["2"])
        self.assertIsNone(ani[self.history.id]["final"])
        # rata-rata = rata-rata nilai akhir tiap mapel (rumus LEGER NILAI)
        self.assertAlmostEqual(rows["Ani"]["transcript"]["average"], (85.8333333 + 80) / 2, places=5)
        self.assertEqual(rows["Ani"]["transcript"]["missing"], 1)
        self.assertEqual(rows["Ani"]["entry_year"], 2025)
        self.assertTrue(data["can_edit_all"])

    def test_repeated_semester_uses_latest_term(self):
        curriculum = Curriculum.objects.get(program=self.program, subject=self.info, semester_number=1)
        ReportGrade.objects.create(school=self.school, student=self.budi, curriculum=curriculum,
                                   term=self.terms[("2025/2026", 1)], class_group=self.group, score=40)  # fmt: skip
        ReportGrade.objects.create(school=self.school, student=self.budi, curriculum=curriculum,
                                   term=self.terms[("2026/2027", 1)], class_group=self.groups["XI"], score=75)  # fmt: skip
        _, rows = self.sheet()
        budi = {i["subject_id"]: i for i in rows["Budi"]["transcript"]["subjects"]}
        self.assertEqual(budi[self.info.id]["semesters"]["1"], 75)

    def test_save_and_permissions(self):
        res = self.put([{"student": self.ani.pk, "status": "lulus", "graduation_date": "2028-05-04",
                         "issued_on": "4 Mei 2028", "certificate_number": "DN-01/1"}])  # fmt: skip
        self.assertEqual(res.status_code, 200, res.data)
        record = Graduation.objects.get(student=self.ani)
        self.assertEqual(
            (record.status, record.issued_on, record.class_group), ("lulus", date(2028, 5, 4), self.xii)
        )
        # wali kelas: status boleh, nomor tidak
        self.assertEqual(
            self.put([{"student": self.budi.pk, "status": "tidak_lulus"}], self.wali).status_code, 200
        )
        res = self.put([{"student": self.budi.pk, "certificate_number": "X"}], self.wali)
        self.assertEqual(res.status_code, 400)
        self.assertIn("Waka Kurikulum", str(res.data))
        # nomor yang sama tidak boleh dipakai dua siswa
        res = self.put([{"student": self.budi.pk, "certificate_number": "DN-01/1"}])
        self.assertEqual(res.status_code, 400)
        self.assertIn("sudah dipakai Ani", str(res.data))
        # guru lain tidak bisa membuka
        self.client.force_authenticate(self.other_teacher)
        self.assertEqual(
            self.client.get(reverse("rpt-graduation"), {"class_group": self.xii.pk}).status_code, 403
        )
        # rombel bukan tingkat akhir: baca boleh, simpan ditolak
        data, _ = self.sheet(group=self.group)
        self.assertFalse(data["can_edit_status"])
        self.assertEqual(
            self.put([{"student": self.ani.pk, "status": "lulus"}], group=self.group).status_code, 400
        )

    def test_generate_numbers(self):
        self.client.force_authenticate(self.admin)
        res = self.client.put(
            reverse("rpt-print-template") + "?document_type=skl",
            {"paper_size": "F4", "margins": {"top": 10, "right": 10, "bottom": 10, "left": 10},
             "options": {"number_format": "NJ-H/18/{urut}/A.IX/{bulan}.{tahun}"}},
            format="json",
        )  # fmt: skip
        self.assertEqual(res.status_code, 200, res.data)
        bad = self.client.put(reverse("rpt-print-template") + "?document_type=skl",
                              {"paper_size": "A4", "margins": {"top": 1, "right": 1, "bottom": 1, "left": 1},
                               "options": {"number_format": "TANPA-URUT"}}, format="json")  # fmt: skip
        self.assertEqual(bad.status_code, 400)
        self.put([{"student": self.ani.pk, "issued_on": "2026-05-04"},
                  {"student": self.budi.pk, "issued_on": "2026-05-04", "letter_number": "LAMA"}])  # fmt: skip
        url = reverse("rpt-graduation-numbers")
        res = self.client.post(
            url, {"class_group": self.xii.pk, "field": "letter_number", "start": 54}, format="json"
        )
        self.assertEqual(res.data, {"changed": 1})
        numbers = dict(Graduation.objects.values_list("student__full_name", "letter_number"))
        self.assertEqual(numbers, {"Ani": "NJ-H/18/054/A.IX/05.2026", "Budi": "LAMA"})
        self.client.post(url, {"class_group": self.xii.pk, "field": "letter_number", "start": 54, "overwrite": True},
                         format="json")  # fmt: skip
        self.assertEqual(Graduation.objects.get(student=self.budi).letter_number, "NJ-H/18/055/A.IX/05.2026")
        self.client.force_authenticate(self.wali)
        self.assertEqual(
            self.client.post(url, {"class_group": self.xii.pk, "field": "letter_number", "start": 1},
                             format="json").status_code, 403,
        )  # fmt: skip

    def test_export_and_import_numbers(self):
        extra = Extracurricular.objects.create(school=self.school, name="Pramuka")
        StudentExtra.objects.create(school=self.school, student=self.ani, term=self.terms[("2025/2026", 1)],
                                    extracurricular=extra, score=90)  # fmt: skip
        SemesterRecord.objects.create(school=self.school, student=self.ani, term=self.terms[("2025/2026", 1)],
                                      class_group=self.group, sick=2)  # fmt: skip
        res = self.client.get(reverse("rpt-graduation-export"), {"class_group": self.xii.pk})
        self.assertEqual(res.status_code, 200)
        ws = load_workbook(io.BytesIO(res.content))["LEGER NILAI"]
        self.assertEqual(ws["A1"].value, "LEGER TABULASI NILAI")
        self.assertEqual([ws.cell(9, c).value for c in range(1, 6)],
                         ["NO", "NAMA LENGKAP", "NOMOR IJAZAH", "NOMOR SURAT", "UMUM"])  # fmt: skip
        self.assertEqual(ws["E10"].value, "Pendidikan Agama")
        self.assertEqual([ws.cell(11, c).value for c in range(5, 12)],
                         ["SMT 1", "SMT 2", "SMT 3", "SMT 4", "SMT 5", "SMT 6", "RATA2"])  # fmt: skip
        self.assertAlmostEqual(ws["K13"].value, 85.8333333, places=5)
        headers = {ws.cell(9, c).value: c for c in range(1, ws.max_column + 1) if ws.cell(9, c).value}
        self.assertEqual(ws.cell(13, headers["EKSTRAKURIKULER"]).value, "Pramuka")
        self.assertEqual(ws.cell(13, headers["NILAI"]).value, 90)
        self.assertEqual(ws.cell(13, headers["KETIDAKHADIRAN"]).value, 2)
        self.assertIn("E9:R9", {str(r) for r in ws.merged_cells.ranges})  # PAI 7 kolom + Sejarah 7 kolom

        def upload(rows, dry_run):
            ws["C6"] = "4 Mei 2028"
            for row, (certificate, letter) in rows.items():
                ws.cell(row, 3, certificate)
                ws.cell(row, 4, letter)
            buffer = io.BytesIO()
            ws.parent.save(buffer)
            return self.client.post(
                reverse("rpt-graduation-import"),
                {"class_group": self.xii.pk, "dry_run": "true" if dry_run else "false",
                 "file": SimpleUploadedFile("leger.xlsx", buffer.getvalue(), content_type=XLSX)},
                format="multipart",
            )  # fmt: skip

        res = upload({13: ("999", "NJ/SMK")}, True)
        self.assertEqual(res.status_code, 400)
        self.assertIn("baris contoh", str(res.data))
        res = upload({13: ("DN-1", "SKL-1"), 14: ("DN-2", "SKL-2")}, True)
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual((res.data["errors"], res.data["saved"]), ([], False))
        self.assertFalse(Graduation.objects.exists())
        res = upload({13: ("DN-1", "SKL-1"), 14: ("DN-2", "SKL-2")}, False)
        self.assertTrue(res.data["saved"], res.data)
        ani = Graduation.objects.get(student=self.ani)
        self.assertEqual((ani.certificate_number, ani.letter_number, ani.transcript_number, ani.graduation_date),
                         ("DN-1", "SKL-1", "SKL-1", date(2028, 5, 4)))  # fmt: skip

    def test_print_documents(self):
        self.put([{"student": self.ani.pk, "status": "lulus", "graduation_date": "2028-05-04",
                   "issued_on": "2028-05-06", "transcript_number": "TN-1", "letter_number": "SKL-1",
                   "certificate_number": "DN-1"}])  # fmt: skip
        url = reverse("rpt-graduation-print")
        res = self.client.get(url, {"class_group": self.xii.pk, "kind": "skl"})
        self.assertEqual(res.status_code, 200, res.data)
        ani, budi = res.data["students"]
        self.assertEqual(
            (ani["number"], ani["status"], ani["birth"]), ("SKL-1", "lulus", "Probolinggo, 8 Maret 2009")
        )
        self.assertIn("Kepala SMK Contoh, Nomor Pokok Sekolah Nasional 20500000", ani["texts"]["opening"])
        self.assertIn("2027/2028", ani["texts"]["criteria"])
        # kop surat: SKL bawaan dicetak, isi kop dari Kop Surat Monitoring ikut dikirim
        self.assertEqual(res.data["template"]["options"]["letterhead_mode"], "print")
        self.assertEqual(res.data["letterhead"]["school_name"], self.xii.school.name)
        self.assertEqual(ani["headmaster"]["id_text"], "NIUP. 123")
        self.assertEqual(ani["place_date"], "Kota A, 6 Mei 2028")
        self.assertEqual(ani["scores"][str(self.pai.id)]["final_text"], "85,83")
        self.assertEqual(res.data["class_group"]["label"], "XII Rekayasa (RPL)")
        self.assertTrue(budi["draft"])  # status belum ditetapkan = DRAF
        self.assertFalse(res.data["final"])
        # RPT-H10: SKL resmi diberi kode verifikasi (nomor SKL ikut tersimpan); DRAF tanpa kode
        self.assertNotIn("verification", budi)
        skl = DocumentIssue.objects.get(kind="skl", student=self.ani)
        self.assertEqual((skl.number, skl.signer_name, skl.period), ("SKL-1", "Pak Kepala", "2027/2028"))
        self.assertEqual(ani["verification"]["code"].replace("-", ""), skl.code)
        res = self.client.get(
            url, {"class_group": self.xii.pk, "kind": "transkrip-nilai", "student": self.ani.pk}
        )
        self.assertEqual(res.data["students"][0]["number"], "TN-1")
        self.assertEqual([g["name"] for g in res.data["groups"]], ["Umum", "Kejuruan"])
        res = self.client.get(url, {"class_group": self.xii.pk, "kind": "transkrip-rapor"})
        self.assertEqual(res.data["students"][0]["years"], ["2025/2026", "2026/2027", "2027/2028"])
        self.assertNotIn("verification", res.data["students"][0])  # Transkrip Rapor = rekap, tanpa kode
        self.assertEqual(res.data["students"][0]["texts"]["title"], "TRANSKRIP NILAI RAPOR SMK Contoh")
        # Transkrip Rapor boleh untuk rombel mana pun; Transkrip Nilai & SKL hanya tingkat akhir
        self.assertEqual(
            self.client.get(url, {"class_group": self.group.pk, "kind": "transkrip-rapor"}).status_code, 200
        )
        self.assertEqual(self.client.get(url, {"class_group": self.group.pk, "kind": "skl"}).status_code, 400)

    def test_class_groups_list(self):
        res = self.client.get(reverse("rpt-graduation-groups"))
        self.assertEqual(res.data["year"], "2027/2028")
        self.assertEqual([g["name"] for g in res.data["class_groups"]], ["XII-RPL"])
        self.assertTrue(res.data["class_groups"][0]["final_grade"])
        res = self.client.get(reverse("rpt-graduation-groups"), {"year": "2025/2026"})
        self.assertFalse(res.data["class_groups"][0]["final_grade"])
        self.assertEqual(GraduationStatus.PASSED, "lulus")


@skipUnless(
    SAMPLE_DIR and Path(SAMPLE_DIR).is_dir(), "RAPOR_SAMPLE_DIR tidak diisi (file contoh berisi data pribadi)"
)
class RealGraduationTests(RaporFixture, APITestCase):
    def test_real_leger_nilai_template_rejected(self):
        """LEGER NILAI di file contoh baru berisi satu baris contoh (999 / NJ/SMK) -> ditolak dengan pesan."""
        self.make_base()
        self.group.grade = "XII"
        self.group.save()
        Student.objects.create(school=self.school, full_name="Siswa Contoh")
        self.client.force_authenticate(self.admin)
        path = next(Path(SAMPLE_DIR).glob("*RAPOR*.xlsx"))
        with open(path, "rb") as handle:
            upload = SimpleUploadedFile(path.name, handle.read(), content_type=XLSX)
        res = self.client.post(reverse("rpt-graduation-import"), {"class_group": self.group.pk, "file": upload},
                               format="multipart")  # fmt: skip
        self.assertEqual(res.status_code, 400)
        self.assertIn("baris contoh", str(res.data))


class LetterheadTemplateTests(TestCase):
    def test_letterhead_options(self):
        from rest_framework.exceptions import ValidationError

        from apps.common.testing import default_school
        from apps.rapor import printing

        school = default_school()
        base = {"paper_size": "A4", "margins": {"top": 10, "right": 15, "bottom": 15, "left": 20}}
        saved = printing.save_template(
            school, printing.SKL, {**base, "options": {"letterhead_mode": "paper", "letterhead_space": 45}}
        )
        self.assertEqual(
            (saved["options"]["letterhead_mode"], saved["options"]["letterhead_space"]), ("paper", 45)
        )
        with self.assertRaises(ValidationError):
            printing.save_template(school, printing.SKL, {**base, "options": {"letterhead_mode": "x"}})
        with self.assertRaises(ValidationError):
            printing.save_template(school, printing.SKL, {**base, "options": {"letterhead_space": 150}})
        # Rapor Semester tidak memakai kop
        self.assertNotIn("letterhead_mode", printing.template_for(school, printing.RAPOR_SEMESTER)["options"])
