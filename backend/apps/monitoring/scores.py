"""Skor keaktifan guru: fungsi murni (tanpa database) agar mudah diuji.

- Capaian setiap indikator = tercapai / target, maksimal 100%.
- Indikator yang targetnya 0 (mis. guru tidak punya jadwal di periode itu) tidak dihitung; bobotnya
  dibagi ke indikator lain sebanding bobotnya.
- Skor = jumlah (bobot x capaian) / jumlah bobot indikator yang dihitung x 100.
- Status = rentang pertama di monitoring.ambang_status yang batas bawahnya <= skor.
"""

from apps.school_settings.registry import INDICATORS_BY_CODE

# Pengaturan lama (sebelum indikator dinamis) memakai label; dicocokkan ke kode.
LEGACY_LABELS = {"presensi": "presensi", "nilai": "nilai", "materi": "materi", "kuis": "kuis"}


def normalize_indicators(value):
    """Daftar {code, label, weight, target, counted} dari nilai pengaturan."""
    rows = []
    for item in value or []:
        code = item.get("code") or LEGACY_LABELS.get(str(item.get("label", "")).strip().lower())
        indicator = INDICATORS_BY_CODE.get(code)
        if indicator is None:
            continue
        rows.append(
            {
                "code": code,
                "label": indicator.label,
                "weight": item.get("weight", 0),
                "counted": indicator.counted,
                "target": item.get("target", indicator.target) if indicator.counted else None,
            }
        )
    return rows


def rate(achieved, target):
    """Capaian 0–1, atau None jika tidak ada target."""
    if not target:
        return None
    return min(achieved / target, 1.0)


def score(indicator_rates):
    """`indicator_rates` = [(bobot, capaian atau None)]. None = tidak ada yang bisa dinilai."""
    counted = [(weight, value) for weight, value in indicator_rates if value is not None and weight > 0]
    total = sum(weight for weight, _ in counted)
    if not total:
        return None
    return round(sum(weight * value for weight, value in counted) / total * 100, 1)


def status_for(value, bands):
    """Label status (bands urut dari batas tertinggi). Skor None = None."""
    if value is None:
        return None
    for band in bands:
        if value >= band["min"]:
            return band["label"]
    return bands[-1]["label"] if bands else None


def status_level(label, bands):
    """Posisi status (0 = tertinggi) untuk warna di frontend; None = tanpa status."""
    labels = [band["label"] for band in bands]
    return labels.index(label) if label in labels else None
