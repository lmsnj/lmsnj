from decimal import Decimal

from django.utils import timezone
from rest_framework import serializers

from apps.academics.models import TeachingAssignment
from apps.academics.selectors import team_assignments_for_request
from apps.accounts.models import Role, User
from apps.exams.committee import acts_as_teacher
from apps.exams.models import ExamEvent
from apps.school_settings.services import SettingReader
from apps.schools.context import active_school

from . import interactive
from .images import images_data
from .models import INTERACTIVE_KINDS, Assessment, ImageSlot, Question, QuestionKind, ViolationKind
from .results import final_result, max_score_of
from .services import ensure_editable, ensure_publishable, schedule_errors, teacher_may_publish
from .sharing import event_covers
from .shuffle import choice_order

MAX_CHOICES = 6
DEFAULT_CATEGORY_LABELS = ["Benar", "Salah"]


def is_index_list(value):
    """Daftar bilangan bulat >= 0 (bool tidak dihitung sebagai angka)."""
    return isinstance(value, list) and all(
        isinstance(v, int) and not isinstance(v, bool) and v >= 0 for v in value
    )


def checked_choices(choices, with_image, kind):
    """Periksa daftar pilihan (atau pernyataan untuk soal kategori). Pilihan bergambar boleh tanpa teks."""
    if not isinstance(choices, list) or not all(isinstance(c, str) for c in choices):
        raise serializers.ValidationError({"choices": "Pilihan harus berupa daftar teks."})
    choices = [c.strip() for c in choices]
    empty = [i for i, c in enumerate(choices) if not c and i not in with_image]
    if kind == QuestionKind.CATEGORY:
        if not 1 <= len(choices) <= MAX_CHOICES or empty:
            raise serializers.ValidationError({"choices": f"Isi 1 sampai {MAX_CHOICES} pernyataan."})
    elif not 2 <= len(choices) <= MAX_CHOICES or empty:
        raise serializers.ValidationError(
            {"choices": f"Isi 2 sampai {MAX_CHOICES} pilihan. Pilihan tanpa teks harus diberi gambar."}
        )
    return choices


def attempt_summary(attempt):
    """Ringkasan pengerjaan (dipakai siswa dan guru)."""
    if attempt is None:
        return None
    points = [a.points for a in attempt.answers.all()]
    auto_score = sum((p for p in points if p is not None), Decimal(0))
    if attempt.submitted_at:
        status = "graded" if attempt.score is not None else "submitted"
    else:
        status = "in_progress"
    return {
        "id": attempt.id,
        "number": attempt.number,
        "status": status,
        "started_at": attempt.started_at,
        "deadline": attempt.deadline,
        "submitted_at": attempt.submitted_at,
        "is_late": attempt.is_late,
        "score": float(attempt.score) if attempt.score is not None else None,
        # Nilai sementara (pilihan ganda + esai yang sudah dinilai), sebelum semua esai dinilai.
        "auto_score": float(auto_score),
        "ungraded": points.count(None),
        "violation_count": attempt.violation_count,
        "auto_submitted": attempt.auto_submitted,
    }


