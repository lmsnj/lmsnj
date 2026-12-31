"""Pindahkan seluruh data Rapor & Buku Induk satu sekolah antar server (mis. laptop -> server sekolah).

Id di dua database berbeda, jadi data LMS (akun, kelas, mapel) dirujuk lewat kunci alami: username, nama kelas +
tahun ajaran, kode mapel. Tabel rapor mendapat id baru. Akun, kelas, dan nilai LMS tidak pernah diubah; mapel hanya
ditambah / diganti namanya jika diminta. Aman: tujuan harus kosong, dan semuanya disimpan atau tidak sama sekali.
"""

from contextlib import contextmanager

from django.apps import apps
from django.core.exceptions import ObjectDoesNotExist
from django.db import models, transaction

from apps.academics.models import Classroom, Subject
from apps.accounts.models import User

FORMAT = "rapor-transfer-1"
# Urutan penting: baris yang dirujuk harus dibuat lebih dulu.
MODEL_NAMES = [
    "SchoolProfile", "Signatory", "AcademicTerm", "Program", "SubjectGroup", "Predicate", "Extracurricular",
    "PrintTemplate", "Student", "ClassGroup", "ClassMember", "ClassSubjectExclusion", "Curriculum", "DescriptionBank", "ReportGrade",
    "TeacherScore", "GradeHistory", "SemesterRecord", "StudentExtra", "ReportStatus", "ReportArchive", "PklObjective",
    "PklDescription", "PklPlacement", "PklGrade", "Graduation", "Promotion", "ConversionRule", "SignatureImage",
    "DocumentIssue", "AuditLog",
]  # fmt: skip
BATCH = 500


class TransferError(Exception):
    pass


class _Rollback(Exception):
    """Membatalkan transaksi mode periksa."""


def transfer_models():
    return [apps.get_model("rapor", name) for name in MODEL_NAMES]


def _fields(model):
    return [f for f in model._meta.concrete_fields if not f.primary_key and f.name != "school"]


def _same(first, second):
    return " ".join(first.split()).casefold() == " ".join(second.split()).casefold()


def export_data(school):
    refs = {"users": {}, "classrooms": {}, "subjects": {}}
    used = {User: set(), Classroom: set(), Subject: set()}
    tables = {}
    for model in transfer_models():
        fields, rows = _fields(model), []
        for obj in model.objects.filter(school=school).order_by("pk"):
            row = {"id": obj.pk}
            for field in fields:
                value = getattr(obj, field.attname)
                if isinstance(field, models.FileField):
                    if value:
                        raise TransferError(
                            f"{model.__name__} #{obj.pk} punya berkas; pindahkan berkas belum didukung."
                        )
                    value = ""
                elif field.is_relation and field.related_model in used and value is not None:
                    used[field.related_model].add(value)
                row[field.attname] = value
            rows.append(row)
        tables[model.__name__] = rows
    for user in User.objects.filter(pk__in=used[User]):
        refs["users"][str(user.pk)] = {"username": user.username, "name": user.full_name, "role": user.role}
    for room in Classroom.objects.filter(pk__in=used[Classroom]):
        refs["classrooms"][str(room.pk)] = {"name": room.name, "academic_year": room.academic_year}
    for subject in Subject.objects.filter(pk__in=used[Subject]):
        refs["subjects"][str(subject.pk)] = {"code": subject.code, "name": subject.name}
    return {"format": FORMAT, "school": school.code, "refs": refs, "tables": tables}


def match_refs(school, refs):
    """Cocokkan rujukan LMS. Mengembalikan (peta id lama -> objek, masalah)."""
    maps = {User: {}, Classroom: {}, Subject: {}}
    issues = {"users": [], "classrooms": [], "new_subjects": [], "renamed_subjects": []}
    users = {u.username.casefold(): u for u in User.objects.all()}
    for old, ref in refs["users"].items():
        user = users.get(ref["username"].casefold())
        # Username sama tetapi orangnya beda lebih berbahaya daripada tidak ketemu: nilai bisa masuk ke siswa lain.
        if user is None or user.role != ref["role"] or not _same(user.full_name, ref["name"]):
            found = f"di server: {user.full_name} ({user.role})" if user else "tidak ada"
            issues["users"].append(f"{ref['username']} {ref['name']} ({ref['role']}) - {found}")
        else:
            maps[User][int(old)] = user
    rooms = {(c.name, c.academic_year): c for c in Classroom.objects.filter(school=school)}
    for old, ref in refs["classrooms"].items():
        room = rooms.get((ref["name"], ref["academic_year"]))
        if room is None:
            issues["classrooms"].append(f"{ref['name']} {ref['academic_year']}")
        else:
            maps[Classroom][int(old)] = room
    subjects = {s.code: s for s in Subject.objects.filter(school=school)}
    for old, ref in refs["subjects"].items():
        subject = subjects.get(ref["code"])
        if subject is None:
            issues["new_subjects"].append(ref)
        else:
            maps[Subject][int(old)] = subject
            if not _same(subject.name, ref["name"]):
                issues["renamed_subjects"].append({**ref, "server_name": subject.name})
    return maps, issues


