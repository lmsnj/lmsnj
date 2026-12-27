"""Dasbor Progres Rapor (RPT-J01..J03): seberapa jauh pengisian rapor satu semester, per rombel dan per guru.

Baca saja, dihitung dari data yang sudah ada (tanpa tabel baru):
- Nilai: sel siswa x mapel struktur kurikulum yang nilai murninya sudah ada (sama dengan pemeriksaan "belum dinilai"
  di Status & Validasi).
- Data wali kelas: per siswa kokurikuler, ketidakhadiran, dan catatan wali kelas terisi.
- Penanggung jawab nilai = guru di struktur kurikulum, atau guru pengampu mapel itu di kelas LMS rombelnya (sama dengan
  `access.teaches`). Mapel tanpa guru dikumpulkan di baris "Belum ada guru".
Pengingat dikirim lewat Ruang Obrolan berisi rincian yang belum lengkap milik penerima itu.
"""

from collections import defaultdict

from apps.academics.models import TeachingAssignment

from . import grades, homeroom, locks
from .models import ClassGroup, ReportGrade, ReportState, ReportStatus

MESSAGE_LIMIT = 2000
HOMEROOM_FIELDS = 3  # kokurikuler, ketidakhadiran, catatan wali kelas
DEFAULT_MESSAGE = (
    "Assalamu'alaikum {nama}, mohon bantuannya melengkapi rapor semester ini di menu Rapor & Buku Induk:\n"
    "{rincian}\nTerima kasih."
)


def percent(filled, expected):
    return round(filled * 100 / expected) if expected else 100


def _homeroom_counts(rows):
    co = sum(1 for r in rows if r["co_curricular"])
    attendance = sum(1 for r in rows if any(r[f] is not None for f in ("sick", "permit", "absent")))
    note = sum(1 for r in rows if r["homeroom_note"])
    return {"co_curricular": co, "attendance": attendance, "note": note, "filled": co + attendance + note,
            "expected": len(rows) * HOMEROOM_FIELDS}  # fmt: skip


def _teachers_by_class_subject(groups):
    """{(id kelas LMS, id mapel): [guru pengampu]} untuk rombel yang terhubung ke kelas LMS."""
    classrooms = {g.classroom_id for g in groups if g.classroom_id}
    result = defaultdict(list)
    assignments = TeachingAssignment.objects.filter(classroom_id__in=classrooms).select_related("teacher")
    for ta in assignments.order_by("teacher__full_name", "id"):
        result[(ta.classroom_id, ta.subject_id)].append(ta.teacher)
    return result


def build(school, term):
    groups = list(
        ClassGroup.objects.filter(school=school, academic_year=term.academic_year)
        .select_related("homeroom_teacher", "program")
        .order_by("grade", "name")
    )
    statuses = {s.class_group_id: s for s in ReportStatus.objects.filter(term=term, class_group__in=groups)}
    states = locks.state_map(term=term, class_group__in=groups)
    filled_cells = set(
        ReportGrade.objects.filter(term=term, class_group__in=groups, score__isnull=False).values_list(
            "class_group_id", "curriculum_id", "student_id"
        )
    )
    teachers_of = _teachers_by_class_subject(groups)

    class_rows, teacher_items = [], defaultdict(list)
    totals = {"grades_filled": 0, "grades_expected": 0, "homeroom_filled": 0, "homeroom_expected": 0,
              "members": 0, "states": {state: 0 for state in ReportState.values}, "released": 0}  # fmt: skip
    teachers = {}
    for group in groups:
        members = grades.members_of(group, term)
        member_ids = [m.student_id for m in members]
        curricula = grades.curricula_for(group, term)
        subjects = []
        for curriculum in curricula:
            filled = sum(1 for sid in member_ids if (group.id, curriculum.id, sid) in filled_cells)
            item = {"class_group": group.id, "class_group_name": group.name, "curriculum": curriculum.id,
                    "subject": curriculum.subject.name, "filled": filled, "expected": len(member_ids)}  # fmt: skip
            subjects.append(item)
            owners = [curriculum.teacher] if curriculum.teacher_id else []
            owners += [
                t for t in teachers_of.get((group.classroom_id, curriculum.subject_id), []) if t not in owners
            ]
            for owner in owners or [None]:
                key = owner.id if owner else None
                teachers.setdefault(key, owner)
                teacher_items[key].append(item)
        filled = sum(s["filled"] for s in subjects)
        expected = sum(s["expected"] for s in subjects)
        home = _homeroom_counts(homeroom.sheet(group, term)) if members else _homeroom_counts([])
        status = statuses.get(group.id)
        state = states.get((group.id, term.id), ReportState.DRAFT)
        released = bool(status and status.released_at)
        homeroom_teacher = group.homeroom_teacher
        class_rows.append(
            {"id": group.id, "name": group.name, "grade": group.grade,
             "program": group.program.code if group.program_id else "",
             "homeroom_teacher": {"id": homeroom_teacher.id, "name": homeroom_teacher.full_name}
             if homeroom_teacher else None,
             "members": len(member_ids), "curricula": len(curricula), "state": state, "released": released,
             "grades": {"filled": filled, "expected": expected, "percent": percent(filled, expected)},
             "subjects_incomplete": [s for s in subjects if s["filled"] < s["expected"]],
             "homeroom": {**home, "percent": percent(home["filled"], home["expected"])}}
        )  # fmt: skip
        totals["grades_filled"] += filled
        totals["grades_expected"] += expected
        totals["homeroom_filled"] += home["filled"]
        totals["homeroom_expected"] += home["expected"]
        totals["members"] += len(member_ids)
        totals["states"][state] += 1
        totals["released"] += released

    teacher_rows = []
    for key, items in teacher_items.items():
        owner = teachers[key]
        filled = sum(i["filled"] for i in items)
        expected = sum(i["expected"] for i in items)
        teacher_rows.append(
            {"id": key, "name": owner.full_name if owner else "Belum ada guru", "filled": filled,
             "expected": expected, "percent": percent(filled, expected), "items": items,
             "incomplete": sum(1 for i in items if i["filled"] < i["expected"])}
        )  # fmt: skip
    # Yang paling tertinggal di atas; "Belum ada guru" paling atas karena harus diatur dulu.
    teacher_rows.sort(key=lambda r: (r["id"] is not None, r["percent"], r["name"]))
    totals["class_groups"] = len(groups)
    totals["grades_percent"] = percent(totals["grades_filled"], totals["grades_expected"])
    totals["homeroom_percent"] = percent(totals["homeroom_filled"], totals["homeroom_expected"])
    return {
        "term": {"id": term.id, "academic_year": term.academic_year, "semester": term.semester},
        "totals": totals,
        "class_groups": class_rows,
        "teachers": teacher_rows,
        "default_message": DEFAULT_MESSAGE,
    }


