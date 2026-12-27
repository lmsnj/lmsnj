from datetime import date

from django.core import signing
from django.db.models import Count, IntegerField, OuterRef, Prefetch, Subquery, Sum
from django.db.models.functions import Coalesce
from django.http import HttpResponse
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import NotFound, PermissionDenied, ValidationError
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.academics.filters import TeamContentFilter
from apps.academics.models import TeachingAssignment
from apps.academics.selectors import team_assignments_for, team_assignments_for_request
from apps.accounts.models import Role, User
from apps.accounts.permissions import ContentPermission, IsAdminOrTeacher, IsStudent, IsTeacher
from apps.common.excel import import_response, is_dry_run, template_response
from apps.common.files import file_response
from apps.common.mixins import ProtectedDeleteMixin
from apps.exams.committee import IsExamCommittee, request_is_committee
from apps.materials.sharing import copy_targets
from apps.school_settings.services import get_setting
from apps.schools.context import active_school

from . import (
    bulk_settings,
    exam_followups,
    exam_recap,
    interactive,
    proctoring,
    question_bank,
    question_bank_word,
    readiness,
    schedule_excel,
    sharing,
    shuffle,
)
from .export import XLSX_CONTENT_TYPE, export_filename, results_csv, results_rows, results_xlsx
from .images import image_error, read_zip, save_image
from .models import Assessment, Attempt, ImageSlot, Question, QuestionImage, QuestionKind
from .question_import import build_question_template, parse_excel, parse_text, prepare, preview
from .question_import import save as save_imported
from .question_word import parse_word
from .question_word_template import build_arabic_word_template, build_word_template
from .results import final_result, max_score_of
from .serializers import (
    COMMITTEE_LOCKED,
    AssessmentSerializer,
    CopyAssessmentSerializer,
    GradeSerializer,
    PublishSerializer,
    QuestionSerializer,
    ScheduleSerializer,
    StudentQuestionSerializer,
    SubmitSerializer,
    ViolationSerializer,
    answer_sheet,
    attempt_summary,
    proctor_options,
)
from .services import (
    apply_schedule,
    check_checkpoint,
    check_device,
    checkpoint_feedback,
    ensure_editable,
    grade_answers,
    latest_attempt,
    record_violation,
    review_opens_at,
    save_draft,
    set_published,
    start_attempt,
    submit_attempt,
)
from .videos import ranged_response, read_token, video_error

DOCX_CONTENT_TYPE = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"


def _subquery(queryset, aggregate):
    """Hitungan per asesmen lewat subquery (menghindari angka berlipat karena join ganda)."""
    return Coalesce(
        Subquery(
            queryset.filter(assessment=OuterRef("pk"))
            .order_by()
            .values("assessment")
            .annotate(value=aggregate)
            .values("value")[:1],
            output_field=IntegerField(),
        ),
        0,
    )


def school_assessments(school):
    """Semua asesmen sekolah: dipakai panitia ujian (admin & guru panitia, lihat exams/committee.py)."""
    return Assessment.objects.filter(teaching_assignment__classroom__school=school)


def assessments_for(user, school):
    """Admin: semua. Guru: asesmen kelas-mapel tim-nya (termasuk draf & buatan rekan setim).
    Siswa: yang terbit di kelasnya."""
    queryset = Assessment.objects.filter(teaching_assignment__in=team_assignments_for(user, school))
    if user.role == Role.STUDENT:
        queryset = queryset.filter(is_published=True)
    return queryset


def device_of(request):
    """Kode perangkat ujian dari browser siswa (body POST, atau ?device= untuk my-attempt)."""
    return request.data.get("device") or request.query_params.get("device")


def attempt_with_answers():
    return Attempt.objects.select_related("assessment", "student").prefetch_related(
        "answers", "assessment__questions__images"
    )


class AssessmentFilter(TeamContentFilter):
    class Meta:
        model = Assessment
        fields = {"is_published": ["exact"], "due_at": ["gte", "lte"]}


