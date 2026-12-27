"""Dokumen terbit & verifikasi keaslian (Tahap 4 langkah 4b: RPT-G04, H10..H12).

- Terbit otomatis saat dicetak (keputusan user 19 Des 2026): setiap dokumen resmi yang dicetak mendapat kode verifikasi
  unik (isi QR di dokumen). Yang dianggap resmi: Rapor Semester & Rapor PKL bila rapor rombel Final, Transkrip Nilai &
  SKL bila status kelulusan sudah ditetapkan, Hasil Belajar selalu (rekap nilai). Pratinjau DRAF tidak diberi kode.
- Cetak ulang dengan isi sama = kode sama. Isi berubah (nomor, nilai, tanggal, penanda tangan, ...) = dokumen baru, kode
  lama otomatis "Tidak berlaku (diterbitkan ulang)". Sidik isi = SHA-256 data cetak siswa itu.
- Admin / Waka Kurikulum bisa mencabut dokumen dengan alasan; cetak berikutnya menerbitkan kode baru.
- Halaman verifikasi publik (tanpa login) hanya menampilkan jenis, nomor, nama, NISN disamarkan, kelas, periode,
  tanggal & penanda tangan, serta status berlaku. Tidak ada nilai atau alamat.
"""

import hashlib
import json
import secrets

from django.db import IntegrityError, transaction
from django.utils import timezone

from .models import DocumentIssue, DocumentKind

# Tanpa 0/O/1/I agar tidak salah baca saat diketik dari kertas.
ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
CODE_LENGTH = 12
REISSUED = "Diterbitkan ulang karena isi dokumen berubah."
# Isian data cetak yang bukan isi dokumen (berubah tanpa mengubah dokumen).
VOLATILE = {"verification", "photo_version", "has_photo"}


def new_code():
    return "".join(secrets.choice(ALPHABET) for _ in range(CODE_LENGTH))


def format_code(code):
    """ABCDEFGHJKLM -> ABCD-EFGH-JKLM (lebih mudah dibaca & diketik)."""
    return "-".join(code[i : i + 4] for i in range(0, len(code), 4))


def normalize_code(value):
    return "".join(ch for ch in str(value or "").upper() if ch.isalnum())


def mask_nisn(nisn):
    """0100000132 -> 01******32: cukup untuk dicocokkan dengan dokumen, tidak membuka NISN lengkap."""
    nisn = (nisn or "").strip()
    if len(nisn) <= 4:
        return "*" * len(nisn)
    return nisn[:2] + "*" * (len(nisn) - 4) + nisn[-2:]


def fingerprint(content):
    clean = {k: v for k, v in content.items() if k not in VOLATILE}
    text = json.dumps(clean, sort_keys=True, default=str, ensure_ascii=False)
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


@transaction.atomic
def issue(school, kind, student_id, term, class_group, fields, content, user):
    """Dokumen berlaku untuk (siswa, jenis, semester). Isi sama = dokumen lama; beda = terbit baru, lama dicabut."""
    digest = fingerprint(content)
    current = (
        DocumentIssue.objects.select_for_update()
        .filter(school=school, student_id=student_id, kind=kind, term=term, revoked_at__isnull=True)
        .order_by("-issued_at", "-id")
        .first()
    )
    if current and current.fingerprint == digest:
        return current
    document = None
    for _ in range(5):  # kode bentrok sangat jarang; coba lagi dengan kode baru
        try:
            with transaction.atomic():
                document = DocumentIssue.objects.create(
                    school=school, student_id=student_id, kind=kind, term=term, class_group=class_group,
                    code=new_code(), fingerprint=digest, issued_by=user, **fields,
                )  # fmt: skip
            break
        except IntegrityError:
            continue
    if document is None:
        raise RuntimeError("Gagal membuat kode verifikasi unik.")
    if current:
        current.revoked_at, current.revoked_reason, current.replaced_by = timezone.now(), REISSUED, document
        current.save(update_fields=["revoked_at", "revoked_reason", "replaced_by"])
    return document


def _signer(person):
    return (person or {}).get("name", "")


def _eligible(kind, payload, student):
    if kind in (DocumentKind.REPORT, DocumentKind.PKL):
        return payload["final"]
    if kind in (DocumentKind.TRANSCRIPT, DocumentKind.SKL):
        return not student.get("draft")
    return True  # Hasil Belajar


def attach(payload, kind, class_group, term, user):
    """Terbitkan (atau pakai ulang) dokumen untuk tiap siswa di data cetak `payload`, lalu tempelkan
    `verification` = {code} ke data siswa itu (dipakai frontend untuk QR). Mengembalikan `payload`."""
    options = payload["template"]["options"]
    position = (options.get("headmaster_position") or options.get("headmaster_label") or "").strip(" ,")
    period = f"{term.academic_year} {term.get_semester_display()}" if term else class_group.academic_year
    numbered = kind in (DocumentKind.TRANSCRIPT, DocumentKind.SKL)
    for student in payload["students"]:
        if not _eligible(kind, payload, student):
            continue
        signer = student.get("headmaster") or payload.get("headmaster")
        fields = {
            "number": (student.get("number") or "") if numbered else "",
            "student_name": student["full_name"],
            "nisn": student.get("nisn") or "",
            "class_name": class_group.name,
            "period": period,
            "place_date": student.get("place_date") or payload.get("place_date") or "",
            "signer_name": _signer(signer),
            "signer_position": position,
        }
        # sidik isi = data cetak siswa + bagian dokumen yang sama untuk satu rombel (tanda tangan, tanggal)
        content = {**student, "_doc": {k: payload.get(k) for k in ("headmaster", "homeroom", "place_date")}}
        document = issue(class_group.school, kind, student["id"], term, class_group, fields, content, user)
        student["verification"] = {"code": format_code(document.code)}
    return payload


def revoke(document, reason, user):
    document.revoked_at, document.revoked_reason, document.revoked_by = timezone.now(), reason, user
    document.save(update_fields=["revoked_at", "revoked_reason", "revoked_by"])
    return document


def public_data(document):
    """Isi halaman verifikasi publik: tanpa nilai, alamat, atau NISN lengkap."""
    school = document.school
    profile = getattr(school, "rpt_profile", None)
    replacement = document.replaced_by
    return {
        "code": format_code(document.code),
        "valid": document.is_valid,
        "kind": document.kind,
        "kind_label": document.get_kind_display(),
        "number": document.number,
        "student_name": document.student_name,
        "nisn": mask_nisn(document.nisn),
        "class_name": document.class_name,
        "period": document.period,
        "place_date": document.place_date,
        "signer_name": document.signer_name,
        "signer_position": document.signer_position,
        "issued_at": document.issued_at,
        "revoked_at": document.revoked_at,
        "revoked_reason": document.revoked_reason,
        "replaced": bool(replacement),
        "school": {"name": getattr(profile, "name", "") or school.name, "id": school.id},
    }
