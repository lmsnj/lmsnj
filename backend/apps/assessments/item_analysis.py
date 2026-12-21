"""Statistik analisis butir soal (fungsi murni, tanpa database; dipakai question_bank.py, ada test).

Istilah (teori tes klasik, dipakai juga di laporan analisis butir dinas pendidikan):
- Reliabilitas (Cronbach alpha; untuk soal benar/salah sama dengan KR-20): seberapa konsisten satu paket soal
  mengukur kemampuan siswa, 0..1. Umumnya >= 0,70 dianggap baik untuk ulangan kelas.
- SEM (kesalahan baku pengukuran): perkiraan "meleset"-nya nilai seorang siswa karena tesnya tidak sempurna.
- Point-biserial terkoreksi (r): korelasi skor soal dengan skor total TANPA soal itu, -1..1. Memakai semua siswa,
  jadi lebih teliti daripada daya beda 27% atas-bawah. Negatif = siswa pintar justru lebih banyak salah.
- Alpha jika soal dibuang: bila alpha naik saat soal dibuang, soal itu menurunkan mutu paket.
"""

from math import sqrt
from statistics import mean, pvariance

KEEP, REVISE, REPLACE = "keep", "revise", "replace"
VERDICT_LABELS = {KEEP: "Pakai lagi", REVISE: "Perbaiki", REPLACE: "Ganti / cek kunci"}
DANGER, WARNING = "danger", "warning"
BLANK_SHARE = 20  # % siswa tidak menjawab yang patut dicurigai (waktu kurang / soal membingungkan)
ALPHA_GAIN = 0.02  # kenaikan alpha minimal agar "soal dibuang menaikkan reliabilitas" disebut


def _alpha(item_variances, total_variance, k):
    if k < 2 or total_variance <= 0:
        return None
    return k / (k - 1) * (1 - sum(item_variances) / total_variance)


def reliability(matrix):
    """`matrix` = baris per siswa, kolom per soal (poin). -> {alpha, alpha_if_deleted: [..], sd} atau None."""
    if len(matrix) < 2 or not matrix[0]:
        return None
    k = len(matrix[0])
    columns = list(zip(*matrix))
    item_variances = [pvariance(column) for column in columns]
    totals = [sum(row) for row in matrix]
    alpha = _alpha(item_variances, pvariance(totals), k)
    if_deleted = []
    for index, column in enumerate(columns):
        rest = [total - score for total, score in zip(totals, column)]
        others = item_variances[:index] + item_variances[index + 1 :]
        if_deleted.append(_alpha(others, pvariance(rest), k - 1))
    return {
        "alpha": alpha,
        "alpha_if_deleted": if_deleted,
        "sd": sqrt(pvariance(totals)),
        "mean": mean(totals),
    }


def _pearson(xs, ys):
    mx, my = mean(xs), mean(ys)
    sxy = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
    sxx = sum((x - mx) ** 2 for x in xs)
    syy = sum((y - my) ** 2 for y in ys)
    if sxx <= 0 or syy <= 0:
        return None  # semua siswa skornya sama: korelasi tidak terdefinisi
    return sxy / sqrt(sxx * syy)


def point_biserial(matrix):
    """Korelasi tiap soal dengan skor total tanpa soal itu (terkoreksi). -> [r atau None per soal]."""
    if len(matrix) < 2:
        return [None] * (len(matrix[0]) if matrix else 0)
    totals = [sum(row) for row in matrix]
    result = []
    for column in zip(*matrix):
        rest = [total - score for total, score in zip(totals, column)]
        result.append(_pearson(list(column), rest))
    return result


def reliability_level(alpha, minimum):
    """Label alpha. `minimum` = batas baik (0..1, dari pengaturan ujian.batas_reliabilitas)."""
    if alpha is None:
        return None
    if alpha >= 0.9:
        return "Sangat tinggi"
    if alpha >= minimum:
        return "Baik"
    if alpha >= 0.5:
        return "Cukup"
    return "Rendah"


def letters(indexes):
    return ", ".join("ABCDEFGHIJ"[i] for i in indexes)


def diagnose(item, limits, alpha=None):
    """Temuan & rekomendasi satu soal. `item` = hasil analisis (p, discrimination, r, options, blank,
    respondents, alpha_if_deleted, enough). -> (verdict | None, [{level, code, text}])."""
    if not item.get("enough"):
        return None, []
    findings = []
    threshold = limits["discrimination"]
    r, d = item.get("r"), item.get("discrimination")
    options = item.get("options") or []
    key_options = [o for o in options if o["correct"]]
    distractors = [o for o in options if not o["correct"]]

    if key_options and distractors:
        key_upper = max(o["upper"] for o in key_options)
        rival = max(distractors, key=lambda o: o["upper"])
        if rival["upper"] >= 2 and rival["upper"] > key_upper:
            findings.append(
                {
                    "level": DANGER,
                    "code": "key_suspect",
                    "text": f"Kunci mungkin salah: pilihan {letters([rival['index']])} dipilih {rival['upper']} "
                    f"siswa kelompok atas, sedangkan kunci hanya {key_upper}. Periksa kunci dan kalimat soal.",
                }
            )
    if (r is not None and r < 0) or (r is None and d is not None and d < 0):
        findings.append(
            {
                "level": DANGER,
                "code": "negative",
                "text": "Daya beda negatif: siswa bernilai tinggi justru lebih banyak salah. Biasanya karena kunci "
                "salah, ada dua jawaban benar, atau kalimat soal menjebak.",
            }
        )
    elif (r is not None and r * 100 < threshold) or (r is None and d is not None and d < threshold):
        findings.append(
            {
                "level": WARNING,
                "code": "low_discrimination",
                "text": "Daya beda rendah: soal belum membedakan siswa yang paham dan yang belum paham.",
            }
        )
    dead = [o["index"] for o in distractors if item["respondents"] and o["share"] < limits["distractor"]]
    if dead:
        findings.append(
            {
                "level": WARNING,
                "code": "dead_distractor",
                "text": f"Pengecoh {letters(dead)} dipilih kurang dari {limits['distractor']}% siswa: ganti dengan "
                "pengecoh yang lebih masuk akal.",
            }
        )
    blank = item.get("blank") or 0
    if item["respondents"] and blank * 100 / item["respondents"] >= BLANK_SHARE:
        findings.append(
            {
                "level": WARNING,
                "code": "blank",
                "text": f"{blank} siswa ({round(blank * 100 / item['respondents'])}%) tidak menjawab: mungkin waktu "
                "kurang atau soal membingungkan.",
            }
        )
    deleted = item.get("alpha_if_deleted")
    if alpha is not None and deleted is not None and deleted > alpha + ALPHA_GAIN:
        findings.append(
            {
                "level": WARNING,
                "code": "lowers_reliability",
                "text": f"Reliabilitas paket naik dari {alpha:.2f} menjadi {deleted:.2f} jika soal ini dibuang.",
            }
        )
    if any(f["level"] == DANGER for f in findings):
        return REPLACE, findings
    return (REVISE if findings else KEEP), findings
