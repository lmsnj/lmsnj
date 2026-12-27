"""Impor rapor lama (Tahap 2d): CAPAIAN SMT n -> bank deskripsi, LEGER SMT n -> nilai & data wali kelas."""

import io
import os
from pathlib import Path
from unittest import skipUnless

from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse
from openpyxl import Workbook, load_workbook
from rest_framework.exceptions import ValidationError
from rest_framework.test import APITestCase

from apps.academics.models import Subject
from apps.accounts.models import Role

from .. import conversion, grades, history_import, homeroom, locks, report_print, report_status, services
from ..models import (
    AcademicTerm,
    AuditLog,
    ClassMember,
    Curriculum,
    DescriptionBank,
    DocumentIssue,
    GradeSource,
    Program,
    ReportArchive,
    ReportGrade,
    ReportState,
    ReportStatus,
    SemesterRecord,
    Student,
    StudentExtra,
)
from .helpers import RaporFixture, make_user

SAMPLE_DIR = os.environ.get("RAPOR_SAMPLE_DIR", "")
XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"

# (singkatan, nama lengkap, kelompok) - KK kosong untuk semua siswa = tidak diajarkan
SUBJECTS = [
    ("PAI", "Pendidikan Agama Islam", "MATA PELAJARAN UMUM"),
    ("MTK", "Matematika", "MATA PELAJARAN UMUM"),
    ("DDPK", "Dasar-dasar Pengembangan", "MATA PELAJARAN KEJURUAN"),
    ("KK", "Konsentrasi Keahlian", "MATA PELAJARAN KEJURUAN"),
]
PREDICATES = ["SANGAT BAIK (80-100)", "BAIK (50-79)", "PERLU BIMBINGAN (0-49)"]


def bank_text(code, index):
    return f"Capaian {code} predikat {index}"


def leger_sheet(workbook, number, year, rows, class_name="X-RPL"):
    """rows: [(nama, {kode: (nilai, capaian)}, rata, kokurikuler, ekskul, (s, i, a), catatan)]."""
    ws = workbook.create_sheet(f"LEGER SMT {number}")
    ws["A1"] = "LEGER RAPOR"
    for row, (label, value) in enumerate(
        [("Kelas", class_name), ("Fase", "E"), ("Semester", number), ("Tahun Ajaran", year),
         ("Tanggal Rapor", "19 Desember 2025")], start=2,
    ):  # fmt: skip
        ws.cell(row, 1, label)
        ws.cell(row, 3, value)
    ws.cell(8, 1, "NO")
    ws.cell(8, 2, "NAMA LENGKAP")
    column, group = 3, None
    for code, _, group_name in SUBJECTS:
        if group_name != group:
            ws.cell(8, column, group_name)
            group = group_name
        ws.cell(9, column, code)
        ws.cell(9, column + 1, "CAPAIAN KOMPETENSI")
        column += 2
    tail = column
    for offset, label in enumerate(["NILAI RATA-RATA", "KOKURIKULER", "EKSTRAKURIKULER", None, None,
                                    "KETIDAKHADIRAN", None, None, "CATATAN WALI KELAS"]):  # fmt: skip
        if label:
            ws.cell(8, tail + offset, label)
    for offset, label in enumerate(["EKSTRA", "NILAI", "KETERANGAN", "S", "I", "A"], start=2):
        ws.cell(9, tail + offset, label)
    for col in range(1, tail + 9):
        ws.cell(10, col, col)
    for index, (name, cells, average, co, extra, absence, note) in enumerate(rows):
        r = 11 + index
        ws.cell(r, 1, index + 1)
        ws.cell(r, 2, name)
        for position, (code, _, _) in enumerate(SUBJECTS):
            score, text = cells.get(code, (None, None))
            ws.cell(r, 3 + position * 2, score)
            ws.cell(r, 4 + position * 2, text)
        ws.cell(r, tail, average)
        ws.cell(r, tail + 1, co)
        if extra:
            ws.cell(r, tail + 2, extra[0])
            ws.cell(r, tail + 3, extra[1])
            ws.cell(r, tail + 4, extra[2])
        for offset, value in enumerate(absence):
            ws.cell(r, tail + 5 + offset, value)
        ws.cell(r, tail + 8, note)
    return ws