class QuestionSerializer(serializers.ModelSerializer):
    """Soal versi GURU (berisi kunci jawaban). Jangan pernah dipakai untuk siswa."""

    assessment = serializers.PrimaryKeyRelatedField(queryset=Assessment.objects.none())
    images = serializers.SerializerMethodField()
    # Nomor pilihan yang akan diberi gambar: pilihan tersebut boleh tanpa teks (pilihan bergambar).
    image_choices = serializers.ListField(
        child=serializers.IntegerField(min_value=0), write_only=True, required=False
    )
    # Soal interaktif boleh tanpa pertanyaan (diisi petunjuk bawaan); soal lain wajib (dicek di validate).
    text = serializers.CharField(required=False, allow_blank=True)
    # Soal interaktif: rancangan guru (kalimat [[...]], pasangan, checkpoint). Dibaca lagi lewat
    # to_representation dari answer_key["spec"].
    spec = serializers.JSONField(required=False, write_only=True)
    content = serializers.SerializerMethodField()
    key = serializers.SerializerMethodField()

    class Meta:
        model = Question
        fields = [
            "id",
            "assessment",
            "order",
            "kind",
            "group",
            "stimulus",
            "text",
            "text_direction",
            "points",
            "scoring_mode",
            "choices",
            "correct_choice",
            "correct_choices",
            "category_labels",
            "images",
            "image_choices",
            "spec",
            "content",
            "key",
        ]

    def get_images(self, obj):
        return images_data(obj)

    def get_content(self, obj):
        if obj.kind not in INTERACTIVE_KINDS:
            return None
        return interactive.teacher_content(obj, user=getattr(self.context.get("request"), "user", None))

    def get_key(self, obj):
        return interactive.key_display(obj) if obj.kind in INTERACTIVE_KINDS and obj.answer_key else None

    def to_representation(self, instance):
        data = super().to_representation(instance)
        data["spec"] = instance.answer_key.get("spec") if instance.kind in INTERACTIVE_KINDS else None
        return data

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        request = self.context.get("request")
        if request is not None:
            self.fields["assessment"].queryset = Assessment.objects.filter(
                teaching_assignment__in=team_assignments_for_request(request)
            )

    def validate_assessment(self, value):
        if self.instance and value != self.instance.assessment:
            raise serializers.ValidationError("Soal tidak bisa dipindah ke asesmen lain.")
        return value

    def validate_group(self, value):
        return value.strip()

    def validate(self, attrs):
        assessment = attrs.get("assessment") or self.instance.assessment
        ensure_editable(assessment)

        def current(field, default):
            return attrs.get(field, getattr(self.instance, field, default))

        kind = current("kind", QuestionKind.CHOICE)
        with_image = set(attrs.pop("image_choices", []) or [])
        if self.instance:
            with_image |= set(
                self.instance.images.filter(slot=ImageSlot.CHOICE).values_list("index", flat=True)
            )
        if kind in INTERACTIVE_KINDS:
            return self.validate_interactive(attrs, kind, with_image, current)
        attrs.pop("spec", None)
        if not str(current("text", "")).strip():
            raise serializers.ValidationError({"text": "Pertanyaan wajib diisi."})
        attrs.update(content={}, answer_key={})
        if kind == QuestionKind.ESSAY:
            attrs.update(choices=[], correct_choice=None, correct_choices=[], category_labels=[])
            return attrs

        choices = checked_choices(current("choices", []), with_image, kind)
        attrs["choices"] = choices
        if kind == QuestionKind.CHOICE:
            correct = current("correct_choice", None)
            if correct is None or correct >= len(choices):
                raise serializers.ValidationError(
                    {"correct_choice": "Tandai satu pilihan sebagai jawaban benar."}
                )
            attrs.update(correct_choices=[], category_labels=[])
        elif kind == QuestionKind.MULTIPLE:
            correct = current("correct_choices", [])
            if not is_index_list(correct) or len(set(correct)) < 2 or max(correct) >= len(choices):
                raise serializers.ValidationError(
                    {"correct_choices": "Tandai minimal dua pilihan sebagai jawaban benar."}
                )
            attrs.update(correct_choices=sorted(set(correct)), correct_choice=None, category_labels=[])
        else:
            labels = current("category_labels", []) or DEFAULT_CATEGORY_LABELS
            labels = [str(label).strip() for label in labels] if isinstance(labels, list) else []
            if len(labels) != 2 or not all(labels) or any(len(label) > 30 for label in labels):
                raise serializers.ValidationError(
                    {"category_labels": "Isi dua label jawaban, mis. Benar dan Salah (maks. 30 huruf)."}
                )
            correct = current("correct_choices", [])
            if not is_index_list(correct) or len(correct) != len(choices) or any(c > 1 for c in correct):
                raise serializers.ValidationError(
                    {"correct_choices": "Tentukan jawaban benar untuk setiap pernyataan."}
                )
            attrs.update(category_labels=labels, correct_choices=correct, correct_choice=None)
        return attrs

    def validate_interactive(self, attrs, kind, with_image, current):
        """Soal interaktif: bangun content + answer_key dari spec (lihat interactive.py)."""
        if not str(current("text", "")).strip():
            attrs["text"] = interactive.DEFAULT_TEXT[kind]
        attrs.update(choices=[], correct_choice=None, correct_choices=[], category_labels=[])
        spec = attrs.pop("spec", None)
        if spec is None:
            # Mis. hanya mengubah urutan soal: isi soal tidak dibangun ulang (id pilihan tetap).
            if self.instance and self.instance.kind == kind and self.instance.answer_key:
                return attrs
            raise serializers.ValidationError({"spec": "Lengkapi isi soal terlebih dahulu."})
        _, content, key, total = interactive.build(kind, spec, image_options=with_image)
        attrs.update(content=content, answer_key=key)
        if total is not None:
            # Video interaktif: poin soal = jumlah poin semua checkpoint.
            attrs["points"] = total
        return attrs

    def update(self, instance, validated_data):
        instance = super().update(instance, validated_data)
        # Gambar milik pilihan yang sudah dihapus ikut dihapus (juga video jika tidak dipakai lagi).
        instance.images.filter(slot=ImageSlot.CHOICE, index__gte=interactive.choice_count(instance)).delete()
        if instance.kind != QuestionKind.INTERACTIVE_VIDEO or instance.content.get("source") != "file":
            instance.images.filter(slot=ImageSlot.VIDEO).delete()
        return instance


