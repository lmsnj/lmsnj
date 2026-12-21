"""Bank Soal panitia: paket soal, analisis butir (kesukaran, daya beda, sebaran), unduhan Excel (question_bank.py)."""

import io
from datetime import timedelta
from decimal import Decimal

from django.core.files.uploadedfile import SimpleUploadedFile
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APITestCase

from apps.academics.models import Classroom, Subject, TeachingAssignment
from apps.accounts.models import Role, User
from apps.common.testing import default_school
from apps.exams.models import ExamCommittee
from apps.school_settings.models import SchoolSetting, Scope

from . import question_bank
from .models import Answer, Assessment, Attempt, Question, QuestionImage, QuestionKind
from .question_import import parse_excel

BANK = "/api/assessments/question-bank/"


def png_bytes():
    from PIL import Image

    buffer = io.BytesIO()
    Image.new("RGB", (4, 4), "green").save(buffer, "PNG")
    return buffer.getvalue()


PNG = png_bytes()


def make_user(username, role, **extra):
    user = User.objects.create_user(
        username=username, password="rahasia123", full_name=username.title(), role=role, **extra
    )
    user.schools.add(default_school())
    return user


class QuestionBankTests(APITestCase):
    def setUp(self):
        self.school = default_school()
        self.admin = make_user("admin", Role.ADMIN)
        self.guru = make_user("guru", Role.TEACHER)
        self.panitia = make_user("panitia", Role.TEACHER)
        ExamCommittee.objects.create(school=self.school, user=self.panitia)
        self.subject = Subject.objects.create(school=self.school, code="INF", name="Informatika")
        self.rpl = Classroom.objects.create(
            school=self.school, name="X RPL 1", grade="X", major="RPL", academic_year="2026/2027"
        )
        self.tkj = Classroom.objects.create(
            school=self.school, name="X TKJ 1", grade="X", major="TKJ", academic_year="2026/2027"
        )
        # Paket yang sama dipakai dua kelas (hasil "Salin ke Kelas Lain").
        self.sas_rpl = self.make_package(self.rpl, published=True)
        self.sas_tkj = self.make_package(self.tkj, published=False)
        # Asesmen beda isi = paket lain; asesmen tanpa soal tidak masuk Bank Soal.
        other = self.make_assessment(self.rpl, "Kuis Bab 1")
        Question.objects.create(assessment=other, text="Soal lain", choices=["x", "y"], correct_choice=1)
        self.make_assessment(self.tkj, "SAS Informatika")

        # 12 siswa (6 per kelas). Nilai total menurun: siswa 0 paling pintar.
        self.students = []
        for index in range(12):
            classroom = self.rpl if index < 6 else self.tkj
            self.students.append(make_user(f"siswa{index}", Role.STUDENT, classroom=classroom))
        for index, student in enumerate(self.students):
            assessment = self.sas_rpl if index < 6 else self.sas_tkj
            q1, q2, q3 = assessment.questions.order_by("order", "id")
            # Soal 1 (PG): hanya 3 siswa terpintar benar -> P 25 (sulit); sisanya memilih C / kosong.
            choice = 0 if index < 3 else (2 if index < 10 else None)
            # Soal 2 (kategori): 11 dari 12 benar -> mudah. Soal 3 (esai): siswa 0-5 dapat 4 poin.
            answers = [
                (q1, {"choice": choice, "points": Decimal(2) if index < 3 else Decimal(0)}),
                (q2, {"choices": [0, 1], "points": Decimal(1) if index < 11 else Decimal(0)}),
                (q3, {"text": "jawaban", "points": Decimal(4) if index < 6 else Decimal(1)}),
            ]
            self.submit(assessment, student, answers)
        # Remedial (percobaan ke-2) tidak dihitung walau semua benar.
        q1, q2, q3 = self.sas_tkj.questions.order_by("order", "id")
        self.submit(
            self.sas_tkj,
            self.students[11],
            [(q1, {"choice": 0, "points": Decimal(2)}), (q2, {"points": Decimal(1)}), (q3, {"points": 4})],
            number=2,
        )

    def make_assessment(self, classroom, title, published=True):
        ta, _ = TeachingAssignment.objects.get_or_create(
            teacher=self.guru, subject=self.subject, classroom=classroom
        )
        return Assessment.objects.create(
            teaching_assignment=ta,
            title=title,
            due_at=timezone.now() - timedelta(hours=1),
            is_published=published,
        )

    def make_package(self, classroom, published):
        a = self.make_assessment(classroom, "SAS Informatika", published)
        Question.objects.create(
            assessment=a,
            order=1,
            text="Fungsi Ctrl+X?",
            points=2,
            choices=["Potong", "Salin", "Tempel"],
            correct_choice=0,
        )
        Question.objects.create(
            assessment=a,
            order=2,
            kind=QuestionKind.CATEGORY,
            text="Benar atau salah?",
            points=1,
            choices=["Word = pengolah kata", "Excel = pengolah kata"],
            category_labels=["Benar", "Salah"],
            correct_choices=[0, 1],
        )
        Question.objects.create(
            assessment=a, order=3, kind=QuestionKind.ESSAY, text="Jelaskan tabel.", points=4
        )
        return a

    def submit(self, assessment, student, answers, number=1):
        attempt = Attempt.objects.create(
            assessment=assessment, student=student, number=number, submitted_at=timezone.now()
        )
        for question, data in answers:
            Answer.objects.create(attempt=attempt, question=question, **data)
        attempt.score = sum(Decimal(data["points"]) for _, data in answers)
        attempt.save()

    # ------------------------------------------------------------ akses

    def test_only_committee(self):
        self.client.force_authenticate(self.guru)
        self.assertEqual(self.client.get(BANK).status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(self.client.get(f"{BANK}{self.sas_rpl.id}/").status_code, status.HTTP_403_FORBIDDEN)
        self.client.force_authenticate(self.students[0])
        self.assertEqual(self.client.get(BANK).status_code, status.HTTP_403_FORBIDDEN)
        for user in (self.admin, self.panitia):
            self.client.force_authenticate(user)
            self.assertEqual(self.client.get(BANK).status_code, status.HTTP_200_OK)

    # ------------------------------------------------------------ daftar paket

    def test_list_groups_identical_assessments(self):
        self.client.force_authenticate(self.admin)
        res = self.client.get(BANK)
        self.assertEqual(res.data["academic_year"], "2026/2027")
        packages = {p["title"]: p for p in res.data["packages"]}
        self.assertEqual(len(res.data["packages"]), 2)  # asesmen tanpa soal dilewati
        sas = packages["SAS Informatika"]
        self.assertEqual(sas["id"], self.sas_rpl.id)  # wakil = yang terbit
        self.assertEqual([c["name"] for c in sas["classrooms"]], ["X RPL 1", "X TKJ 1"])
        self.assertEqual(sas["question_count"], 3)
        self.assertEqual(sas["respondents"], 12)  # remedial tidak dihitung
        self.assertEqual(sas["difficulty"], {"easy": 1, "medium": 1, "hard": 1, "unanalyzed": 0})
        self.assertEqual(packages["Kuis Bab 1"]["difficulty"]["unanalyzed"], 1)
        res = self.client.get(BANK, {"q": "kuis"})
        self.assertEqual([p["title"] for p in res.data["packages"]], ["Kuis Bab 1"])

    # ------------------------------------------------------------ analisis butir

    def test_item_analysis(self):
        self.client.force_authenticate(self.panitia)
        res = self.client.get(f"{BANK}{self.sas_tkj.id}/")  # id kelas mana pun = paket yang sama
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertEqual(res.data["respondents"], 12)
        q1, q2, q3 = res.data["questions"]
        self.assertEqual(q1["key_text"], "A")
        self.assertEqual(q1["analysis"]["p"], 25.0)
        self.assertEqual(q1["analysis"]["level"], "hard")
        self.assertEqual(q1["analysis"]["correct"], 3)
        self.assertEqual(q1["analysis"]["choice_counts"], [3, 0, 7])
        self.assertEqual(q1["analysis"]["blank"], 2)
        # 27% dari 12 = 3 siswa: atas semua benar, bawah semua salah -> D 100.
        self.assertEqual(q1["analysis"]["discrimination"], 100.0)
        self.assertEqual(q2["key_text"], "Benar, Salah")
        self.assertEqual(q2["analysis"]["level"], "easy")
        self.assertEqual(q2["analysis"]["p"], 91.7)
        self.assertEqual(q3["analysis"]["p"], 62.5)  # (6x4 + 6x1) / (12x4)
        self.assertEqual(q3["analysis"]["level"], "medium")
        self.assertEqual(res.data["difficulty"]["hard"], 1)

    def test_thresholds_from_settings(self):
        SchoolSetting.objects.create(
            school=self.school, scope=Scope.SCHOOL, key="ujian.batas_sulit", value=20
        )
        SchoolSetting.objects.create(
            school=self.school,
            scope=Scope.SUBJECT,
            scope_id=self.subject.id,
            key="ujian.batas_mudah",
            value=95,
        )
        self.client.force_authenticate(self.admin)
        res = self.client.get(f"{BANK}{self.sas_rpl.id}/")
        self.assertEqual(res.data["thresholds"]["hard"], 20)
        self.assertEqual(res.data["thresholds"]["easy"], 95)
        levels = [q["analysis"]["level"] for q in res.data["questions"]]
        self.assertEqual(levels, ["medium", "medium", "medium"])

    def test_discrimination_needs_enough_students(self):
        limits = question_bank.thresholds(self.school)
        Attempt.objects.filter(student__in=self.students[:5]).delete()
        analysis, summary = question_bank.analyze(question_bank.package_of(self.sas_rpl), limits)
        self.assertIsNone(analysis[0]["discrimination"])  # tinggal 7 siswa
        self.assertIsNone(analysis[0]["r"])
        self.assertIsNone(analysis[0]["verdict"])  # data terlalu sedikit untuk rekomendasi
        self.assertIsNone(summary["alpha"])

    def test_other_school_not_visible(self):
        from apps.schools.models import School

        other = School.objects.create(code="lain", name="Sekolah Lain", level="smk")
        self.admin.schools.set([other])
        self.client.force_authenticate(self.admin)
        res = self.client.get(f"{BANK}{self.sas_rpl.id}/", HTTP_X_SCHOOL=str(other.id))
        self.assertEqual(res.status_code, status.HTTP_404_NOT_FOUND)

    # ------------------------------------------------------------ unduhan & gambar

    def test_export_can_be_imported_again(self):
        self.client.force_authenticate(self.admin)
        res = self.client.get(f"{BANK}{self.sas_rpl.id}/export/")
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertIn("Bank Soal Informatika", res["Content-Disposition"])
        content = b"".join(res.streaming_content) if res.streaming else res.content
        items = parse_excel(SimpleUploadedFile("bank.xlsx", content))
        self.assertEqual([item["errors"] for item in items], [[], [], []])
        self.assertEqual(items[0]["data"]["correct_choice"], 0)
        self.assertEqual(items[1]["data"]["correct_choices"], [0, 1])
        self.assertEqual(items[2]["data"]["kind"], QuestionKind.ESSAY)
        self.assertEqual(items[2]["data"]["points"], 4)

    def test_interactive_export_round_trip(self):
        a = self.make_assessment(self.rpl, "Kuis Interaktif")
        specs = [
            (
                QuestionKind.FILL_BLANK,
                {"template": "HTML singkatan [[HyperText]] Markup", "case_sensitive": False},
            ),
            (QuestionKind.DRAG_DROP, {"template": "Ibu kota [[Jakarta]]", "distractors": ["Bandung"]}),
            (
                QuestionKind.MATCHING,
                {
                    "pairs": [{"left": "p", "right": "paragraf"}, {"left": "b", "right": "tebal"}],
                    "distractors": ["miring"],
                },
            ),
        ]
        for order, (kind, spec) in enumerate(specs):
            Question.objects.create(
                assessment=a,
                order=order,
                kind=kind,
                text="Pasangkan." if kind == QuestionKind.MATCHING else "",
                points=2,
                answer_key={"spec": spec},
            )
        questions = list(a.questions.all())
        detail = question_bank.package_detail(a)
        items = parse_excel(SimpleUploadedFile("bank.xlsx", question_bank.package_xlsx(detail, questions)))
        self.assertEqual([item["errors"] for item in items], [[], [], []])
        for item, (_, spec) in zip(items, specs):
            for key in ("template", "distractors", "pairs"):
                if key in spec:
                    self.assertEqual(item["data"]["spec"][key], spec[key])

    def test_committee_can_open_question_images(self):
        question = self.sas_rpl.questions.first()
        image = QuestionImage.objects.create(
            question=question,
            slot="question",
            file=SimpleUploadedFile("a.png", PNG, content_type="image/png"),
        )
        url = f"/api/assessment-images/{image.id}/"
        self.client.force_authenticate(self.panitia)  # bukan guru pengampu, tapi panitia
        res = self.client.get(url)
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        res.close()  # lepas berkas agar bisa dihapus (Windows)
        ExamCommittee.objects.all().delete()
        other = make_user("lain", Role.TEACHER)
        self.client.force_authenticate(other)
        self.assertEqual(self.client.get(url).status_code, status.HTTP_404_NOT_FOUND)
        image.file.delete(save=False)

    def test_word_export_can_be_imported_again(self):
        from docx import Document

        from .question_word import parse_word

        question = self.sas_rpl.questions.order_by("order").first()
        question.stimulus = "Perhatikan tabel berikut.\n| Tombol | Fungsi |"
        question.group = "abc"
        question.save()
        image = QuestionImage.objects.create(
            question=question,
            slot="question",
            file=SimpleUploadedFile("a.png", PNG, content_type="image/png"),
        )
        self.client.force_authenticate(self.panitia)
        res = self.client.get(f"{BANK}{self.sas_rpl.id}/word/")
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertIn(".docx", res["Content-Disposition"])
        items, images, image_errors = parse_word(SimpleUploadedFile("soal.docx", res.content))
        self.assertEqual([item["errors"] for item in items], [[], [], []])
        self.assertEqual(items[0]["data"]["correct_choice"], 0)
        self.assertEqual(items[0]["data"]["stimulus"], "Perhatikan tabel berikut.\n| Tombol | Fungsi |")
        self.assertEqual(items[0]["data"]["group"], "G1")
        self.assertTrue(items[0]["images"]["question"])  # gambar ikut terbawa
        self.assertEqual(len(images), 1)
        self.assertEqual(image_errors, {})
        self.assertEqual(items[1]["data"]["correct_choices"], [0, 1])
        self.assertEqual(items[2]["data"]["kind"], QuestionKind.ESSAY)
        self.assertEqual(items[2]["data"]["points"], 4)
        image.file.delete(save=False)

        # Versi siswa: tanpa kunci & tanpa tabel analisis.
        res = self.client.get(f"{BANK}{self.sas_rpl.id}/word/", {"kunci": "0"})
        text = "\n".join(p.text for p in Document(io.BytesIO(res.content)).paragraphs)
        self.assertNotIn("Kunci:", text)
        self.assertNotIn("MULAI SOAL", text)
        self.assertIn("tanpa kunci", res["Content-Disposition"])

    def test_word_export_interactive(self):
        from .question_bank_word import package_docx
        from .question_word import parse_word

        a = self.make_assessment(self.rpl, "Kuis Interaktif")
        specs = [
            (QuestionKind.FILL_BLANK, {"template": "HTML singkatan [[HyperText]] Markup", "case_sensitive": False}),
            (QuestionKind.DRAG_DROP, {"template": "Ibu kota [[Jakarta]]", "distractors": ["Bandung"]}),
            (QuestionKind.MATCHING, {"pairs": [{"left": "p", "right": "paragraf"}, {"left": "b", "right": "tebal"}],
                                     "distractors": ["miring"]}),
        ]  # fmt: skip
        for order, (kind, spec) in enumerate(specs):
            Question.objects.create(
                assessment=a,
                order=order,
                kind=kind,
                text="Pasangkan." if kind == QuestionKind.MATCHING else "",
                points=2,
                answer_key={"spec": spec},
            )
        detail = question_bank.package_detail(a)
        content = package_docx(detail, list(a.questions.all()))
        items, _, _ = parse_word(SimpleUploadedFile("soal.docx", content))
        self.assertEqual([item["errors"] for item in items], [[], [], []])
        for item, (_, spec) in zip(items, specs):
            for key in ("template", "distractors", "pairs"):
                if key in spec:
                    self.assertEqual(item["data"]["spec"][key], spec[key])
        student = package_docx(detail, list(a.questions.all()), show_key=False)
        from docx import Document

        text = "\n".join(p.text for p in Document(io.BytesIO(student)).paragraphs)
        self.assertNotIn("[[", text)
        self.assertIn("Kanan: miring; paragraf; tebal", text)

    def test_quality_analysis(self):
        self.client.force_authenticate(self.admin)
        res = self.client.get(f"{BANK}{self.sas_rpl.id}/")
        summary = res.data["reliability"]
        self.assertEqual(summary["complete"], 12)
        self.assertIsNotNone(summary["alpha"])
        self.assertIsNotNone(summary["sem"])
        self.assertEqual([c["classroom"] for c in summary["by_class"]], ["X RPL 1", "X TKJ 1"])
        q1, q2, q3 = res.data["questions"]
        # Siswa pintar menjawab benar soal 1: korelasi positif kuat.
        self.assertGreater(q1["analysis"]["r"], 0.5)
        # Pilihan B tidak dipilih siapa pun -> pengecoh tidak berfungsi -> Perbaiki.
        codes = [f["code"] for f in q1["analysis"]["findings"]]
        self.assertIn("dead_distractor", codes)
        self.assertEqual(q1["analysis"]["verdict"], "revise")
        options = q1["analysis"]["options"]
        self.assertEqual([o["upper"] for o in options], [3, 0, 0])
        self.assertEqual(options[2]["count"], 7)
        self.assertEqual(
            q1["analysis"]["by_class"],
            [{"classroom": "X RPL 1", "p": 50.0, "n": 6}, {"classroom": "X TKJ 1", "p": 0.0, "n": 6}],
        )
        self.assertEqual(res.data["difficulty"]["verdict_revise"] + res.data["difficulty"]["verdict_keep"]
                         + res.data["difficulty"]["verdict_replace"], 3)  # fmt: skip


class ItemAnalysisTests(APITestCase):
    def test_cronbach_alpha(self):
        from .item_analysis import reliability

        stats = reliability([[1, 1, 1], [1, 1, 0], [1, 0, 0], [0, 0, 0]])
        self.assertAlmostEqual(stats["alpha"], 0.75)
        self.assertAlmostEqual(stats["mean"], 1.5)
        self.assertEqual(len(stats["alpha_if_deleted"]), 3)

    def test_point_biserial(self):
        from .item_analysis import point_biserial

        r = point_biserial([[1, 1, 1], [1, 1, 0], [1, 0, 0], [0, 0, 0]])
        self.assertTrue(all(value > 0 for value in r))
        # Soal yang dijawab benar hanya oleh siswa terlemah -> negatif.
        r = point_biserial([[0, 1, 1], [0, 1, 1], [0, 1, 0], [1, 0, 0]])
        self.assertLess(r[0], 0)
        self.assertIsNone(point_biserial([[1, 1], [1, 0]])[0])  # semua sama: tidak terdefinisi

    def test_diagnose(self):
        from .item_analysis import KEEP, REPLACE, diagnose

        limits = {"discrimination": 20, "distractor": 5}
        option = lambda index, correct, upper, share=30: {  # noqa: E731
            "index": index, "correct": correct, "upper": upper, "share": share,
        }  # fmt: skip
        base = {"enough": True, "respondents": 30, "blank": 0, "r": 0.4, "discrimination": 40}
        good = {**base, "options": [option(0, True, 6), option(1, False, 1), option(2, False, 1)]}
        self.assertEqual(diagnose(good, limits, 0.8), (KEEP, []))
        suspect = {**base, "options": [option(0, True, 1), option(1, False, 6), option(2, False, 1)]}
        verdict, findings = diagnose(suspect, limits, 0.8)
        self.assertEqual(verdict, REPLACE)
        self.assertIn("pilihan B", findings[0]["text"])
        negative = {**base, "r": -0.2, "options": None}
        self.assertEqual(diagnose(negative, limits)[0], REPLACE)
        dropping = {**base, "options": None, "alpha_if_deleted": 0.85}
        self.assertEqual(diagnose(dropping, limits, 0.8)[1][0]["code"], "lowers_reliability")
        self.assertEqual(diagnose({**base, "enough": False}, limits), (None, []))
