"""
Perhitungan dashboard & laporan (SPEC bag. 7.8).

Sumber kebenaran angka = data Calon pada periode:
  - terdata      : semua calon
  - tertarik+    : status tertarik / mendaftar / daftar ulang
  - pendaftar    : status mendaftar / daftar ulang
  - daftar ulang : status daftar ulang
Tanggal menjadi pendaftar diambil dari riwayat perubahan status (fallback: tanggal terdata).
"""
import datetime
import statistics
from dataclasses import dataclass, field

from django.contrib.auth import get_user_model
from django.db.models import Count, Min, Q
from django.utils import timezone

from apps.calon.models import HARI_BELUM_DIHUBUNGI, STATUS_PENDAFTAR, Calon, RiwayatFollowUp, StatusCalon
from apps.core.choices import JenisSumber
from apps.core.utils import akhir_bulan
from apps.pendaftaran.layanan import kuota_jurusan
from apps.promosi.models import Sumber
from apps.referensi.models import Perekrut
from apps.rencana.models import Tugas

STATUS_TERTARIK_PLUS = {StatusCalon.TERTARIK, StatusCalon.MENDAFTAR, StatusCalon.DAFTAR_ULANG}
METODE_FOLLOWUP = [m for m in RiwayatFollowUp.Metode.values if m != RiwayatFollowUp.Metode.SISTEM]

# Indikator progres (SPEC): hijau >= 100%, kuning 75–99%, merah < 75%
AMBANG_HIJAU, AMBANG_KUNING = 100, 75
AMBANG_SEKOLAH_DOMINAN = 0.20
MIN_CALON_UNTUK_ATURAN = 5


def persen(a, b):
    return round(a * 100 / b, 1) if b else None


def warna_indikator(p):
    if p is None:
        return None
    return "hijau" if p >= AMBANG_HIJAU else "kuning" if p >= AMBANG_KUNING else "merah"


def _akhir_hari(d):
    return timezone.make_aware(datetime.datetime.combine(d, datetime.time.max))


@dataclass
class Statistik:
    periode: object
    hari_ini: datetime.date
    kartu: dict = field(default_factory=dict)
    funnel: list = field(default_factory=list)
    bulanan: list = field(default_factory=list)
    indikator: dict = field(default_factory=dict)
    per_jenis_sumber: list = field(default_factory=list)
    per_sumber: list = field(default_factory=list)
    per_sekolah_asal: list = field(default_factory=list)
    per_jurusan: list = field(default_factory=list)
    per_wilayah: list = field(default_factory=list)
    perekrut: list = field(default_factory=list)
    tim: list = field(default_factory=list)
    rekomendasi: list = field(default_factory=list)
    aktivitas_bulan: dict = field(default_factory=dict)


def hitung(periode, hari_ini=None, bulan_laporan=None):
    hari_ini = hari_ini or timezone.localdate()
    st = Statistik(periode=periode, hari_ini=hari_ini)
    calon = list(Calon.objects.filter(periode=periode).select_related("sumber", "sekolah_asal"))
    total = len(calon)
    tertarik = sum(1 for c in calon if c.status in STATUS_TERTARIK_PLUS)
    pendaftar = sum(1 for c in calon if c.status in STATUS_PENDAFTAR)
    daftar_ulang = sum(1 for c in calon if c.status == StatusCalon.DAFTAR_ULANG)

    st.kartu = {
        "target": periode.target_total,
        "kebutuhan_calon": periode.kebutuhan_calon,
        "calon": total,
        "pendaftar": pendaftar,
        "daftar_ulang": daftar_ulang,
        "persen_tercapai": persen(daftar_ulang, periode.target_total),
        "persen_calon": persen(total, periode.kebutuhan_calon),
    }
    st.funnel = [
        {"tahap": "Calon terdata", "jumlah": total, "konversi": None},
        {"tahap": "Tertarik", "jumlah": tertarik, "konversi": persen(tertarik, total)},
        {"tahap": "Mendaftar", "jumlah": pendaftar, "konversi": persen(pendaftar, tertarik)},
        {"tahap": "Daftar ulang", "jumlah": daftar_ulang, "konversi": persen(daftar_ulang, pendaftar)},
    ]
    for f in st.funnel:
        f["lebar"] = round(f["jumlah"] * 100 / total) if total else 0

    _bulanan(st, calon)
    _sumber(st, calon, pendaftar, total)
    _sekolah_asal(st, calon)
    _jurusan(st, calon)
    _wilayah(st, calon)
    _perekrut(st)
    _tim(st)
    if bulan_laporan:
        _aktivitas_bulan(st, calon, bulan_laporan)
    _rekomendasi(st, calon)
    return st