class StudentQuestionSerializer(serializers.ModelSerializer):
    """Soal versi SISWA: tanpa kunci jawaban (answer_key tidak pernah ikut).

    context: `seed` (id pengerjaan, untuk mengacak pilihan soal interaktif) dan `request`."""

    images = serializers.SerializerMethodField()
    content = serializers.SerializerMethodField()
    choice_order = serializers.SerializerMethodField()

    class Meta:
        model = Question
        fields = [
            "id",
            "order",
            "kind",
            "group",
            "stimulus",
            "text",
            "text_direction",
            "points",
            "scoring_mode",
            "choices",
            "category_labels",
            "images",
            "content",
            "choice_order",
        ]

    def get_choice_order(self, obj):
        """Urutan tampil pilihan PG (context `shuffle_choices`); None = urutan asli."""
        if not self.context.get("shuffle_choices"):
            return None
        return choice_order(obj, self.context.get("seed", 0))

    def get_images(self, obj):
        data = images_data(obj)
        if obj.kind in INTERACTIVE_KINDS:
            # Gambar pilihan sudah ada di dalam content (urutan aslinya bisa membocorkan kunci).
            data["choices"] = []
            data.pop("video", None)
        return data

    def get_content(self, obj):
        if obj.kind not in INTERACTIVE_KINDS:
            return None
        return interactive.student_content(
            obj, self.context.get("seed", 0), user=getattr(self.context.get("request"), "user", None)
        )


def proctor_options(school):
    """Guru yang boleh dipilih sebagai pengawas: guru aktif sekolah itu."""
    if school is None:
        return User.objects.none()
    return User.objects.filter(role=Role.TEACHER, schools=school, is_active=True).order_by("full_name")


COMMITTEE_LOCKED = (
    "Asesmen ini diatur panitia/admin lewat Jadwal Ujian. Guru hanya bisa melihat infonya; "
    "hubungi panitia untuk mengubahnya."
)