def capaian_sheet(workbook, number, year):
    ws = workbook.create_sheet(f"CAPAIAN SMT {number}")
    ws["A1"] = "DESKRIPSI CAPAIAN KOMPETENSI"
    for row, (label, value) in enumerate(
        [("Program Keahlian", "Pengembangan Perangkat Lunak"), ("Konsentrasi Keahlian", "Rekayasa"),
         ("Kelas", "X-RPL"), ("Fase", "E"), ("Semester", str(number)), ("Tahun Ajaran", year)], start=2,
    ):  # fmt: skip
        ws.cell(row, 1, label)
        ws.cell(row, 3, value)
    ws.cell(9, 1, "NO")
    ws.cell(9, 2, "MATA PELAJARAN")
    ws.cell(9, 3, "DESKRIPSI")
    for offset, label in enumerate(PREDICATES):
        ws.cell(10, 3 + offset, label)
    for col in range(1, 6):
        ws.cell(11, col, col)
    items = [(code, name) for code, name, _ in SUBJECTS] + [("KOKURIKULER", "Kokurikuler")]
    for index, (code, name) in enumerate(items):
        ws.cell(12 + index, 1, index + 1)
        ws.cell(12 + index, 2, name)
        for offset in range(3):
            ws.cell(12 + index, 3 + offset, bank_text(code, offset))


def identity_sheet(workbook, people):
    ws = workbook.create_sheet("DATA PESERTA DIDIK")
    ws.append(["NO", "NAMA PESERTA DIDIK", "NOMOR INDUK", "NISN"])
    for index, (name, nis, nisn) in enumerate(people, start=1):
        ws.append([index, name, nis, nisn])


def to_upload(workbook, name="[2025-2026] RAPOR RPL.xlsx"):
    buffer = io.BytesIO()
    workbook.save(buffer)
    return SimpleUploadedFile(name, buffer.getvalue(), content_type=XLSX)


class HistoryBase(RaporFixture):
    def setUp(self):
        self.make_base()
        services.create_starters(self.school)
        self.program.concentration = "Rekayasa"
        self.program.save()
        for code, name, _ in SUBJECTS:
            Subject.objects.create(school=self.school, code=code, name=name)
        # Siswa buku induk: Ani dicocokkan lewat NISN (namanya di leger beda huruf), Budi lewat nama.
        self.ani = Student.objects.create(
            school=self.school, full_name="Ani Lestari", nis="1/025.1", nisn="0000000001"
        )
        self.budi = Student.objects.create(school=self.school, full_name="Budi", nis="2/025.2")
        self.client.force_authenticate(self.admin)

    def rows(self):
        return [
            ("ANI LESTARI", {"PAI": (90, bank_text("PAI", 0)), "MTK": (70, "Teks khusus guru untuk Ani."),
                             "DDPK": (85, bank_text("DDPK", 0))},
             (90 + 70 + 85) / 3, "Kokurikuler khusus Ani", ("Pramuka", 90, "Aktif"), (1, 0, 2), "Rajin belajar."),
            ("Budi", {"PAI": (60, bank_text("PAI", 1)), "MTK": (40, bank_text("MTK", 2)),
                      "DDPK": (80, bank_text("DDPK", 0))},
             60.0, bank_text("KOKURIKULER", 1), ("Pramuka\nFutsal", "88\n80", "Baik\nCukup"), (0, 0, 0), ""),
        ]  # fmt: skip

    def workbook(self, rows=None, with_template=True):
        workbook = Workbook()
        workbook.remove(workbook.active)
        identity_sheet(workbook, [("Ani Lestari", "1/025.1", "0000000001"), ("Budi", "2/025.2", "")])
        leger_sheet(workbook, 1, "2025/2026", rows or self.rows())
        capaian_sheet(workbook, 1, "2025/2026")
        if with_template:
            # sheet semester 3 masih template: tahun ajaran depan, satu baris contoh
            leger_sheet(workbook, 3, "2026/2027", [("Ani Lestari", {"PAI": (90, "x")}, 90, "", None, (3, 2, 1), "Catatan"),
                                                   ("Budi", {}, None, "", None, (), "")])  # fmt: skip
            capaian_sheet(workbook, 3, "2026/2027")
        return workbook

    def post(self, workbook=None, name="[2025-2026] RAPOR RPL.xlsx", **data):
        upload = to_upload(workbook or self.workbook(), name)
        return self.client.post(reverse("rpt-history-import"), {"file": upload, **data}, format="multipart")