def tanggal_jadi_pendaftar(periode):
    """{calon_id: datetime} saat pertama berstatus mendaftar/daftar ulang."""
    return dict(
        RiwayatFollowUp.objects.filter(calon__periode=periode, status_baru__in=STATUS_PENDAFTAR)
        .values("calon_id").annotate(t=Min("tanggal")).values_list("calon_id", "t")
    )


def _bulanan(st, calon):
    target = list(st.periode.target_bulanan.all())
    if not target:
        st.indikator = {"ada_target": False}
        return
    tgl_daftar = tanggal_jadi_pendaftar(st.periode)
    waktu_pendaftar = [tgl_daftar.get(c.pk, c.created_at) for c in calon if c.status in STATUS_PENDAFTAR]
    waktu_calon = [c.created_at for c in calon]
    bulan_ini = st.hari_ini.replace(day=1)
    for t in target:
        sudah = t.bulan <= bulan_ini
        batas = _akhir_hari(min(akhir_bulan(t.bulan), st.hari_ini))
        st.bulanan.append({
            "bulan": t.bulan,
            "target_calon": t.target_calon_kumulatif,
            "target_pendaftar": t.target_pendaftar_kumulatif,
            "aktual_calon": sum(1 for w in waktu_calon if w <= batas) if sudah else None,
            "aktual_pendaftar": sum(1 for w in waktu_pendaftar if w <= batas) if sudah else None,
            "bulan_ini": t.bulan == bulan_ini,
        })
    # Bulan berjalan: bulan ini; bila di luar rentang target pakai bulan pertama/terakhir
    acuan = next((b for b in st.bulanan if b["bulan_ini"]), None)
    if acuan is None:
        acuan = st.bulanan[0] if bulan_ini < st.bulanan[0]["bulan"] else st.bulanan[-1]
        if acuan["aktual_calon"] is None:
            acuan = {**acuan, "aktual_calon": len(waktu_calon), "aktual_pendaftar": len(waktu_pendaftar)}
    p_calon = persen(acuan["aktual_calon"], acuan["target_calon"])
    p_daftar = persen(acuan["aktual_pendaftar"], acuan["target_pendaftar"])
    st.indikator = {
        "ada_target": True, "bulan": acuan["bulan"],
        "target_calon": acuan["target_calon"], "aktual_calon": acuan["aktual_calon"],
        "persen_calon": p_calon, "warna_calon": warna_indikator(p_calon),
        "target_pendaftar": acuan["target_pendaftar"], "aktual_pendaftar": acuan["aktual_pendaftar"],
        "persen_pendaftar": p_daftar, "warna_pendaftar": warna_indikator(p_daftar),
    }


def _sumber(st, calon, total_pendaftar, total_calon):
    semua_sumber = list(Sumber.objects.filter(periode=st.periode))
    target = dict(st.periode.target_sumber.values_list("jenis_sumber", "target_calon"))
    per_jenis = {}
    for j, label in JenisSumber.choices:
        per_jenis[j] = {"kode": j, "label": label, "calon": 0, "pendaftar": 0,
                        "biaya": sum(s.biaya for s in semua_sumber if s.jenis == j), "target": target.get(j)}
    per_jenis[None] = {"kode": "", "label": "Tanpa sumber", "calon": 0, "pendaftar": 0, "biaya": 0, "target": None}
    per_sumber = {s.pk: {"sumber": s, "calon": 0, "pendaftar": 0} for s in semua_sumber}
    for c in calon:
        jenis = c.sumber.jenis if c.sumber_id else None
        per_jenis[jenis]["calon"] += 1
        if c.sumber_id:
            per_sumber[c.sumber_id]["calon"] += 1
        if c.status in STATUS_PENDAFTAR:
            per_jenis[jenis]["pendaftar"] += 1
            if c.sumber_id:
                per_sumber[c.sumber_id]["pendaftar"] += 1
    for d in per_jenis.values():
        _lengkapi_biaya(d)
        d["persen_target"] = persen(d["calon"], d["target"])
    st.per_jenis_sumber = [d for d in per_jenis.values() if d["calon"] or d["biaya"] or d["target"]]
    st.per_jenis_sumber.sort(key=lambda d: -d["calon"])
    for d in per_sumber.values():
        d["biaya"] = d["sumber"].biaya
        _lengkapi_biaya(d)
    st.per_sumber = sorted(per_sumber.values(), key=lambda d: (-d["calon"], d["sumber"].nama))
    st._konversi_total = persen(total_pendaftar, total_calon)