class AssessmentSerializer(serializers.ModelSerializer):
    teaching_assignment = serializers.PrimaryKeyRelatedField(queryset=TeachingAssignment.objects.none())
    subject_id = serializers.IntegerField(source="teaching_assignment.subject_id", read_only=True)
    subject_name = serializers.CharField(source="teaching_assignment.subject.name", read_only=True)
    classroom_name = serializers.CharField(source="teaching_assignment.classroom.name", read_only=True)
    classroom_grade = serializers.CharField(source="teaching_assignment.classroom.grade", read_only=True)
    is_past_due = serializers.BooleanField(read_only=True)
    is_open = serializers.BooleanField(read_only=True)
    question_count = serializers.IntegerField(read_only=True, default=0)
    max_score = serializers.IntegerField(read_only=True, default=0)
    submitted_count = serializers.IntegerField(read_only=True, default=0)
    needs_grading_count = serializers.IntegerField(read_only=True, default=0)
    student_count = serializers.IntegerField(read_only=True, default=0)
    locked = serializers.SerializerMethodField()
    my_attempt = serializers.SerializerMethodField()
    my_result = serializers.SerializerMethodField()
    locked_by_material = serializers.SerializerMethodField()
    exam_event = serializers.PrimaryKeyRelatedField(
        queryset=ExamEvent.objects.all(), allow_null=True, required=False
    )
    exam_event_name = serializers.CharField(source="exam_event.name", read_only=True, default=None)
    proctors = serializers.PrimaryKeyRelatedField(queryset=User.objects.none(), many=True, required=False)
    proctor_names = serializers.SerializerMethodField()
    # Aturan ujian.penerbit: false = hanya panitia/admin yang menerbitkan (guru menyiapkan draf).
    publish_by_teacher = serializers.SerializerMethodField()
    # Jadwal diatur panitia lewat Jadwal Ujian: guru hanya melihat jam dibuka, tenggat, durasi.
    schedule_locked = serializers.SerializerMethodField()
    scheduled_by_name = serializers.CharField(source="scheduled_by.full_name", read_only=True, default=None)

    class Meta:
        model = Assessment
        fields = [
            "id",
            "teaching_assignment",
            "subject_id",
            "subject_name",
            "classroom_name",
            "classroom_grade",
            "title",
            "instructions",
            "opens_at",
            "due_at",
            "duration_minutes",
            "show_answers",
            "shuffle_questions",
            "shuffle_choices",
            "lock_device",
            "max_violations",
            "require_fullscreen",
            "passing_score",
            "remedial_attempts",
            "remedial_due_at",
            "remedial_opens_at",
            "exam_event",
            "exam_event_name",
            "proctors",
            "proctor_names",
            "is_published",
            "publish_by_teacher",
            "schedule_locked",
            "scheduled_by_name",
            "is_past_due",
            "is_open",
            "question_count",
            "max_score",
            "submitted_count",
            "needs_grading_count",
            "student_count",
            "locked",
            "my_attempt",
            "my_result",
            "locked_by_material",
            "created_at",
        ]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        request = self.context.get("request")
        if request is not None:
            # Kelas-mapel tim guru ini (rekan setim boleh mengubah asesmen buatan rekannya).
            self.fields["teaching_assignment"].queryset = team_assignments_for_request(request)
            if request.user.role == Role.STUDENT:
                # Siswa tidak perlu tahu siapa pengawasnya.
                self.fields.pop("proctors")
                self.fields.pop("proctor_names")
            else:
                self.fields["proctors"].child_relation.queryset = proctor_options(active_school(request))

    def setting_reader(self, school):
        # Satu pembaca pengaturan per sekolah untuk seluruh daftar (context dipakai bersama).
        readers = self.context.setdefault("_setting_readers", {})
        if school.pk not in readers:
            readers[school.pk] = SettingReader(school)
        return readers[school.pk]

    def get_schedule_locked(self, obj):
        return obj.scheduled_by_id is not None

    def get_publish_by_teacher(self, obj):
        assignment = obj.teaching_assignment
        return teacher_may_publish(assignment, self.setting_reader(assignment.classroom.school))

    def get_proctor_names(self, obj):
        return [user.full_name for user in obj.proctors.all()]

    def get_locked(self, obj):
        # Hitungan dari annotate; untuk objek baru dibuat pasti belum ada pengerjaan.
        return bool(getattr(obj, "attempt_count", 0))

    def get_my_attempt(self, obj):
        # my_attempts diurutkan dari percobaan terbaru (lihat AssessmentViewSet.get_queryset).
        mine = getattr(obj, "my_attempts", None)
        return attempt_summary(mine[0]) if mine else None

    def get_locked_by_material(self, obj):
        from apps.materials.progress import locked_by_material

        return locked_by_material(self.context.get("request"), "assessments", obj.id)

    def get_my_result(self, obj):
        mine = getattr(obj, "my_attempts", None)
        return final_result(obj, mine, max_score_of(obj)) if mine is not None else None

    def check_exam_event(self, event, assignment):
        """Acara ujian harus milik sekolah, tahun ajaran, dan tingkat kelas asesmen ini."""
        if self.instance:
            assignment = self.instance.teaching_assignment
            if event != self.instance.exam_event and self.instance.attempts.exists():
                raise serializers.ValidationError(
                    {"exam_event": "Syarat kartu ujian tidak bisa diubah setelah ada siswa yang mengerjakan."}
                )
        if event is None or assignment is None:
            return
        classroom = assignment.classroom
        if not event_covers(event, classroom):
            raise serializers.ValidationError(
                {"exam_event": f"Kelas {classroom.name} tidak ikut acara ujian ini."}
            )

    def validate_teaching_assignment(self, value):
        if self.instance and value != self.instance.teaching_assignment:
            raise serializers.ValidationError("Asesmen tidak bisa dipindah ke kelas-mapel lain.")
        return value

    def validate_due_at(self, value):
        if self.instance is None and value <= timezone.now():
            raise serializers.ValidationError("Tenggat harus di masa yang akan datang.")
        return value

    def check_committee_lock(self, attrs):
        """Asesmen yang dijadwalkan panitia (scheduled_by): guru hanya melihat infonya. Isian yang dikirim
        ulang dengan nilai sama tetap boleh; perubahan apa pun ditolak."""
        request = self.context.get("request")
        if not (acts_as_teacher(request) and self.instance and self.instance.scheduled_by_id):
            return
        for field, new in attrs.items():
            current = getattr(self.instance, field)
            if field == "proctors":
                current, new = set(current.all()), set(new)
            if new != current:
                raise serializers.ValidationError(COMMITTEE_LOCKED)

    def validate(self, attrs):
        def value(field):
            return attrs.get(field, getattr(self.instance, field, None))

        self.check_committee_lock(attrs)

        if value("remedial_attempts") and value("passing_score") is None:
            raise serializers.ValidationError({"passing_score": "Isi KKM agar remedial bisa dipakai."})
        assignment = value("teaching_assignment")
        if assignment is not None and value("due_at"):
            # Menerbitkan lewat tombol Terbitkan = pesan di is_published; menyimpan form = di jam dibuka.
            publishing = bool(attrs.get("is_published"))
            errors = schedule_errors(
                assignment,
                value("opens_at"),
                value("due_at"),
                bool(value("is_published")),
                publish_key="is_published" if publishing else "opens_at",
            )
            if errors:
                raise serializers.ValidationError(errors)
        if value("remedial_due_at") and value("due_at") and value("remedial_due_at") < value("due_at"):
            raise serializers.ValidationError(
                {"remedial_due_at": "Tenggat remedial harus setelah tenggat utama."}
            )
        remedial_opens = value("remedial_opens_at")
        if remedial_opens and value("due_at"):
            last_due = value("remedial_due_at") or value("due_at")
            if remedial_opens >= last_due:
                raise serializers.ValidationError(
                    {"remedial_opens_at": "Jam remedial dibuka harus sebelum tenggat remedial."}
                )
        if "exam_event" in attrs:
            self.check_exam_event(attrs["exam_event"], attrs.get("teaching_assignment"))
        current = self.instance.is_published if self.instance else False
        request = self.context.get("request")
        changing = "is_published" in attrs and attrs["is_published"] != current
        if changing and acts_as_teacher(request) and not teacher_may_publish(assignment):
            raise serializers.ValidationError(
                {"is_published": "Asesmen diterbitkan oleh panitia/admin lewat menu Jadwal Ujian. "
                                 "Guru cukup menyiapkan draf."}  # fmt: skip
            )
        if attrs.get("is_published"):
            if self.instance is None:
                raise serializers.ValidationError(
                    {"is_published": "Simpan dulu, tambahkan soal, lalu terbitkan."}
                )
            ensure_publishable(self.instance)
        return attrs


