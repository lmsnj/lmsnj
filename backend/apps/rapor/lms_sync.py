"""Ambil dari LMS (satu pintu data): jurusan, kelas, siswa, dan mapel yang sudah ada di LMS menjadi program
keahlian, rombel, buku induk + anggota rombel, dan struktur kurikulum rapor.

Tabel LMS hanya DIBACA. Aman diulang: data yang sudah ada dicocokkan (rombel lewat kelas LMS/nama, siswa lewat
akun/NIS/nama) lalu hanya isian yang masih kosong yang dilengkapi; isian yang sudah diubah di Rapor tidak ditimpa.
Pratinjau (dry run) menjalankan proses yang sama lalu membatalkannya, jadi hasilnya pasti sama dengan saat disimpan.
"""

import re

from django.db import transaction
from django.db.models import Max
from django.utils import timezone

from apps.academics.models import Classroom, TeachingAssignment
from apps.accounts.models import Role, User

from . import services
from . import students as student_rules
from .models import AcademicTerm, ClassGroup, ClassMember, Curriculum, Program, Student, SubjectGroup

# Fase Kurikulum Merdeka per tingkat (berlaku semua jenjang; tingkat lain = kosong, diisi manual).
PHASES = {"I": "A", "II": "A", "III": "B", "IV": "B", "V": "C", "VI": "C", "VII": "D", "VIII": "D", "IX": "D",
          "X": "E", "XI": "F", "XII": "F"}  # fmt: skip
SMALL_WORDS = {"dan", "atau", "di", "ke", "dari", "untuk", "the", "of"}
DEFAULT_GROUP = "Belum dikelompokkan"
LIST_LIMIT = 50


def academic_years(school):
    years = Classroom.objects.filter(school=school).values_list("academic_year", flat=True).distinct()
    return sorted(set(years), reverse=True)


def suggest_code(major):
    """Singkatan jurusan: nama pendek (satu kata, maks. 8 huruf) dipakai apa adanya, nama panjang = huruf awal
    kata selain kata sambung. "REKAYASA PERANGKAT LUNAK" -> RPL, sehingga sama dengan jurusan "RPL"."""
    words = re.findall(r"[A-Za-z0-9]+", major or "")
    if len(words) == 1 and len(words[0]) <= 8:
        return words[0].upper()
    return "".join(w[0] for w in words if w.lower() not in SMALL_WORDS).upper()[:20]


def nice_name(text):
    words = (text or "").split()
    return " ".join(
        w.lower() if i and w.lower() in SMALL_WORDS else w.capitalize() for i, w in enumerate(words)
    )


def majors(school, year):
    """[{major, code, program, classrooms}] untuk kelas di tahun ajaran itu (kode = program yang sudah ada jika
    namanya cocok, selain itu singkatan usulan)."""
    found = {}
    for room in Classroom.objects.filter(school=school, academic_year=year).order_by("name"):
        major = (room.major or "").strip()
        if major:
            found.setdefault(major, []).append(room.name)
    programs = list(Program.objects.filter(school=school))
    rows = []
    for major, rooms in sorted(found.items()):
        upper = major.upper()
        existing = next((p for p in programs if upper in {p.code.upper(), p.program_name.upper(),
                                                          p.concentration.upper()}), None)  # fmt: skip
        code = existing.code if existing else suggest_code(major)
        existing = existing or next((p for p in programs if p.code.upper() == code), None)
        rows.append(
            {"major": major, "code": code, "program": existing.id if existing else None, "classrooms": rooms}
        )
    return rows


class Result:
    def __init__(self):
        self.counts = {key: 0 for key in ("programs", "class_groups", "linked_groups", "students", "linked_students",
                                          "filled_nis", "members", "moved", "removed", "curricula", "terms")}  # fmt: skip
        self.notes = {key: [] for key in ("skipped_rooms", "no_nis", "nis_clash", "name_differs", "moved",
                                          "not_in_lms", "removed", "active_term")}  # fmt: skip

    def add(self, key, text):
        self.notes[key].append(text)

    def data(self):
        return {"counts": self.counts,
                "notes": {k: {"total": len(v), "items": v[:LIST_LIMIT]} for k, v in self.notes.items()}}  # fmt: skip


def run(school, year, codes=None, curricula=False, remove_missing=False, dry_run=True):
    """Jalankan sinkronisasi; `codes` = {jurusan LMS: kode program} (penggabungan jurusan kembar)."""
    with transaction.atomic():
        result = Result()
        rooms = list(
            Classroom.objects.filter(school=school, academic_year=year).select_related("homeroom_teacher")
        )
        _terms(school, year, result)
        programs = _programs(school, year, codes or {}, result)
        groups = _class_groups(school, year, rooms, programs, result)
        _students(school, year, groups, result, remove_missing)
        if curricula:
            _curricula(school, year, groups, result)
        if dry_run:
            transaction.set_rollback(True)
    return result.data()