def _lengkapi_biaya(d):
    d["konversi"] = persen(d["pendaftar"], d["calon"])
    d["biaya_per_calon"] = round(d["biaya"] / d["calon"]) if d["biaya"] and d["calon"] else None
    d["biaya_per_pendaftar"] = round(d["biaya"] / d["pendaftar"]) if d["biaya"] and d["pendaftar"] else None


def _sekolah_asal(st, calon):
    hasil = {}
    for c in calon:
        nama = (c.sekolah_asal.nama if c.sekolah_asal_id else c.sekolah_asal_lain).strip() or "(tidak diisi)"
        d = hasil.setdefault(nama.lower(), {"nama": nama, "calon": 0, "pendaftar": 0, "terdaftar": bool(c.sekolah_asal_id)})
        d["calon"] += 1
        d["pendaftar"] += c.status in STATUS_PENDAFTAR
    total = len(calon)
    for d in hasil.values():
        d["porsi"] = persen(d["calon"], total)
    st.per_sekolah_asal = sorted(hasil.values(), key=lambda d: (-d["calon"], d["nama"]))[:10]


def _jurusan(st, calon):
    peminat = {}
    for c in calon:
        if c.jurusan_minat_1_id:
            peminat[c.jurusan_minat_1_id] = peminat.get(c.jurusan_minat_1_id, 0) + 1
    for k in kuota_jurusan(st.periode):
        k["peminat"] = peminat.get(k["jurusan"].pk, 0)
        k["persen_isi"] = persen(k["terisi"], k["kuota"])
        k["lebar"] = min(100, round(k["persen_isi"] or 0))
        st.per_jurusan.append(k)


def _wilayah(st, calon):
    hasil = {}
    for c in calon:
        nama = (c.kecamatan or "").strip() or "(tidak diisi)"
        d = hasil.setdefault(nama.lower(), {"kecamatan": nama.title() if nama.islower() else nama,
                                            "calon": 0, "pendaftar": 0, "daftar_ulang": 0})
        d["calon"] += 1
        d["pendaftar"] += c.status in STATUS_PENDAFTAR
        d["daftar_ulang"] += c.status == StatusCalon.DAFTAR_ULANG
    for d in hasil.values():
        d["konversi"] = persen(d["pendaftar"], d["calon"])
    st.per_wilayah = sorted(hasil.values(), key=lambda d: (-d["calon"], d["kecamatan"]))


def _perekrut(st):
    st.perekrut = list(
        Perekrut.objects.filter(periode=st.periode)
        .annotate(jml_calon=Count("calon_set", distinct=True),
                  jml_pendaftar=Count("calon_set", filter=Q(calon_set__status__in=STATUS_PENDAFTAR), distinct=True),
                  jml_daftar_ulang=Count("calon_set", filter=Q(calon_set__status=StatusCalon.DAFTAR_ULANG),
                                         distinct=True))
        .filter(jml_calon__gt=0).order_by("-jml_daftar_ulang", "-jml_pendaftar", "-jml_calon", "nama")[:10]
    )


def _tim(st):
    User = get_user_model()
    hari_ini = st.hari_ini
    tugas = list(Tugas.objects.filter(periode=st.periode).only("penanggung_jawab_id", "status", "tgl_tenggat"))
    followup = dict(RiwayatFollowUp.objects.filter(calon__periode=st.periode, metode__in=METODE_FOLLOWUP,
                                                   petugas__isnull=False)
                    .values("petugas_id").annotate(n=Count("pk")).values_list("petugas_id", "n"))
    ditangani = dict(Calon.objects.filter(periode=st.periode, petugas_followup__isnull=False)
                     .values("petugas_followup_id").annotate(n=Count("pk")).values_list("petugas_followup_id", "n"))
    staf = User.objects.filter(is_active=True, profil__sekolah=st.periode.sekolah_id).order_by("first_name", "username")
    for u in staf:
        t_saya = [t for t in tugas if t.penanggung_jawab_id == u.pk]
        baris = {
            "user": u,
            "tugas": len(t_saya),
            "selesai": sum(1 for t in t_saya if t.status == Tugas.Status.SELESAI),
            "terlambat": sum(1 for t in t_saya if t.status != Tugas.Status.SELESAI and t.tgl_tenggat
                             and t.tgl_tenggat < hari_ini),
            "followup": followup.get(u.pk, 0),
            "calon": ditangani.get(u.pk, 0),
        }
        if any(v for k, v in baris.items() if k != "user"):
            st.tim.append(baris)
    st.tim.sort(key=lambda b: (-b["followup"], -b["selesai"]))
    st._tugas_terlambat = sum(1 for t in tugas if t.status != Tugas.Status.SELESAI and t.tgl_tenggat
                              and t.tgl_tenggat < hari_ini)