class CopyAssessmentSerializer(serializers.Serializer):
    targets = serializers.ListField(child=serializers.IntegerField(), allow_empty=False, max_length=50)
    # Kosong = tenggat asal (wajib diisi jika tenggat asal sudah lewat).
    due_at = serializers.DateTimeField(required=False, allow_null=True)

    def validate_due_at(self, value):
        if value and value <= timezone.now():
            raise serializers.ValidationError("Tenggat harus di masa yang akan datang.")
        return value


class ScheduleSerializer(serializers.Serializer):
    """Jadwal ujian sekaligus banyak asesmen (panitia/admin). Field yang tidak dikirim = tidak diubah;
    `opens_at: null` = langsung bisa dikerjakan begitu terbit."""

    assessments = serializers.ListField(child=serializers.IntegerField(), allow_empty=False, max_length=500)
    opens_at = serializers.DateTimeField(required=False, allow_null=True)
    due_at = serializers.DateTimeField(required=False)
    duration_minutes = serializers.IntegerField(required=False, allow_null=True, min_value=5, max_value=300)
    # true = serahkan jadwal kembali ke guru (isian jadwal di form guru bisa diubah lagi).
    release = serializers.BooleanField(required=False, default=False)

    def validate_due_at(self, value):
        if value <= timezone.now():
            raise serializers.ValidationError("Tenggat harus di masa yang akan datang.")
        return value

    def validate(self, attrs):
        if not attrs["release"] and not {"opens_at", "due_at", "duration_minutes"} & attrs.keys():
            raise serializers.ValidationError(
                {"detail": "Isi jam dibuka, tenggat, atau durasi yang akan diubah."}
            )
        return attrs