class HistoryImportTests(HistoryBase, APITestCase):
    def test_dry_run_reports_without_saving(self):
        res = self.post()
        self.assertEqual(res.status_code, 200, res.data)
        self.assertFalse(res.data["saved"])
        self.assertEqual(res.data["errors"], [])
        self.assertEqual(res.data["counts"]["grades_created"], 6)
        sheets = {s["sheet"]: s for s in res.data["sheets"]}
        self.assertEqual(sheets["LEGER SMT 1"]["status"], "imported")
        self.assertEqual(sheets["LEGER SMT 1"]["skipped_subjects"], ["KK"])
        self.assertEqual(sheets["LEGER SMT 1"]["mismatches"], [])
        self.assertEqual(sheets["LEGER SMT 3"]["status"], "skipped")
        self.assertIn("belum berjalan", sheets["LEGER SMT 3"]["reason"])
        self.assertFalse(ReportGrade.objects.exists())
        self.assertFalse(AcademicTerm.objects.filter(academic_year="2025/2026", semester=1).exists())

    def test_save_imports_everything(self):
        res = self.post(dry_run="false")
        self.assertEqual(res.status_code, 200, res.data)
        self.assertTrue(res.data["saved"])
        term = AcademicTerm.objects.get(school=self.school, academic_year="2025/2026", semester=1)
        self.assertEqual(str(term.report_date), "2025-12-19")
        # mapel baru di struktur kurikulum semester 1, KK tidak dibuat
        codes = set(
            Curriculum.objects.filter(program=self.program, semester_number=1).values_list(
                "leger_code", flat=True
            )
        )
        self.assertEqual(codes, {"PAI", "MTK", "DDPK"})
        grade = ReportGrade.objects.get(student=self.ani, curriculum__leger_code="MTK", term=term)
        self.assertEqual((grade.score, grade.source), (70, GradeSource.IMPORT))
        self.assertTrue(grade.description_edited)
        same = ReportGrade.objects.get(student=self.ani, curriculum__leger_code="PAI", term=term)
        self.assertFalse(same.description_edited)  # sama dengan bank -> tetap otomatis
        self.assertEqual(DescriptionBank.objects.filter(program=self.program, semester_number=1).count(), 12)
        # data wali kelas
        record = SemesterRecord.objects.get(student=self.ani, term=term)
        self.assertEqual((record.sick, record.permit, record.absent), (1, 0, 2))
        self.assertEqual(record.homeroom_note, "Rajin belajar.")
        self.assertTrue(record.co_curricular_edited)
        budi = SemesterRecord.objects.get(student=self.budi, term=term)
        self.assertFalse(budi.co_curricular_edited)  # sama dengan bank Kokurikuler predikat Baik
        extras = StudentExtra.objects.filter(student=self.budi, term=term).order_by("order")
        self.assertEqual(
            [(e.extracurricular.name, e.score) for e in extras], [("Pramuka", 88), ("Futsal", 80)]
        )
        # siswa masuk rombel X-RPL tahun itu
        self.assertEqual(ClassMember.objects.filter(class_group=self.group).count(), 2)
        self.assertTrue(AuditLog.objects.filter(action="history_import", term=term).exists())

    def test_reimport_is_safe(self):
        self.post(dry_run="false")
        res = self.post(dry_run="false")
        self.assertEqual(res.data["counts"]["grades_created"], 0)
        self.assertEqual(res.data["counts"]["grades_unchanged"], 6)
        self.assertEqual(ReportGrade.objects.count(), 6)

    def test_existing_lms_grade_not_overwritten(self):
        term = AcademicTerm.objects.create(school=self.school, academic_year="2025/2026", semester=1)
        pai = self.make_curriculum("PAI2", "PAI lama", semester=1)
        pai.leger_code = "PAI"
        pai.save()
        ReportGrade.objects.create(school=self.school, student=self.ani, curriculum=pai, term=term,
                                   class_group=self.group, score=88, source=GradeSource.LMS)  # fmt: skip
        res = self.post(dry_run="false")
        self.assertTrue(res.data["saved"], res.data)
        self.assertEqual(res.data["counts"]["grades_kept"], 1)
        self.assertEqual(ReportGrade.objects.get(student=self.ani, curriculum=pai).score, 88)
        self.assertTrue(any("tidak ditimpa" in w for w in res.data["warnings"]))
        # rata-rata berbeda dengan leger -> dilaporkan
        sheet = next(s for s in res.data["sheets"] if s["sheet"] == "LEGER SMT 1")
        self.assertEqual([m["student"] for m in sheet["mismatches"]], ["Ani Lestari"])

    def test_unknown_subject_blocks_whole_file(self):
        Subject.objects.filter(code="DDPK").delete()
        res = self.post(dry_run="false")
        self.assertFalse(res.data["saved"])
        self.assertTrue(any("DDPK" in e for e in res.data["errors"]))
        self.assertFalse(ReportGrade.objects.exists())

    def test_unknown_student_and_bad_score(self):
        rows = self.rows()
        rows[1] = ("Citra", {"PAI": (80, ""), "MTK": (101, "")}, None, "", None, (), "")
        res = self.post(self.workbook(rows), dry_run="false")
        self.assertFalse(res.data["saved"])
        text = " ".join(res.data["errors"])
        self.assertIn("Citra", text)
        self.assertIn("0-100", text)

    def test_update_file_needs_confirmation(self):
        name = "UPDATE [2025-2026] RAPOR RPL.xlsx"
        res = self.post(name=name, dry_run="false")
        self.assertEqual(res.status_code, 400)
        self.assertIn("confirm_update", res.data)
        res = self.post(name=name, dry_run="false", confirm_update="true")
        self.assertTrue(res.data["saved"], res.data)
        self.assertTrue(res.data["is_update_file"])

    def test_locked_report_refused(self):
        term = AcademicTerm.objects.create(school=self.school, academic_year="2025/2026", semester=1)
        ReportStatus.objects.create(
            school=self.school, class_group=self.group, term=term, state=ReportState.FINAL
        )
        ClassMember.objects.create(school=self.school, class_group=self.group, student=self.ani, number=1)
        res = self.post(dry_run="false")
        self.assertFalse(res.data["saved"])
        self.assertTrue(any("final" in e for e in res.data["errors"]))

    def test_program_choice_and_access(self):
        Program.objects.create(school=self.school, program_name="Lain", concentration="Rekayasa", code="LAIN")
        res = self.post()
        self.assertTrue(any("program keahlian tidak dikenali" in e for e in res.data["errors"]))
        res = self.post(program=self.program.pk)
        self.assertEqual(res.data["errors"], [])
        self.client.force_authenticate(self.guru)
        self.assertEqual(self.post().status_code, 403)

    def test_parse_helpers(self):
        self.assertEqual(history_import.parse_score(90.0), (90, ""))
        self.assertEqual(history_import.parse_score("88"), (88, ""))
        self.assertEqual(history_import.parse_score("-"), (None, ""))
        self.assertIsNone(history_import.parse_score(85.5)[0])
        self.assertEqual(history_import.tight("X-RPL"), history_import.tight("x rpl"))