def current_semester(year, today=None):
    """Semester tahun ajaran `year` yang sedang berjalan: Juli-Desember = Ganjil, Januari-Juni = Genap.
    Tanggal di luar tahun ajaran itu: sebelum -> Ganjil, sesudah -> Genap."""
    today = today or timezone.localdate()
    start = int(year[:4])
    if (today.year, today.month) >= (start + 1, 1):
        return 2
    return 1


def _terms(school, year, result):
    """Semester Ganjil & Genap tahun ajaran itu (tanpa semester, rombel tidak tampil di Nilai/Leger/Wali Kelas).
    Semester aktif dipindah ke semester yang sedang berjalan HANYA jika semester aktif sekarang tidak punya rombel
    (mis. salah tahun ajaran) atau belum ada; tanggal rapor ikut dipindah bila masih kosong."""
    terms = {}
    for semester in (1, 2):
        term, created = AcademicTerm.objects.get_or_create(
            school=school, academic_year=year, semester=semester
        )
        terms[semester] = term
        result.counts["terms"] += int(created)
    active = services.active_term(school)
    has_groups = (
        active and ClassGroup.objects.filter(school=school, academic_year=active.academic_year).exists()
    )
    if active is None or (active.academic_year != year and not has_groups):
        target = terms[current_semester(year)]
        if active and active.report_date and not target.report_date:
            target.report_date = active.report_date
            target.save(update_fields=["report_date"])
        services.activate_term(target)
        old = f" (sebelumnya {active})" if active else ""
        result.add("active_term", f"Semester aktif: {target}{old}.")


def _programs(school, year, codes, result):
    """{jurusan LMS: Program}; jurusan yang diberi kode sama digabung menjadi satu program."""
    by_code = {p.code.upper(): p for p in Program.objects.filter(school=school)}
    rows = majors(school, year)
    names = {}
    for row in rows:
        code = (codes.get(row["major"]) or row["code"]).strip().upper()[:20]
        row["code"] = code
        names.setdefault(code, []).append(row["major"])
    order = (Program.objects.filter(school=school).aggregate(m=Max("order"))["m"] or 0) + 1
    for code, majors_of_code in names.items():
        if code not in by_code:
            name = nice_name(max(majors_of_code, key=len))
            by_code[code] = Program.objects.create(school=school, code=code, program_name=name, concentration=name,
                                                   order=order)  # fmt: skip
            order += 1
            result.counts["programs"] += 1
    return {row["major"]: by_code[row["code"]] for row in rows}


def _class_groups(school, year, rooms, programs, result):
    """{id kelas LMS: ClassGroup}."""
    groups = {}
    for room in rooms:
        program = programs.get((room.major or "").strip())
        group = (ClassGroup.objects.filter(school=school, classroom=room).first()
                 or ClassGroup.objects.filter(school=school, academic_year=year, name=room.name).first())  # fmt: skip
        if group is None:
            if program is None:
                result.add("skipped_rooms", f"{room.name}: jurusan kelas di LMS kosong.")
                continue
            group = ClassGroup.objects.create(
                school=school, academic_year=year, name=room.name, grade=room.grade,
                phase=PHASES.get(room.grade, ""), program=program, homeroom_teacher=room.homeroom_teacher,
                classroom=room,
            )  # fmt: skip
            result.counts["class_groups"] += 1
        else:
            changed = []
            if group.classroom_id is None:
                group.classroom = room
                changed.append("classroom")
            if group.homeroom_teacher_id is None and room.homeroom_teacher_id:
                group.homeroom_teacher = room.homeroom_teacher
                changed.append("homeroom_teacher")
            if changed:
                group.save(update_fields=changed)
                result.counts["linked_groups"] += 1
        groups[room.id] = group
    return groups


def _match_student(school, account, taken):
    """Siswa buku induk untuk akun LMS: yang sudah terhubung, lalu yang belum terhubung dengan NIS sama, lalu
    yang belum terhubung dengan nama sama persis (hanya jika satu-satunya)."""
    linked = Student.objects.filter(school=school, user=account).first()
    if linked:
        return linked, False
    free = Student.objects.filter(school=school, user__isnull=True).exclude(pk__in=taken)
    if account.nis:
        by_nis = free.filter(student_rules.same_nis(account.nis)).first()
        if by_nis:
            return by_nis, True
    by_name = list(free.filter(full_name__iexact=account.full_name.strip())[:2])
    if len(by_name) == 1:
        return by_name[0], True
    return None, False