def _aktivitas_bulan(st, calon, bulan):
    awal = timezone.make_aware(datetime.datetime.combine(bulan.replace(day=1), datetime.time.min))
    akhir = _akhir_hari(akhir_bulan(bulan))
    tgl_daftar = tanggal_jadi_pendaftar(st.periode)
    tugas = Tugas.objects.filter(periode=st.periode, bulan=bulan.replace(day=1))
    st.aktivitas_bulan = {
        "bulan": bulan.replace(day=1),
        "calon_baru": sum(1 for c in calon if awal <= c.created_at <= akhir),
        "pendaftar_baru": sum(1 for c in calon if c.status in STATUS_PENDAFTAR
                              and awal <= tgl_daftar.get(c.pk, c.created_at) <= akhir),
        "followup": RiwayatFollowUp.objects.filter(calon__periode=st.periode, metode__in=METODE_FOLLOWUP,
                                                   tanggal__range=(awal, akhir)).count(),
        "tugas": tugas.count(),
        "tugas_selesai": tugas.filter(status=Tugas.Status.SELESAI).count(),
        "acara": st.periode.acara_set.filter(tanggal__range=(bulan.replace(day=1), akhir_bulan(bulan))).count(),
    }


def _rekomendasi(st, calon):
    """Aturan sederhana (SPEC 7.8). Setiap item: (tingkat, teks)."""
    r = st.rekomendasi
    ind = st.indikator
    if ind.get("ada_target") and ind.get("warna_calon") == "merah":
        r.append(("merah", f"Progres calon bulan ini merah ({ind['persen_calon']:.0f}% dari target "
                           f"{ind['target_calon']}): tambah kegiatan kunjungan/acara."))
    elif ind.get("ada_target") and ind.get("warna_pendaftar") == "merah" and ind.get("target_pendaftar"):
        r.append(("merah", f"Pendaftar baru {ind['persen_pendaftar']:.0f}% dari target bulan ini: "
                           "percepat follow-up calon berstatus Tertarik."))

    if len(calon) >= MIN_CALON_UNTUK_ATURAN:
        for s in st.per_sekolah_asal:
            if s["nama"] != "(tidak diisi)" and s["calon"] / len(calon) >= AMBANG_SEKOLAH_DOMINAN:
                r.append(("info", f"{s['nama']} menyumbang {s['porsi']:.0f}% calon: jadwalkan kunjungan kedua."))

    berbayar = [d for d in st.per_sumber if d["biaya"] and d["calon"] >= MIN_CALON_UNTUK_ATURAN]
    if len(berbayar) >= 2 and getattr(st, "_konversi_total", None):
        median = statistics.median(d["biaya_per_calon"] for d in berbayar)
        for d in berbayar:
            if d["biaya_per_calon"] >= median and (d["konversi"] or 0) < 0.5 * st._konversi_total:
                r.append(("kuning", f"Sumber “{d['sumber'].nama}” biayanya tinggi tetapi konversinya rendah "
                                    f"({d['konversi'] or 0:.0f}%): pertimbangkan dihentikan."))

    batas = _akhir_hari(st.hari_ini - datetime.timedelta(days=HARI_BELUM_DIHUBUNGI + 1))
    belum = sum(1 for c in calon if c.status == StatusCalon.BARU and c.created_at <= batas)
    if belum:
        r.append(("kuning", f"Ada {belum} calon belum dihubungi lebih dari 3 hari."))

    kurang = [k for k in st.per_jurusan if k["kuota"] and (k["persen_isi"] or 0) < 50]
    if len(kurang) == 1:
        k = kurang[0]
        r.append(("info", f"Jurusan {k['jurusan'].nama} baru terisi {k['persen_isi'] or 0:.0f}% kuota: "
                          f"perlu promosi khusus jurusan {k['jurusan'].kode}."))
    elif kurang:  # digabung agar tidak menenggelamkan rekomendasi lain
        daftar = ", ".join(f"{k['jurusan'].kode} ({k['persen_isi'] or 0:.0f}%)" for k in kurang)
        r.append(("info", f"{len(kurang)} jurusan baru terisi < 50% kuota: {daftar}. "
                          "Perlu promosi khusus jurusan tersebut."))

    if getattr(st, "_tugas_terlambat", 0):
        r.append(("kuning", f"{st._tugas_terlambat} tugas rencana kerja terlambat dari tenggat."))