class AssessmentViewSet(ProtectedDeleteMixin, viewsets.ModelViewSet):
    serializer_class = AssessmentSerializer
    permission_classes = [ContentPermission]
    filterset_class = AssessmentFilter
    search_fields = ["title"]
    ordering_fields = ["due_at", "created_at"]
    protected_message = "Asesmen ini sudah dikerjakan siswa sehingga tidak bisa dihapus. Jadikan draf saja."

    def get_queryset(self):
        user = self.request.user
        if self.action in ("monitor", "proctor"):
            # Panel pengawas: juga untuk guru yang ditunjuk sebagai pengawas (bukan guru tim).
            return proctoring.proctorable(user, active_school(self.request)).select_related(
                "teaching_assignment__subject", "teaching_assignment__classroom"
            )
        submitted = Attempt.objects.filter(submitted_at__isnull=False)
        school = active_school(self.request)
        # Jadwal Ujian (?committee=1): panitia melihat SEMUA asesmen sekolah, hanya untuk daftar.
        committee = (
            self.action == "list"
            and self.request.query_params.get("committee")
            and request_is_committee(self.request)
        )
        queryset = (
            (school_assessments(school) if committee else assessments_for(user, school))
            .select_related(
                "teaching_assignment__subject", "teaching_assignment__classroom", "exam_event", "scheduled_by"
            )
            .annotate(
                question_count=_subquery(Question.objects.all(), Count("pk")),
                max_score=_subquery(Question.objects.all(), Sum("points")),
                attempt_count=_subquery(Attempt.objects.all(), Count("pk")),
                submitted_count=_subquery(submitted, Count("pk")),
                needs_grading_count=_subquery(submitted.filter(score__isnull=True), Count("pk")),
                student_count=Count("teaching_assignment__classroom__students", distinct=True),
            )
            .order_by(*Assessment._meta.ordering)
        )
        if user.role == Role.STUDENT:
            mine = Attempt.objects.filter(student=user).prefetch_related("answers").order_by("-number")
            queryset = queryset.prefetch_related(Prefetch("attempts", queryset=mine, to_attr="my_attempts"))
        return queryset

    def list(self, request, *args, **kwargs):
        response = super().list(request, *args, **kwargs)
        # Jam server untuk hitung mundur di halaman siswa (jam komputer lab bisa salah).
        # Hanya MENAMBAH kunci; isi `results` dan kunci lain tidak berubah.
        if isinstance(response.data, dict):
            response.data["server_time"] = timezone.now()
        return response

    def perform_create(self, serializer):
        serializer.save(created_by=self.request.user)

    def perform_destroy(self, instance):
        if self.request.user.role == Role.TEACHER and instance.scheduled_by_id:
            raise PermissionDenied(COMMITTEE_LOCKED)
        super().perform_destroy(instance)

    @action(detail=True, permission_classes=[IsAdminOrTeacher])
    def questions(self, request, pk=None):
        """Soal lengkap dengan kunci jawaban, untuk guru pengampu (dan admin)."""
        assessment = self.get_object()
        return Response(
            QuestionSerializer(
                assessment.questions.prefetch_related("images"), many=True, context={"request": request}
            ).data
        )

    @action(detail=False, url_path="question-template", permission_classes=[IsAdminOrTeacher])
    def question_template(self, request):
        """Template Excel soal (contoh rumus, soal Arab, gambar, dan lembar Contekan Rumus)."""
        return template_response(build_question_template(), "Template Soal Asesmen.xlsx")

    @action(
        detail=False,
        methods=["get"],
        url_path="question-template-word",
        permission_classes=[IsAdminOrTeacher],
    )
    def question_template_word(self, request):
        """Template Word soal: rumus Word (Equation) & gambar contoh yang langsung bisa diimpor.
        `?jenis=arab` = template ringkas khusus soal Bahasa Arab (tanpa contoh rumus/gambar)."""
        school = active_school(request)
        name = school.name if school else ""
        if request.query_params.get("jenis") == "arab":
            content, filename = build_arabic_word_template(name), "Template Soal Bahasa Arab.docx"
        else:
            content, filename = build_word_template(name), "Template Soal Asesmen.docx"
        response = HttpResponse(content, content_type=DOCX_CONTENT_TYPE)
        response["Content-Disposition"] = f'attachment; filename="{filename}"'
        return response

    @action(detail=True, methods=["post"], url_path="import-questions", permission_classes=[IsTeacher])
    def import_questions(self, request, pk=None):
        """Impor soal. mode=excel (file .xlsx), mode=word (file .docx; rumus & gambar ikut terbaca), atau
        mode=text (soal ditempel), + ZIP gambar opsional.
        dry_run=true (bawaan) hanya memeriksa; false menyimpan jika SEMUA soal benar."""
        assessment = self.get_object()
        ensure_editable(assessment)
        zip_images = read_zip(request.FILES.get("images"))
        image_errors = {}
        if request.data.get("mode") == "word":
            items, word_images, image_errors = parse_word(request.FILES.get("file"))
            zip_images = {**zip_images, **word_images}
        elif request.data.get("mode") == "text":
            text = request.data.get("text", "")
            if not text.strip():
                raise ValidationError({"text": "Tempelkan soal terlebih dahulu."})
            items = parse_text(text)
            if not items:
                raise ValidationError(
                    {"text": 'Tidak ada soal yang dikenali. Awali setiap soal dengan nomor, mis. "1."'}
                )
        else:
            items = parse_excel(request.FILES.get("file"))
        rows = prepare(assessment, request, items, zip_images, image_errors)
        return import_response(preview(rows), is_dry_run(request), lambda: save_imported(rows, zip_images))

    @action(detail=True, url_path="copy-targets", permission_classes=[IsTeacher])
    def copy_targets(self, request, pk=None):
        """Kelas lain (mapel sama, sekolah ini) tujuan Salin ke Kelas Lain; `exam_event` = acara ujian
        ikut tersalin ke kelas itu."""
        assessment = self.get_object()
        event = assessment.exam_event
        targets = copy_targets(assessment.teaching_assignment, active_school(request))
        classrooms = {
            ta.id: ta.classroom
            for ta in TeachingAssignment.objects.filter(
                pk__in=[t["teaching_assignment"] for t in targets]
            ).select_related("classroom")
        }
        for target in targets:
            classroom = classrooms[target["teaching_assignment"]]
            target["grade"] = classroom.grade
            target["exam_event"] = bool(event and sharing.event_covers(event, classroom))
        return Response(targets)

    @action(detail=True, methods=["post"], permission_classes=[IsTeacher])
    def copy(self, request, pk=None):
        """{targets: [id pengampu], due_at?} - salin asesmen (pengaturan + soal + gambar) ke kelas lain
        sebagai draf."""
        assessment = self.get_object()
        serializer = CopyAssessmentSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        allowed = {
            t["teaching_assignment"]
            for t in copy_targets(assessment.teaching_assignment, active_school(request))
        }
        chosen = list(dict.fromkeys(data["targets"]))
        if any(target_id not in allowed for target_id in chosen):
            raise ValidationError({"targets": "Kelas tujuan harus kelas lain dengan mapel yang sama."})
        due_at = data.get("due_at")
        if not due_at and assessment.due_at <= timezone.now():
            raise ValidationError({"due_at": "Tenggat asesmen asal sudah lewat. Isi tenggat baru."})
        targets = TeachingAssignment.objects.filter(pk__in=chosen).select_related("classroom")
        targets = sorted(targets, key=lambda ta: ta.classroom.name)
        copies = sharing.copy_assessment(assessment, targets, request.user, due_at)
        names = ", ".join(ta.classroom.name for ta in targets)
        detail = f"Asesmen disalin ke {names} sebagai draf."
        following = [copy.teaching_assignment.classroom.name for copy in copies if copy.scheduled_by_id]
        if following:
            detail += f" Jadwal {', '.join(following)} mengikuti Jadwal Ujian panitia."
        return Response(
            {"copied": len(copies), "detail": detail},
            status=status.HTTP_201_CREATED,
        )

    @action(detail=True, methods=["post"], permission_classes=[IsStudent])
    def start(self, request, pk=None):
        """Siswa mulai (atau melanjutkan) mengerjakan. Mengembalikan soal TANPA kunci jawaban."""
        assessment = self.get_object()
        from apps.materials.progress import ensure_content_unlocked  # hindari impor melingkar

        ensure_content_unlocked(request, "assessments", assessment.id)
        token = str(request.data.get("token", ""))
        remedial = str(request.data.get("remedial", "")).lower() in ("1", "true")
        attempt = start_attempt(assessment, request.user, token, remedial)
        check_device(attempt, device_of(request))
        if attempt.submitted_at:
            return self._my_attempt_response(attempt)
        return Response(
            {
                "attempt": attempt_summary(attempt),
                # Video mode latihan: checkpoint yang sudah diperiksa (dipulihkan setelah refresh).
                "checkpoints": checkpoint_feedback(attempt),
                "questions": self._student_questions(request, assessment, attempt),
                # Jawaban sementara di server, dipulihkan jika pindah perangkat / cache terhapus.
                "draft": attempt.draft_answers,
                "rules": {
                    "max_violations": assessment.max_violations,
                    "require_fullscreen": assessment.require_fullscreen,
                },
                "server_time": timezone.now(),
            }
        )

    def _student_questions(self, request, assessment, attempt):
        questions = list(assessment.questions.prefetch_related("images"))
        if assessment.shuffle_questions:
            questions = shuffle.question_order(questions, attempt.id)
        context = {"request": request, "seed": attempt.id, "shuffle_choices": assessment.shuffle_choices}
        return StudentQuestionSerializer(questions, many=True, context=context).data

    def _my_open_attempt(self, request):
        """Pengerjaan terbaru siswa (remedial jika ada). Yang sudah dikumpulkan ditolak/diabaikan oleh
        save_draft & record_violation."""
        attempt = latest_attempt(self.get_object(), request.user)
        if attempt is None:
            raise NotFound()
        check_device(attempt, device_of(request))
        return attempt

    @action(detail=True, methods=["post"], permission_classes=[IsStudent])
    def draft(self, request, pk=None):
        """Simpan jawaban sementara (otomatis beberapa detik sekali saat siswa mengerjakan)."""
        serializer = SubmitSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        attempt = save_draft(self._my_open_attempt(request), serializer.validated_data["answers"])
        # Batas waktu terbaru: bisa bertambah jika pengawas menambah waktu.
        return Response({"saved": True, "deadline": attempt.deadline, "server_time": timezone.now()})

    @action(detail=True, methods=["post"], permission_classes=[IsStudent])
    def checkpoint(self, request, pk=None):
        """Video interaktif mode latihan: periksa jawaban satu checkpoint (benar/salah + pembahasan).
        Jawaban yang sudah diperiksa dikunci dan ikut dinilai saat dikumpulkan."""
        result = check_checkpoint(
            self._my_open_attempt(request),
            request.data.get("question"),
            str(request.data.get("checkpoint", "")),
            request.data.get("response"),
        )
        return Response(result)

    @action(detail=True, methods=["post"], permission_classes=[IsStudent])
    def violation(self, request, pk=None):
        """Catat siswa keluar dari halaman ujian. Bisa memicu pengumpulan otomatis."""
        serializer = ViolationSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        attempt = record_violation(self._my_open_attempt(request), serializer.validated_data["kind"])
        if attempt.submitted_at:
            return self._my_attempt_response(attempt_with_answers().get(pk=attempt.pk))
        return Response({"attempt": attempt_summary(attempt)})

    @action(detail=True, methods=["post"], permission_classes=[IsStudent])
    def submit(self, request, pk=None):
        assessment = self.get_object()
        attempt = latest_attempt(assessment, request.user)
        if attempt is None:
            raise NotFound()
        check_device(attempt, device_of(request))
        serializer = SubmitSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        submit_attempt(attempt, serializer.validated_data["answers"])
        return self._my_attempt_response(attempt_with_answers().get(pk=attempt.pk))

    @action(detail=True, url_path="my-attempt", permission_classes=[IsStudent])
    def my_attempt(self, request, pk=None):
        assessment = self.get_object()
        attempt = (
            attempt_with_answers()
            .filter(assessment=assessment, student=request.user)
            .order_by("-number")
            .first()
        )
        if attempt is None:
            return Response({"attempt": None, "questions": []})
        if not attempt.submitted_at:
            return self.start(request, pk)
        return self._my_attempt_response(attempt)

    def _my_attempt_response(self, attempt):
        # Rincian (soal + jawaban + poin per soal) dan kunci baru dikirim setelah tenggat terakhir asesmen
        # ini dan kembarannya di kelas lain (`review_opens_at`). Sebelum itu siswa hanya menerima nilai
        # total, kecuali sekolah mengatur `ujian.rincian_hasil` = "langsung" (mis. untuk kuis latihan).
        # Kunci tetap hanya jika guru mengizinkan (`show_answers`).
        assessment = attempt.assessment
        assignment = assessment.teaching_assignment
        review_at = review_opens_at(assessment)
        past_due = timezone.now() > review_at
        instant = (
            get_setting(
                assignment.classroom.school,
                "ujian.rincian_hasil",
                classroom=assignment.classroom,
                subject=assignment.subject,
            )
            == "langsung"
        )
        show_review = past_due or instant
        reveal = assessment.show_answers and past_due
        attempts = Attempt.objects.filter(assessment=assessment, student=attempt.student)
        return Response(
            {
                "attempt": attempt_summary(attempt),
                "result": final_result(assessment, attempts, max_score_of(assessment)),
                "questions": (
                    answer_sheet(attempt, reveal_answers=reveal, request=self.request) if show_review else []
                ),
                "answers_revealed": reveal,
                "review_hidden": not show_review,
                "review_at": review_at,
            }
        )

    @action(detail=False, methods=["post"], permission_classes=[IsExamCommittee])
    def schedule(self, request):
        """Jadwal Ujian (panitia = admin): {assessments: [id], opens_at?, due_at?, duration_minutes?}."""
        serializer = ScheduleSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        assessments = self._school_assessments(request, data)
        return Response({"updated": apply_schedule(assessments, data, request.user)})

    @action(detail=False, methods=["post"], url_path="bulk-settings", permission_classes=[IsExamCommittee])
    def bulk_settings(self, request):
        """Jadwal Ujian: pengaturan ujian (KKM, remedial, kumpul otomatis, acak, kartu, pengawas, ...)
        sekaligus banyak asesmen: {assessments: [id], settings: {field: nilai}}."""
        ids = request.data.get("assessments")
        settings = request.data.get("settings")
        if not isinstance(ids, list) or not ids or not isinstance(settings, dict):
            raise ValidationError({"assessments": "Pilih asesmen dan pengaturannya."})
        assessments = self._school_assessments(request, {"assessments": ids})
        return Response({"updated": bulk_settings.apply_settings(request, assessments, settings)})

    @action(detail=False, url_path="schedule/import-template", permission_classes=[IsExamCommittee])
    def schedule_template(self, request):
        """Jadwal Ujian: template Excel berisi semua asesmen sekolah aktif + jadwal saat ini."""
        content = schedule_excel.build_template(request.user, active_school(request))
        return template_response(content, "Template Jadwal Ujian.xlsx")

    @action(detail=False, methods=["post"], url_path="schedule/import", permission_classes=[IsExamCommittee])
    def schedule_import(self, request):
        """Jadwal Ujian dari Excel: dry_run=true hanya memeriksa; simpan jika SEMUA baris benar."""
        rows, records = schedule_excel.parse(request, active_school(request), request.FILES.get("file"))
        return import_response(rows, is_dry_run(request), lambda: schedule_excel.save(records, request.user))

    @action(detail=False, methods=["post"], permission_classes=[IsExamCommittee])
    def publish(self, request):
        """Panitia (admin): {assessments: [id], publish: true/false} - terbitkan / jadikan draf sekaligus."""
        serializer = PublishSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        return Response({"updated": set_published(self._school_assessments(request, data), data["publish"])})

    def _school_assessments(self, request, data):
        """Asesmen terpilih, semuanya harus milik sekolah aktif."""
        ids = set(data["assessments"])
        assessments = list(
            school_assessments(active_school(request))
            .filter(pk__in=ids)
            .select_related("teaching_assignment__classroom__school")
            .prefetch_related("questions")
        )
        if len(assessments) != len(ids):
            raise ValidationError({"assessments": "Ada asesmen yang tidak ditemukan di sekolah ini."})
        return assessments

    @action(detail=False, url_path="question-collection", permission_classes=[IsExamCommittee])
    def question_collection(self, request):
        """Rekap Soal Guru (panitia): kelas-mapel yang soal asesmennya sudah / belum disiapkan guru.
        `?q=` kata di judul (mis. SAS), `?year=` tahun ajaran (bawaan = terbaru)."""
        params = request.query_params
        return Response(
            exam_recap.question_collection(active_school(request), params.get("year"), params.get("q", ""))
        )

    @action(detail=False, url_path="remedial-list", permission_classes=[IsExamCommittee])
    def remedial_list(self, request):
        """Daftar Siswa Remedial (panitia): siswa di bawah KKM yang masih punya kesempatan remedial."""
        params = request.query_params
        return Response(
            exam_recap.remedial_list(active_school(request), params.get("year"), params.get("q", ""))
        )

    @action(detail=False, permission_classes=[IsExamCommittee])
    def participation(self, request):
        """Rekap Peserta Ujian (panitia): siswa yang ikut / belum ikut setiap asesmen terbit."""
        params = request.query_params
        return Response(
            exam_recap.participation(active_school(request), params.get("year"), params.get("q", ""))
        )

    @action(detail=False, permission_classes=[IsExamCommittee])
    def readiness(self, request):
        """Kesiapan Ujian (panitia): per kelas-mapel yang ujian pada `?date=YYYY-MM-DD` (bawaan hari ini),
        asesmen terbitnya, soal/kunci, jam vs sesi kelas, dan masalahnya. `?q=` kata judul, `?year=`."""
        params = request.query_params
        raw = params.get("date")
        try:
            day = date.fromisoformat(raw) if raw else timezone.localdate()
        except ValueError:
            raise ValidationError({"date": "Format tanggal harus YYYY-MM-DD."})
        return Response(
            readiness.exam_readiness(active_school(request), day, params.get("year"), params.get("q", ""))
        )

    @action(detail=False, url_path="exam-documents", permission_classes=[IsExamCommittee])
    def documents(self, request):
        """Dokumen ujian (panitia): ruang ujian per sesi pada `?date=` (bawaan hari ini) + daftar siswa,
        kehadiran, dan pengawas, untuk Daftar Hadir, Berita Acara, Daftar Siswa per Lab. `?q=`, `?year=`,
        `?type=` main (bawaan) / makeup (susulan) / remedial: hanya siswa yang wajib ikut."""
        params = request.query_params
        raw = params.get("date")
        try:
            day = date.fromisoformat(raw) if raw else timezone.localdate()
        except ValueError:
            raise ValidationError({"date": "Format tanggal harus YYYY-MM-DD."})
        kind = params.get("type") or exam_followups.MAIN
        if kind not in exam_followups.DOCUMENT_TYPES:
            raise ValidationError({"type": "Jenis ujian harus main, makeup, atau remedial."})
        return Response(
            exam_followups.documents(
                active_school(request), day, params.get("year"), params.get("q", ""), kind
            )
        )

    @action(detail=False, url_path="question-bank", permission_classes=[IsExamCommittee])
    def question_bank(self, request):
        """Bank Soal (panitia): paket soal semua asesmen sekolah + ringkasan tingkat kesukaran.
        `?q=` kata di judul, `?year=` tahun ajaran (bawaan = terbaru)."""
        params = request.query_params
        return Response(
            question_bank.question_bank(active_school(request), params.get("year"), params.get("q", ""))
        )

    def _bank_assessment(self, request, package):
        return get_object_or_404(
            school_assessments(active_school(request)).select_related(
                "teaching_assignment__subject", "teaching_assignment__classroom__school"
            ),
            pk=package,
        )

    @action(detail=False, url_path=r"question-bank/(?P<package>\d+)", permission_classes=[IsExamCommittee])
    def question_bank_detail(self, request, package=None):
        """Isi satu paket soal (kunci, gambar) + analisis butir: kesukaran, daya beda, sebaran jawaban."""
        return Response(question_bank.package_detail(self._bank_assessment(request, package)))

    @action(
        detail=False,
        url_path=r"question-bank/(?P<package>\d+)/export",
        permission_classes=[IsExamCommittee],
    )
    def question_bank_export(self, request, package=None):
        """Unduh paket soal (Excel): lembar Soal format template impor + lembar Analisis."""
        assessment = self._bank_assessment(request, package)
        detail = question_bank.package_detail(assessment)
        content = question_bank.package_xlsx(detail, list(assessment.questions.all()))
        name = f"Bank Soal {detail['subject']['name']} - {detail['title']} {detail['academic_year']}"
        name = "".join(ch for ch in name if ch not in '\\/:*?"<>|').strip()[:120]
        return template_response(content, f"{name}.xlsx")

    @action(
        detail=False,
        url_path=r"question-bank/(?P<package>\d+)/word",
        permission_classes=[IsExamCommittee],
    )
    def question_bank_word(self, request, package=None):
        """Unduh paket soal (Word). Bawaan berkunci (bisa diimpor lagi); `?kunci=0` = versi siswa tanpa kunci."""
        assessment = self._bank_assessment(request, package)
        detail = question_bank.package_detail(assessment)
        show_key = request.query_params.get("kunci") != "0"
        questions = list(assessment.questions.prefetch_related("images"))
        content = question_bank_word.package_docx(detail, questions, show_key=show_key)
        name = question_bank_word.safe_filename(
            f"Soal {detail['subject']['name']} - {detail['title']} {detail['academic_year']}"
            + ("" if show_key else " (tanpa kunci)")
        )
        response = HttpResponse(content, content_type=DOCX_CONTENT_TYPE)
        response["Content-Disposition"] = f'attachment; filename="{name}.docx"'
        return response

    @action(detail=False, permission_classes=[IsAdminOrTeacher])
    def proctoring(self, request):
        """Menu Pengawasan Ujian: asesmen yang boleh diawasi user ini (tenggat 3 hari terakhir & mendatang)."""
        return Response(proctoring.proctoring_list(request.user, active_school(request)))

    @action(detail=False, url_path="proctor-options", permission_classes=[IsAdminOrTeacher])
    def proctor_options(self, request):
        """Pilihan guru pengawas di form asesmen: semua guru aktif sekolah ini."""
        teachers = proctor_options(active_school(request))
        return Response([{"id": t.id, "full_name": t.full_name} for t in teachers])

    @action(detail=True, permission_classes=[IsAdminOrTeacher])
    def monitor(self, request, pk=None):
        """Panel pengawas: keadaan setiap siswa saat ini (dibaca ulang berkala oleh halaman guru)."""
        return Response(proctoring.monitor(self.get_object()))

    @action(detail=True, methods=["post"], permission_classes=[IsAdminOrTeacher])
    def proctor(self, request, pk=None):
        """{action: add_time|reopen|reset, students: [id], minutes} - tindakan pengawas."""
        assessment = self.get_object()
        ids = request.data.get("students")
        if not isinstance(ids, list) or not ids:
            raise ValidationError({"students": "Pilih siswa."})
        students = list(
            assessment.teaching_assignment.classroom.students.filter(
                pk__in=[i for i in ids if str(i).isdigit()]
            )
        )
        if len(students) != len(set(ids)):
            raise ValidationError({"students": "Ada siswa yang bukan anggota kelas ini."})
        messages, errors = [], []
        for student in students:
            try:
                messages.append(
                    proctoring.apply(
                        assessment,
                        student,
                        request.data.get("action"),
                        request.data.get("minutes"),
                        request.user,
                    )
                )
            except ValidationError:
                if len(students) == 1:
                    raise
                errors.append(student.full_name)
        detail = " ".join(messages) if len(messages) <= 3 else f"Berhasil untuk {len(messages)} siswa."
        if errors:
            detail += f" Dilewati: {', '.join(errors)}."
        return Response({"detail": detail, "done": len(messages)})

    @action(detail=True, permission_classes=[IsAdminOrTeacher])
    def results(self, request, pk=None):
        """Rekap: setiap siswa di kelas beserta status & nilai pengerjaannya."""
        rows, _ = results_rows(self.get_object())
        data = []
        for row in rows:
            student, attempts = row["student"], row["attempts"]
            data.append(
                {
                    "student": {"id": student.id, "full_name": student.full_name, "nis": student.nis},
                    # Pengerjaan terbaru (remedial jika ada) + riwayat semua percobaan.
                    "attempt": attempt_summary(attempts[-1]) if attempts else None,
                    "attempts": [attempt_summary(a) for a in attempts],
                    "result": row["result"],
                }
            )
        return Response(data)

    @action(detail=True, url_path="results-export", permission_classes=[IsAdminOrTeacher])
    def results_export(self, request, pk=None):
        """Unduh rekap nilai. `?file=xlsx` (bawaan) atau `?file=csv`.

        Parameter bernama `file`, bukan `format`, karena `format` dipakai DRF untuk memilih renderer.
        """
        assessment = self.get_object()
        kind = request.query_params.get("file", "xlsx")
        if kind == "csv":
            response = HttpResponse(results_csv(assessment), content_type="text/csv; charset=utf-8")
        elif kind == "xlsx":
            response = HttpResponse(results_xlsx(assessment), content_type=XLSX_CONTENT_TYPE)
        else:
            raise ValidationError({"file": "Pilih xlsx atau csv."})
        response["Content-Disposition"] = f'attachment; filename="{export_filename(assessment, kind)}"'
        return response