class HistoryArchiveTests(HistoryBase, APITestCase):
    """Rapor tahun ajaran yang sudah lewat: struktur arsip, judul sheet dari nama file, tanda tangan saat itu."""

    NAME = "[2023-2024] RAPOR RPL.xlsx"

    def old_book(self, number=1, rows=None, year="2025/2026", class_name="X-RPL"):
        workbook = Workbook()
        workbook.remove(workbook.active)
        identity_sheet(workbook, [("Ani Lestari", "1/025.1", "0000000001"), ("Budi", "2/025.2", "")])
        leger_sheet(workbook, number, year, rows or self.rows(), class_name)
        capaian_sheet(workbook, number, year)
        ws = workbook.create_sheet(f"RAPOR SMT {number}")
        for row, (parent, teacher) in enumerate(
            [("Orangtua Murid,", "Wali Kelas,"), ("", ""), ("________", "Pak Lama, S.Kom."), ("", "NIUP. 99900011122")],
            start=40,
        ):  # fmt: skip
            ws.cell(row, 2, parent)
            ws.cell(row, 8, teacher)
        return workbook

    def save(self, workbook, name=NAME, **data):
        res = self.post(workbook, name=name, dry_run="false", **data)
        self.assertEqual(res.status_code, 200, res.data)
        return res

    def test_archive_does_not_touch_current_structure(self):
        current = self.make_curriculum("NOW", "Mapel Sekarang", semester=1)
        res = self.save(self.old_book())
        self.assertTrue(res.data["saved"], res.data["errors"])
        archived = Curriculum.objects.filter(academic_year="2023/2024")
        self.assertEqual({c.leger_code for c in archived}, {"PAI", "MTK", "DDPK"})
        term = AcademicTerm.objects.get(academic_year="2023/2024", semester=1)
        group = ReportGrade.objects.filter(term=term).first().class_group
        self.assertEqual({c.id for c in grades.curricula_for(group, term)}, {c.id for c in archived})
        now = AcademicTerm.objects.get_or_create(school=self.school, academic_year="2025/2026", semester=1)[0]
        self.assertEqual([c.id for c in grades.curricula_for(self.group, now)], [current.id])
        listed = self.client.get(reverse("rpt-curriculum-list")).data
        listed = listed["results"] if isinstance(listed, dict) else listed
        self.assertEqual([c["id"] for c in listed], [current.id])

    def test_header_follows_file_cohort_and_signature_kept(self):
        res = self.save(self.old_book(number=3))
        self.assertTrue(res.data["saved"], res.data["errors"])
        self.assertEqual(res.data["sheets"][0]["academic_year"], "2024/2025")
        self.assertEqual(res.data["sheets"][0]["class_group"], "XI-RPL")
        archive = ReportArchive.objects.get()
        self.assertIsNone(archive.report_date)  # 19-12-2025 di luar semester 3 angkatan 2023
        self.assertEqual(
            (archive.homeroom_name, archive.homeroom_number), ("Pak Lama, S.Kom.", "99900011122")
        )
        data = report_print.build(archive.class_group, archive.term)
        self.assertEqual(data["homeroom"]["name"], "Pak Lama, S.Kom.")
        self.assertTrue(data["final"])

    def test_archive_is_locked_until_admin_unlocks(self):
        self.save(self.old_book())
        archive = ReportArchive.objects.get()
        group, term = archive.class_group, archive.term
        group.homeroom_teacher = self.wali
        group.save()
        self.assertEqual(locks.state_of(group, term), "final")
        self.assertIn((group.id, term.id), conversion.locked_pairs(self.school))
        record = [{"student": self.ani.id, "homeroom_note": "diubah"}]
        with self.assertRaises(ValidationError):
            homeroom.save_records(group, term, record, self.wali)
        self.save(self.old_book())  # impor ulang arsip tetap boleh
        report_status.unlock(self.admin, group, term, "Perbaikan data")
        homeroom.save_records(group, term, record, self.wali)
        self.assertFalse(report_print.build(group, term)["final"])

    def test_archive_can_be_released(self):
        self.save(self.old_book())
        archive = ReportArchive.objects.get()
        status = report_status.set_released(self.admin, archive.class_group, archive.term, True)
        self.assertEqual((status.state, bool(status.pk)), ("final", True))

    def test_single_student_print_issues_one_code(self):
        self.save(self.old_book())
        archive = ReportArchive.objects.get()
        params = {"class_group": archive.class_group_id, "term": archive.term_id, "student": self.ani.id}
        preview = self.client.get(reverse("rpt-report-print"), {**params, "pratinjau": 1}).data
        self.assertNotIn("verification", preview["students"][0])
        self.assertEqual(DocumentIssue.objects.count(), 0)  # dibaca di layar: tidak menerbitkan dokumen
        data = self.client.get(reverse("rpt-report-print"), params).data
        self.assertEqual([s["id"] for s in data["students"]], [self.ani.id])
        self.assertGreater(len(data["roster"]), 1)
        self.assertEqual(DocumentIssue.objects.count(), 1)

    def test_template_note_is_empty(self):
        self.assertEqual(history_import.read_note(" CATATAN "), "")
        self.assertEqual(history_import.read_note("Catatan: rajin"), "Catatan: rajin")

    def test_number_of_other_teacher_is_blanked(self):
        self.guru.nip = "99900011122"
        self.guru.save()
        self.save(self.old_book())
        self.assertEqual(ReportArchive.objects.get().homeroom_number, "")
        self.assertIsNone(ReportArchive.objects.get().class_group.homeroom_teacher)

    def test_homeroom_linked_to_teacher_account(self):
        self.guru.nip, self.guru.full_name = "99900011122", "Pak L., S.Kom"
        self.guru.save()
        self.save(self.old_book())
        group = ReportArchive.objects.get().class_group
        self.assertEqual(group.homeroom_teacher, self.guru)
        # wali kelas yang sudah diisi tidak diganti saat file diimpor ulang
        group.homeroom_teacher = self.wali
        group.save()
        self.save(self.old_book())
        group.refresh_from_db()
        self.assertEqual(group.homeroom_teacher, self.wali)

    def test_homeroom_without_active_account_stays_empty(self):
        self.guru.nip, self.guru.full_name, self.guru.is_active = "99900011122", "Pak Lama", False
        self.guru.save()
        self.save(self.old_book())
        self.assertIsNone(ReportArchive.objects.get().class_group.homeroom_teacher)

    def test_round_scores_and_create_subjects_are_opt_in(self):
        Subject.objects.filter(code="DDPK").delete()
        rows = self.rows()
        rows[0][1]["PAI"] = (89.5, "x")
        res = self.save(self.old_book(rows=rows))
        self.assertFalse(res.data["saved"])
        self.assertEqual(len(res.data["errors"]), 2)
        res = self.save(self.old_book(rows=rows), create_subjects="true", round_scores="true")
        self.assertTrue(res.data["saved"], res.data["errors"])
        self.assertEqual([s["code"] for s in res.data["created_subjects"]], ["DDPK"])
        self.assertEqual(ReportGrade.objects.get(student=self.ani, curriculum__leger_code="PAI").score, 90)
        self.assertTrue(any("dibulatkan" in w for w in res.data["warnings"]))

    def test_broken_name_restored_from_order(self):
        rows = self.rows()
        rows[1] = ("#REF!", *rows[1][1:])
        res = self.save(self.old_book(rows=rows))
        self.assertTrue(res.data["saved"], res.data["errors"])
        self.assertEqual(ReportGrade.objects.filter(student=self.budi).count(), 3)

    def test_cohort_name(self):
        self.assertEqual(history_import.cohort_of("UPDATE[2025-2026] RAPOR DKV 1.xlsx"), (2025, "DKV 1"))
        self.assertIsNone(history_import.cohort_of("rapor.xlsx"))


