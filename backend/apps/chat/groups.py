"""Grup kelas: satu grup per kelas, dibuat otomatis.

- Membaca: siswa aktif kelas itu, guru yang mengajar di kelas itu, dan wali kelasnya.
- Mengirim: hanya guru pengajar & wali kelas. Siswa tidak bisa saling berkirim pesan (sama dengan aturan di rules.py).
- Anggota tidak disimpan: selalu dihitung dari data kelas & pengampu, jadi siswa yang pindah kelas otomatis ikut pindah grup.
- Guru hanya melihat grup tahun ajaran terbaru agar daftarnya tidak menumpuk setiap tahun.
- Admin bukan anggota (ia bisa puluhan kelas); untuk pengumuman sekolah ada menu Pengumuman.
"""

from django.db.models import Count, F, IntegerField, Min, OuterRef, Q, Subquery
from django.db.models.functions import Coalesce

from apps.academics.models import Classroom
from apps.accounts.models import Role, User
from apps.school_settings.services import get_setting
from apps.schools.context import schools_for

from .models import Conversation, GroupRead, Message

SETTING = "obrolan.grup_kelas"


def classrooms_of(user):
    """Kelas yang grupnya diikuti user (kosong jika sekolahnya mematikan grup kelas)."""
    if user.role == Role.STUDENT:
        rooms = Classroom.objects.filter(pk=user.classroom_id, school__is_active=True)
    elif user.role == Role.TEACHER:
        newest = Classroom.objects.filter(school=OuterRef("school")).order_by("-academic_year")
        rooms = Classroom.objects.filter(
            Q(homeroom_teacher=user) | Q(teaching_assignments__teacher=user),
            school__in=schools_for(user),
            academic_year=Subquery(newest.values("academic_year")[:1]),
        ).distinct()
    else:
        return []
    rooms = list(rooms.select_related("school").order_by("name"))
    schools = {room.school_id: room.school for room in rooms}
    allowed = {pk for pk, school in schools.items() if get_setting(school, SETTING)}
    return [room for room in rooms if room.school_id in allowed]


def ensure_groups(classrooms):
    """Buat grup untuk kelas yang belum punya (dipanggil saat daftar percakapan dibuka)."""
    ids = [room.pk for room in classrooms]
    existing = set(Conversation.objects.filter(classroom__in=ids).values_list("classroom_id", flat=True))
    missing = [Conversation(classroom_id=pk) for pk in ids if pk not in existing]
    if missing:
        # Dua orang bisa membuka daftar bersamaan: yang kedua diabaikan (classroom unik).
        Conversation.objects.bulk_create(missing, ignore_conflicts=True)


def students_of(classroom):
    return User.objects.filter(role=Role.STUDENT, is_active=True, classroom=classroom)


def teachers_of(classroom):
    return User.objects.filter(
        Q(teaching_assignments__classroom=classroom) | Q(homeroom_classes=classroom),
        role=Role.TEACHER,
        is_active=True,
    ).distinct()


def can_send(user, classroom):
    return user.role == Role.TEACHER and teachers_of(classroom).filter(pk=user.pk).exists()


def unread_counts(user, classrooms):
    """{id percakapan: jumlah pesan belum dibaca}."""
    read = GroupRead.objects.filter(user=user, conversation=OuterRef("conversation"))
    rows = (
        Message.objects.filter(
            conversation__classroom__in=[c.pk for c in classrooms], deleted_at__isnull=True
        )
        .exclude(sender=user)
        .annotate(seen=Coalesce(Subquery(read.values("last_read_id")[:1]), 0, output_field=IntegerField()))
        .filter(id__gt=F("seen"))
        .values("conversation")
        .annotate(n=Count("id"))
        .order_by("conversation")
    )
    return {row["conversation"]: row["n"] for row in rows}


def last_read(user, conversation):
    row = GroupRead.objects.filter(user=user, conversation=conversation).values_list(
        "last_read_id", flat=True
    )
    return row.first() or 0


def mark_read(user, conversation, message_id):
    """Catat pesan terakhir yang dilihat. Tidak pernah mundur (mis. saat memuat pesan lama)."""
    row, created = GroupRead.objects.get_or_create(
        user=user, conversation=conversation, defaults={"last_read_id": message_id}
    )
    if not created and row.last_read_id < message_id:
        GroupRead.objects.filter(pk=row.pk, last_read_id__lt=message_id).update(last_read_id=message_id)


def read_by_all(conversation):
    """Id pesan terakhir yang sudah dibaca SEMUA siswa (untuk dua centang biru)."""
    students = students_of(conversation.classroom)
    rows = GroupRead.objects.filter(conversation=conversation, user__in=students)
    result = rows.aggregate(n=Count("id"), oldest=Min("last_read_id"))
    return result["oldest"] if result["n"] and result["n"] >= students.count() else 0


def readers(conversation, message):
    """Siswa yang sudah & belum membaca satu pesan."""
    done = set(
        GroupRead.objects.filter(conversation=conversation, last_read_id__gte=message.id).values_list(
            "user_id", flat=True
        )
    )
    result = {"read": [], "unread": []}
    for student in students_of(conversation.classroom).order_by("full_name"):
        key = "read" if student.id in done else "unread"
        result[key].append({"id": student.id, "full_name": student.full_name})
    return result