class QuestionViewSet(viewsets.ModelViewSet):
    """Kelola soal (khusus guru pengampu). Terkunci setelah ada siswa yang mulai mengerjakan."""

    serializer_class = QuestionSerializer
    permission_classes = [IsTeacher]
    filterset_fields = ["assessment"]
    pagination_class = None

    def get_queryset(self):
        return Question.objects.filter(
            assessment__teaching_assignment__in=team_assignments_for_request(self.request)
        ).prefetch_related("images")

    def perform_destroy(self, instance):
        ensure_editable(instance.assessment)
        instance.delete()

    @action(detail=True, methods=["post", "delete"])
    def images(self, request, pk=None):
        """Pasang (POST: slot, index, file) atau hapus (DELETE ?slot=&index=) gambar soal.
        slot: stimulus | question | choice (index = nomor pilihan, 0 = A)."""
        question = self.get_object()
        ensure_editable(question.assessment)
        params = request.data if request.method == "POST" else request.query_params
        slot = params.get("slot")
        raw_index = str(params.get("index") or 0)
        index = int(raw_index) if raw_index.isdigit() else -1
        if slot not in ImageSlot.values:
            raise ValidationError({"slot": "Letak gambar harus stimulus, question, choice, atau video."})
        if slot == ImageSlot.VIDEO:
            return self._video(request, question)
        if slot != ImageSlot.CHOICE:
            index = 0
        elif not 0 <= index < interactive.choice_count(question):
            raise ValidationError({"index": "Nomor pilihan tidak ada pada soal ini."})
        if request.method == "DELETE":
            question.images.filter(slot=slot, index=index).delete()
            return Response(status=204)
        file = request.FILES.get("file")
        if file is None:
            raise ValidationError({"file": "Pilih file gambar."})
        data = file.read()
        error = image_error(file.name, data)
        if error:
            raise ValidationError({"file": error})
        save_image(question, slot, index, file.name, data)
        # Ambil ulang: daftar gambar hasil prefetch di objek lama belum memuat gambar baru.
        return Response(self.get_serializer(self.get_queryset().get(pk=question.pk)).data)

    def _video(self, request, question):
        """File video soal video interaktif (sumber "file"). Disimpan langsung tanpa dibaca utuh ke memori."""
        if question.kind != QuestionKind.INTERACTIVE_VIDEO or question.content.get("source") != "file":
            raise ValidationError({"slot": "Video hanya untuk soal video interaktif bersumber file."})
        if request.method == "DELETE":
            question.images.filter(slot=ImageSlot.VIDEO).delete()
            return Response(status=204)
        file = request.FILES.get("file")
        if file is None:
            raise ValidationError({"file": "Pilih file video."})
        head = file.read(16)
        file.seek(0)
        error = video_error(file.name, head, file.size)
        if error:
            raise ValidationError({"file": error})
        question.images.filter(slot=ImageSlot.VIDEO).delete()
        video = QuestionImage(question=question, slot=ImageSlot.VIDEO, original_filename=file.name[:255])
        video.file.save(file.name, file, save=False)
        video.save()
        return Response(self.get_serializer(self.get_queryset().get(pk=question.pk)).data)