@skipUnless(
    SAMPLE_DIR and Path(SAMPLE_DIR).is_dir(), "Set RAPOR_SAMPLE_DIR ke folder file contoh (tidak di-commit)."
)
class RealHistoryTests(RaporFixture, APITestCase):
    """File rapor asli: semester 1 & 2 masuk dengan rata-rata identik leger, semester 3-6 (template) dilewati."""

    def test_real_file(self):
        self.make_base()
        services.create_starters(self.school)
        path = next(Path(SAMPLE_DIR).glob("*RAPOR*.xlsx"))
        original = load_workbook(path, data_only=True, read_only=True)
        capaian = history_import.read_capaian(original["CAPAIAN SMT 1"])
        leger = history_import.read_leger(original["LEGER SMT 1"])
        self.program.concentration = capaian["concentration"]
        self.program.save()
        for (name, _), item in zip(capaian["items"], leger["subjects"]):
            Subject.objects.create(school=self.school, code=item["code"].replace(" ", "")[:20], name=name)
        for row in leger["rows"]:
            Student.objects.create(school=self.school, full_name=row.name)
        original.close()
        admin = make_user("operator", Role.ADMIN)
        self.client.force_authenticate(admin)
        with open(path, "rb") as handle:
            upload = SimpleUploadedFile(path.name, handle.read(), content_type=XLSX)
        res = self.client.post(
            reverse("rpt-history-import"), {"file": upload, "dry_run": "false", "confirm_update": "true"},
            format="multipart",
        )  # fmt: skip
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual(res.data["errors"], [], res.data["errors"])
        self.assertTrue(res.data["saved"])
        status = {s["sheet"]: s["status"] for s in res.data["sheets"]}
        self.assertEqual(status["LEGER SMT 1"], "imported")
        self.assertEqual(status["LEGER SMT 2"], "imported")
        for number in (3, 4, 5, 6):
            self.assertEqual(status[f"LEGER SMT {number}"], "skipped")
        for sheet in res.data["sheets"]:
            if sheet["status"] == "imported":
                self.assertEqual(sheet["mismatches"], [], sheet["sheet"])
                self.assertEqual(sheet["max_difference"], 0)