class PublishSerializer(serializers.Serializer):
    """Panitia/admin: terbitkan (`publish: true`) atau jadikan draf banyak asesmen sekaligus."""

    assessments = serializers.ListField(child=serializers.IntegerField(), allow_empty=False, max_length=500)
    publish = serializers.BooleanField()


class SubmitAnswerSerializer(serializers.Serializer):
    question = serializers.IntegerField()
    choice = serializers.IntegerField(required=False, allow_null=True, min_value=0)
    # PG kompleks: pilihan yang dicentang. Kategori: indeks label per pernyataan (null = belum dijawab).
    choices = serializers.ListField(
        child=serializers.IntegerField(min_value=0, allow_null=True),
        required=False,
        default=list,
        max_length=MAX_CHOICES,
    )
    text = serializers.CharField(required=False, allow_blank=True, default="", max_length=10000)
    # Soal interaktif: jawaban per celah/pasangan/checkpoint (diperiksa di interactive.clean_response).
    response = serializers.JSONField(required=False, default=dict)
    # Tanda "ragu-ragu" dari siswa; hanya disimpan di jawaban sementara, tidak memengaruhi nilai.
    flagged = serializers.BooleanField(required=False, default=False)


class SubmitSerializer(serializers.Serializer):
    answers = SubmitAnswerSerializer(many=True)


class ViolationSerializer(serializers.Serializer):
    kind = serializers.ChoiceField(choices=ViolationKind.choices)


class GradeItemSerializer(serializers.Serializer):
    answer = serializers.IntegerField()
    points = serializers.DecimalField(max_digits=6, decimal_places=2, min_value=0)
    feedback = serializers.CharField(required=False, allow_blank=True, default="")


class GradeSerializer(serializers.Serializer):
    grades = GradeItemSerializer(many=True)


def answer_sheet(attempt, reveal_answers, include_key=False, request=None):
    """Soal + jawaban siswa. Kunci jawaban hanya disertakan jika `include_key` (guru) atau `reveal_answers`.

    Soal interaktif: `answer.result` = benar/salah per celah/pasangan/checkpoint (terlihat setelah
    dikumpulkan, setara dengan poin yang sudah terlihat), `key` = kunci (hanya jika dibuka)."""
    answers = {a.question_id: a for a in attempt.answers.all()}
    context = {"seed": attempt.id, "request": request}
    show_key = include_key or reveal_answers
    sheet = []
    for question in attempt.assessment.questions.all():
        answer = answers.get(question.id)
        item = StudentQuestionSerializer(question, context=context).data
        is_interactive = question.kind in INTERACTIVE_KINDS
        item["answer"] = (
            {
                "id": answer.id,
                "choice": answer.choice,
                "choices": answer.choices,
                "text": answer.text,
                "response": answer.response,
                "result": interactive.grade(question, answer.response)[1] if is_interactive else None,
                "points": float(answer.points) if answer.points is not None else None,
                "feedback": answer.feedback,
            }
            if answer
            else None
        )
        item["key_revealed"] = show_key
        item["correct_choice"] = question.correct_choice if show_key else None
        item["correct_choices"] = question.correct_choices if show_key else None
        item["key"] = interactive.key_display(question) if show_key and is_interactive else None
        sheet.append(item)
    return sheet