def _students(school, year, groups, result, remove_missing):
    start_year = int(year[:4])
    grades = list(school.grades)
    accounts = (User.objects.filter(role=Role.STUDENT, is_active=True, classroom_id__in=groups.keys())
                .order_by("full_name"))  # fmt: skip
    taken = set()
    wanted = {}  # id rombel -> set id siswa yang seharusnya ada (menurut LMS)
    for account in accounts:
        group = groups[account.classroom_id]
        student, link = _match_student(school, account, taken)
        nis = (account.nis or "").strip()
        if student is None:
            clash = (
                bool(nis)
                and Student.objects.filter(school=school).filter(student_rules.same_nis(nis)).exists()
            )
            if clash:
                result.add(
                    "nis_clash", f"{account.full_name}: NIS {nis} sudah dipakai siswa lain di buku induk."
                )
            student = Student.objects.create(
                school=school, user=account, full_name=account.full_name.strip(), nis="" if clash else nis,
                entry_year=start_year - grades.index(group.grade) if group.grade in grades else None,
            )  # fmt: skip
            result.counts["students"] += 1
        else:
            if link:
                student.user = account
                student.save(update_fields=["user"])
                result.counts["linked_students"] += 1
            if not student.nis and nis:
                if Student.objects.filter(school=school).filter(student_rules.same_nis(nis)).exists():
                    result.add(
                        "nis_clash", f"{account.full_name}: NIS {nis} sudah dipakai siswa lain di buku induk."
                    )
                else:
                    student.nis = nis
                    student.save(update_fields=["nis"])
                    result.counts["filled_nis"] += 1
            if student.full_name.strip().upper() != account.full_name.strip().upper():
                result.add("name_differs", f"{student.full_name} (buku induk) / {account.full_name} (LMS)")
        taken.add(student.id)
        if not student.nis:
            result.add("no_nis", f"{student.full_name} ({group.name})")
        _place(school, year, student, group, result)
        wanted.setdefault(group.id, set()).add(student.id)

    for group in groups.values():
        _tidy_members(group, wanted.get(group.id, set()), result, remove_missing)


def _place(school, year, student, group, result):
    """Masukkan siswa ke rombelnya; jika di LMS ia sudah pindah kelas, pindahkan dari rombel lama (baris lama
    tetap ada sebagai riwayat jika sudah ada nilai di sana, sama dengan Pindah Rombel)."""
    if ClassMember.objects.filter(class_group=group, student=student).exists():
        return
    for old in ClassMember.objects.filter(student=student, class_group__academic_year=year).select_related(
        "class_group"
    ):
        result.add("moved", f"{student.full_name}: {old.class_group.name} -> {group.name}")
        result.counts["moved"] += 1
        if not old.class_group.grades.filter(student=student).exists():
            old.delete()
    number = (group.members.aggregate(m=Max("number"))["m"] or 0) + 1
    ClassMember.objects.create(school=school, class_group=group, student=student, number=number)
    result.counts["members"] += 1


def _tidy_members(group, wanted, result, remove_missing):
    """Anggota yang tidak lagi ada di kelas LMS: dilaporkan; dikeluarkan jika diminta dan belum punya nilai."""
    extra = group.members.exclude(student_id__in=wanted).select_related("student")
    for member in extra:
        has_grades = group.grades.filter(student=member.student).exists()
        if remove_missing and not has_grades:
            result.add("removed", f"{member.student.full_name} ({group.name})")
            result.counts["removed"] += 1
            member.delete()
        else:
            reason = " – sudah punya nilai" if has_grades else ""
            result.add("not_in_lms", f"{member.student.full_name} ({group.name}){reason}")


def _curricula(school, year, groups, result):
    """Mapel yang diajarkan di kelas LMS (pengampu) -> struktur kurikulum program itu, semester ganjil & genap
    tingkatnya pada tahun ajaran itu (semester yang rapornya sudah Final dilewati). Hanya menambah mapel yang belum ada; kelompok baru = "Belum dikelompokkan" (atur sendiri).
    """
    grades = list(school.grades)
    default_group = None
    for room_id, group in groups.items():
        if group.grade not in grades:
            continue
        index = grades.index(group.grade)
        assignments = TeachingAssignment.objects.filter(classroom_id=room_id).select_related(
            "subject", "teacher"
        )
        for semester in (index * 2 + 1, index * 2 + 2):
            if services.final_groups(group.program, semester, year):
                continue
            existing = set(Curriculum.objects.filter(program=group.program, semester_number=semester, academic_year=year)
                           .values_list("subject_id", flat=True))  # fmt: skip
            order = (Curriculum.objects.filter(program=group.program, semester_number=semester, academic_year=year)
                     .aggregate(m=Max("order"))["m"] or 0)  # fmt: skip
            for assignment in sorted(assignments, key=lambda a: a.subject.name):
                if assignment.subject_id in existing:
                    continue
                if default_group is None:
                    default_group = (SubjectGroup.objects.filter(school=school, name=DEFAULT_GROUP).first()
                                     or SubjectGroup.objects.create(school=school, name=DEFAULT_GROUP, order=99))  # fmt: skip
                order += 1
                Curriculum.objects.create(
                    school=school, program=group.program, semester_number=semester, subject=assignment.subject,
                    subject_group=default_group, leger_code=assignment.subject.code, order=order,
                    teacher=assignment.teacher, academic_year=year,
                )  # fmt: skip
                existing.add(assignment.subject_id)
                result.counts["curricula"] += 1