def details_for(data, user_id):
    """Baris rincian yang belum lengkap milik satu penerima pengingat (nilai yang ia ampu + rombel yang ia walikan)."""
    lines = []
    for row in data["teachers"]:
        if row["id"] == user_id:
            for item in row["items"]:
                missing = item["expected"] - item["filled"]
                if missing > 0:
                    lines.append(
                        f"- Nilai {item['subject']} {item['class_group_name']}: {missing} siswa belum dinilai"
                    )
    for group in data["class_groups"]:
        home = group["homeroom"]
        if (
            group["homeroom_teacher"]
            and group["homeroom_teacher"]["id"] == user_id
            and home["filled"] < home["expected"]
        ):
            parts = [
                f"{label} {group['members'] - home[field]} siswa"
                for field, label in (("co_curricular", "kokurikuler"), ("attendance", "ketidakhadiran"),
                                     ("note", "catatan wali kelas"))
                if home[field] < group["members"]
            ]  # fmt: skip
            lines.append(f"- Data wali kelas {group['name']}: {', '.join(parts)} belum diisi")
    return lines


def remind(sender, data, user_ids, message):
    """Kirim pengingat lewat Ruang Obrolan. Penerima tanpa kekurangan atau yang tidak boleh diajak mengobrol dilewati.
    -> {sent, skipped: [{name, reason}]}"""
    from apps.accounts.models import User
    from apps.chat.models import Conversation, Message
    from apps.chat.rules import can_chat

    sent, skipped = 0, []
    for user in User.objects.filter(pk__in=user_ids, is_active=True).order_by("full_name"):
        lines = details_for(data, user.id)
        if not lines:
            skipped.append({"name": user.full_name, "reason": "sudah lengkap"})
            continue
        if user.id == sender.id or not can_chat(sender, user):
            skipped.append({"name": user.full_name, "reason": "tidak bisa dikirimi pesan"})
            continue
        first, second = sorted([sender, user], key=lambda u: u.id)
        conversation, _ = Conversation.objects.get_or_create(user_a=first, user_b=second)
        nickname = (user.full_name or user.username).split()[0]
        body = message.replace("{nama}", nickname).replace("{rincian}", "\n".join(lines))
        if "{rincian}" not in message:
            body = f"{body}\n" + "\n".join(lines)
        if len(body) > MESSAGE_LIMIT:  # batas panjang pesan Ruang Obrolan
            body = body[: MESSAGE_LIMIT - 3] + "..."
        created = Message.objects.create(conversation=conversation, sender=sender, body=body)
        conversation.last_message_at = created.created_at
        conversation.save(update_fields=["last_message_at"])
        sent += 1
    return {"sent": sent, "skipped": skipped}