class AttemptViewSet(viewsets.GenericViewSet):
    """Detail pengerjaan untuk guru (lengkap dengan kunci) dan penilaian esai."""

    permission_classes = [IsAdminOrTeacher]

    def get_queryset(self):
        queryset = attempt_with_answers().filter(
            assessment__teaching_assignment__classroom__school=active_school(self.request)
        )
        if self.request.user.role == Role.TEACHER:
            queryset = queryset.filter(
                assessment__teaching_assignment__in=team_assignments_for_request(self.request)
            )
        return queryset

    def retrieve(self, request, pk=None):
        attempt = self.get_object()
        return Response(
            {
                "student": {"id": attempt.student.id, "full_name": attempt.student.full_name},
                "assessment": {"id": attempt.assessment.id, "title": attempt.assessment.title},
                "attempt": attempt_summary(attempt),
                "questions": answer_sheet(attempt, reveal_answers=True, include_key=True, request=request),
                "events": [
                    {"kind": e.kind, "label": e.get_kind_display(), "created_at": e.created_at}
                    for e in attempt.events.all()
                ],
            }
        )

    @action(detail=True, methods=["patch"], permission_classes=[IsTeacher])
    def grade(self, request, pk=None):
        attempt = self.get_object()
        serializer = GradeSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        grade_answers(attempt, serializer.validated_data["grades"])
        return self.retrieve(request, pk)


