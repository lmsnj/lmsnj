"""Kunci rapor per rombel-semester (RPT-G01): data hanya bisa diubah saat status Draf.

Diajukan = wali kelas sudah menyerahkan (menunggu validasi; dikembalikan dulu untuk mengubah),
Final = divalidasi & terkunci (hanya admin yang bisa membuka kembali). Rapor lama hasil impor (ReportArchive) sudah
pernah dibagikan, jadi tanpa baris status dianggap Final, bukan Draf."""

from rest_framework.exceptions import ValidationError

from .models import ReportArchive, ReportState, ReportStatus

MESSAGES = {
    ReportState.SUBMITTED: "Rapor rombel ini sudah diajukan untuk validasi. Minta dikembalikan dulu untuk mengubah.",
    ReportState.FINAL: "Rapor rombel ini sudah final (terkunci). Hanya admin yang bisa membukanya kembali.",
}


def status_of(class_group, term):
    """ReportStatus rombel-semester; tanpa baris = objek yang belum disimpan (Draf, atau Final untuk rapor arsip)."""
    found = ReportStatus.objects.filter(class_group=class_group, term=term).first()
    if found:
        return found
    archived = ReportArchive.objects.filter(class_group=class_group, term=term).exists()
    state = ReportState.FINAL if archived else ReportState.DRAFT
    return ReportStatus(school=class_group.school, class_group=class_group, term=term, state=state)


def state_map(**filters):
    """{(id rombel, id semester): status} untuk banyak rombel sekaligus, aturan sama dengan `status_of`. Pasangan yang
    tidak ada di hasil = Draf. `filters` = penyaring yang ada di kedua tabel (school, term, class_group...).
    """
    pairs = ReportArchive.objects.filter(**filters).values_list("class_group_id", "term_id")
    states = {pair: ReportState.FINAL.value for pair in pairs}
    rows = ReportStatus.objects.filter(**filters).values_list("class_group_id", "term_id", "state")
    states.update({(group, term): state for group, term, state in rows})
    return states


def state_of(class_group, term):
    return status_of(class_group, term).state


def is_editable(class_group, term):
    return state_of(class_group, term) == ReportState.DRAFT


def ensure_editable(class_group, term, importing_archive=False):
    """`importing_archive`: Impor Rapor Lama boleh melengkapi arsip yang belum punya baris status."""
    status = status_of(class_group, term)
    if importing_archive and status.pk is None:
        return
    state = status.state
    if state != ReportState.DRAFT:
        raise ValidationError({"detail": MESSAGES[state]})