@contextmanager
def _keep_dates(model):
    """Simpan tanggal asli: auto_now/auto_now_add akan menggantinya dengan waktu impor."""
    changed = [
        f
        for f in model._meta.concrete_fields
        if getattr(f, "auto_now", False) or getattr(f, "auto_now_add", False)
    ]
    saved = [(f, f.auto_now, f.auto_now_add) for f in changed]
    for field in changed:
        field.auto_now = field.auto_now_add = False
    try:
        yield
    finally:
        for field, now, add in saved:
            field.auto_now, field.auto_now_add = now, add


def _build(model, row, school, maps):
    values = {"school": school}
    for field in _fields(model):
        value = row[field.attname]
        if field.is_relation and value is not None:
            if field.related_model is model:
                value = None  # rujukan ke tabel sendiri diisi setelah semua barisnya ada
            else:
                found = maps[field.related_model].get(value)
                if found is None and not field.null:
                    raise TransferError(
                        f"{model.__name__} #{row['id']}: {field.name} #{value} tidak ditemukan."
                    )
                value = found.pk if found else None
        else:
            value = field.to_python(value)
        values[field.attname] = value
    return model(**values)


def _verify(model, rows, maps):
    """Baca ulang dari database dan bandingkan setiap kolom dengan isi berkas."""
    stored = (
        model.objects.in_bulk([maps[model][row["id"]].pk for row in rows])
        if len(rows) <= BATCH
        else {o.pk: o for o in model.objects.filter(school=maps["school"])}
    )
    wrong = 0
    for row in rows:
        obj = stored.get(maps[model][row["id"]].pk)
        for field in _fields(model):
            value = row[field.attname]
            if field.is_relation and value is not None:
                target = maps[field.related_model].get(value)
                value = target.pk if target else None
            else:
                value = field.to_python(value)
            if obj is None or getattr(obj, field.attname) != value:
                wrong += 1
                break
    return wrong


def import_data(school, data, save=False, create_subjects=False, rename_subjects=False, keep_subject_names=False,
                allow_missing=False):  # fmt: skip
    """Bawaan hanya memeriksa: semua langkah dijalankan lalu dibatalkan. Mengembalikan laporan."""
    if data.get("format") != FORMAT:
        raise TransferError("Berkas bukan hasil export_rapor versi ini.")
    if data["school"] != school.code:
        raise TransferError(f"Berkas milik sekolah '{data['school']}', bukan '{school.code}'.")
    filled = [m.__name__ for m in transfer_models() if m.objects.filter(school=school).exists()]
    if filled:
        raise TransferError(
            "Data rapor sekolah ini sudah ada: " + ", ".join(filled) + ". Impor hanya untuk yang kosong."
        )
    maps, issues = match_refs(school, data["refs"])
    blockers = []
    if (issues["users"] or issues["classrooms"]) and not allow_missing:
        blockers.append("Ada akun/kelas yang tidak cocok (--allow-missing = tetap impor tanpa tautan itu).")
    if issues["new_subjects"] and not create_subjects:
        blockers.append("Ada mapel yang belum ada di server (--create-subjects = buatkan).")
    if issues["renamed_subjects"] and not (rename_subjects or keep_subject_names):
        blockers.append("Ada nama mapel yang berbeda (--rename-subjects atau --keep-subject-names).")
    report = {"issues": issues, "blockers": blockers, "counts": {}, "wrong": 0, "saved": False}
    if blockers:
        return report
    maps["school"] = school
    try:
        with transaction.atomic():
            for old, ref in data["refs"]["subjects"].items():
                subject = maps[Subject].get(int(old))
                if subject is None:
                    maps[Subject][int(old)] = Subject.objects.create(school=school, **ref)
                elif rename_subjects and not _same(subject.name, ref["name"]):
                    subject.name = ref["name"]
                    subject.save(update_fields=["name"])
            for model in transfer_models():
                rows = data["tables"].get(model.__name__, [])
                objects = [_build(model, row, school, maps) for row in rows]
                with _keep_dates(model):
                    model.objects.bulk_create(objects, batch_size=BATCH)
                maps[model] = {row["id"]: obj for row, obj in zip(rows, objects)}
                for field in _fields(model):
                    if field.is_relation and field.related_model is model:
                        for row in rows:
                            if row[field.attname] is not None:
                                pk = maps[model][row["id"]].pk
                                target = maps[model][row[field.attname]].pk
                                model.objects.filter(pk=pk).update(**{field.attname: target})
                report["counts"][model.__name__] = len(rows)
                report["wrong"] += _verify(model, rows, maps)
            if report["wrong"]:
                raise TransferError(
                    f"{report['wrong']} baris tidak sama setelah disimpan; semuanya dibatalkan."
                )
            if not save:
                raise _Rollback
            report["saved"] = True
    except _Rollback:
        pass
    return report


def find_school(code):
    from apps.schools.models import School

    try:
        return School.objects.get(code=code)
    except ObjectDoesNotExist:
        raise TransferError(f"Sekolah '{code}' tidak ditemukan.") from None