class AssessmentImageView(APIView):
    """Kirim gambar soal. Siswa baru bisa melihatnya setelah mulai mengerjakan asesmen itu."""

    def get(self, request, pk):
        image = get_object_or_404(QuestionImage.objects.select_related("question__assessment"), pk=pk)
        assessment = image.question.assessment
        school = active_school(request)
        # Panitia ujian (Bank Soal) boleh melihat gambar soal semua asesmen sekolah.
        allowed = assessments_for(request.user, school) | (
            school_assessments(school) if request_is_committee(request) else Assessment.objects.none()
        )
        if not allowed.filter(pk=assessment.pk).exists():
            raise NotFound()
        if (
            request.user.role == Role.STUDENT
            and not assessment.attempts.filter(student=request.user).exists()
        ):
            raise NotFound()
        response = file_response(image.file, image.original_filename or "gambar")
        response["Cache-Control"] = "private, max-age=3600"
        return response


class AssessmentVideoView(APIView):
    """Putar video soal lewat alamat bertanda tangan (lihat videos.py). Hak akses pengguna pemilik
    token dicek ulang: guru/admin sesuai asesmennya, siswa hanya setelah mulai mengerjakan."""

    authentication_classes = []
    permission_classes = [AllowAny]

    def get(self, request, pk):
        video = get_object_or_404(
            QuestionImage.objects.select_related("question__assessment__teaching_assignment__classroom"),
            pk=pk,
            slot=ImageSlot.VIDEO,
        )
        try:
            user_id = read_token(request.query_params.get("t", ""), video.id)
        except signing.BadSignature:
            raise PermissionDenied("Alamat video sudah kedaluwarsa. Muat ulang halaman.")
        user = User.objects.filter(pk=user_id, is_active=True).first()
        assessment = video.question.assessment
        school = assessment.teaching_assignment.classroom.school
        if user is None or not assessments_for(user, school).filter(pk=assessment.pk).exists():
            raise NotFound()
        if user.role == Role.STUDENT and not assessment.attempts.filter(student=user).exists():
            raise NotFound()
        return ranged_response(request, video.file, video.original_filename)
