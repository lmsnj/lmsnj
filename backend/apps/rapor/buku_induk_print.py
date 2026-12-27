"""Data cetak Buku Induk & Cover Buku Induk (Tahap 3 langkah 3d), mengikuti sheet BUKU INDUK & COVER BUKU INDUK
file rapor lama:

- Buku Induk (satu siswa satu halaman): judul, No. Induk | NISN | Tgl. Masuk, A. Keterangan Siswa, B. Keterangan
  Orang Tua/Wali, C. Perkembangan Siswa, lalu kotak pas foto 3x4 (RPT-B05; kosong = ditempel manual) di samping
  tanda tangan Kepala Sekolah. Kota & tanggal = kota tanda tangan + tanggal diterima (seperti rumus sheet lama);
  penanda tangan = Kepala Sekolah yang menjabat pada tanggal itu (cadangan: yang menjabat hari ini).
- Cover (satu halaman per rombel): judul, jenjang (dari jenjang sekolah), nama sekolah, kelas, kementerian.
Isian kosong dicetak "-" seperti IFERROR(...,"-") di sheet lama. Teks tetap: Template Cetak (`printing.py`).
"""

from django.utils import timezone

from . import printing, services
from .leger import long_date
from .models import Gender, SchoolProfile
from .report_print import person

KINDS = {"buku-induk": printing.BUKU_INDUK, "cover": printing.COVER_BUKU_INDUK}
EMPTY = "-"


def text(value):
    if value is None or value == "":
        return EMPTY
    return str(value)


def row(number, label, value=None, sub=False):
    """Satu baris isian. `value` None = judul baris tanpa titik dua (mis. "Kelahiran")."""
    return {"number": number, "label": label, "value": value, "sub": sub}


def sections(student, options):
    gender = Gender(student.gender).label if student.gender else ""
    return [
        {
            "title": options["section_student"],
            "rows": [
                row(1, "Nama Siswa", text(student.full_name)),
                row(2, "Jenis Kelamin", text(gender)),
                row(3, "Kelahiran"),
                row("", "a. Tempat", text(student.birth_place), sub=True),
                row("", "b. Tanggal", text(long_date(student.birth_date)), sub=True),
                row(4, "Agama", text(student.religion)),
                row(5, "Status dalam Keluarga", text(student.family_status)),
                row(6, "Anak ke", text(student.child_order)),
                row(7, "Alamat", text(student.address)),
                row(8, "Nomor Telepon", text(student.phone)),
            ],
        },
        {
            "title": options["section_parent"],
            "rows": [
                row("", "Nama Orangtua"),
                row("", "a. Ayah", text(student.father_name), sub=True),
                row("", "b. Ibu", text(student.mother_name), sub=True),
                row("", "Pekerjaan Orangtua"),
                row("", "a. Ayah", text(student.father_job), sub=True),
                row("", "b. Ibu", text(student.mother_job), sub=True),
                row("", "Alamat Orangtua", text(student.parent_address)),
                row("", "Telepon Orangtua", text(student.parent_phone)),
                row("", "Wali Siswa"),
                row("", "a. Nama", text(student.guardian_name), sub=True),
                row("", "b. Pekerjaan", text(student.guardian_job), sub=True),
                row("", "c. Alamat", text(student.guardian_address), sub=True),
                row("", "d. Telepon", text(student.guardian_phone), sub=True),
            ],
        },
        {
            "title": options["section_progress"],
            "rows": [
                row("", "Sekolah Asal", text(student.previous_school)),
                row("", "Diterima di Sekolah ini"),
                row("", "a. Dikelas", text(student.accepted_grade), sub=True),
                row("", "b. Pada Tanggal", text(long_date(student.accepted_date)), sub=True),
            ],
        },
    ]


def fill(value, values):
    for name, replacement in values.items():
        value = value.replace("{" + name + "}", replacement or "")
    return value


def build(class_group, kind, student_ids=None):
    school = class_group.school
    template = printing.template_for(school, KINDS[kind])
    options = dict(template["options"])
    profile = SchoolProfile.objects.filter(school=school).first()
    school_name = profile.name if profile else school.name
    values = {
        "sekolah": school_name,
        "jenjang": printing.LEVEL_NAMES.get(school.level, ""),
        "singkatan_jenjang": school.get_level_display(),
    }
    texts = {key: fill(options[key], values) for key in options if isinstance(options[key], str)}
    result = {
        "template": template,
        "kind": kind,
        "final": True,  # buku induk tidak menunggu validasi rapor semester
        "school": {"name": school_name, "has_logo": bool(profile and profile.logo)},
        "class_group": {"id": class_group.id, "name": class_group.name,
                        "academic_year": class_group.academic_year},  # fmt: skip
        "texts": texts,
    }
    if kind == "cover":
        # satu halaman per rombel; bentuk `students` dipertahankan agar kerangka cetak sama
        result["students"] = [{"id": class_group.id, "full_name": class_group.name}]
        return result

    members = class_group.members.select_related("student").order_by("number", "student__full_name")
    wanted = {int(i) for i in student_ids} if student_ids else None
    today = timezone.localdate()
    signers = {}

    def headmaster_on(day):
        if day not in signers:
            found = services.signatory_on(school, options["headmaster_position"], day)
            signers[day] = person(found.name, found.id_label, found.id_number) if found else None
        return signers[day]

    out = []
    for member in members:
        student = member.student
        if wanted is not None and student.id not in wanted:
            continue
        day = student.accepted_date
        headmaster = (headmaster_on(day) if day else None) or headmaster_on(today)
        out.append(
            {
                "id": student.id,
                "full_name": student.full_name,
                "nis": text(student.nis),
                "nisn": text(student.nisn),
                "accepted_date": text(long_date(student.accepted_date)),
                "has_photo": bool(student.photo),
                "photo_version": int(student.updated_at.timestamp()),  # alamat foto berubah setelah diganti
                "sections": sections(student, options),
                "place_date": ", ".join(
                    p for p in (profile.signing_city if profile else "", long_date(day)) if p
                ),
                "headmaster": headmaster,
            }
        )
    result["students"] = out
    return result
