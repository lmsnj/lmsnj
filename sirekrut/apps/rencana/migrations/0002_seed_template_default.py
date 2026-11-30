"""
Seed template peta jalan default (SPEC bag. 7.2).

bulan_relatif dihitung dari bulan terakhir rekrutmen (Juli = 0):
Desember = -7, Januari = -6, Februari = -5, April = -3, Juni = -1.
"""
from django.db import migrations

NAMA_TEMPLATE = "Peta Jalan Default SPMB (Des–Jul)"

# (bulan_relatif, durasi_bulan, kategori, judul)
TUGAS_DEFAULT = [
    # Desember
    (-7, 1, "data", "Kumpulkan data asal sekolah murid kelas X & XI"),
    (-7, 1, "persiapan", "Tetapkan target per jurusan"),
    (-7, 1, "persiapan", "Bentuk tim & bagi peran"),
    (-7, 1, "data", "Wawancara 10–20 siswa kelas X: alasan memilih sekolah"),
    # Januari
    (-6, 1, "kunjungan", "Tentukan 10–20 MTs/SMP sasaran prioritas"),
    (-6, 1, "kunjungan", "Kirim surat izin kunjungan"),
    (-6, 1, "brosur", "Siapkan brosur, video profil & materi presentasi"),
    (-6, 1, "brosur", "Buat QR Code per sumber"),
    (-6, 1, "pendaftaran", "Buka pendaftaran gelombang 1"),
    (-6, 1, "referensi", "Rekrut perekrut referensi (alumni, wali santri, guru, guru BK mitra)"),
    # Februari–Maret
    (-5, 2, "kunjungan", "Kunjungan ke sekolah sasaran (sesuaikan jadwal Ramadan)"),
    (-5, 2, "brosur", "Sebar brosur ber-QR"),
    (-5, 2, "medsos", "Konten media sosial rutin (min. 3x/minggu)"),
    (-5, 2, "followup", "Follow-up calon baru maks. 3 hari setelah terdata"),
    # April–Mei
    (-3, 2, "acara", "Pelatihan/lomba untuk siswa MTs/SMP"),
    (-3, 2, "kunjungan", "Kunjungan kedua ke sekolah penyumbang terbanyak"),
    (-3, 2, "followup", 'Follow-up semua calon status "tertarik"'),
    (-3, 2, "pendaftaran", "Buka gelombang 2"),
    # Juni–Juli
    (-1, 2, "pendaftaran", "Gelombang akhir"),
    (-1, 2, "pendaftaran", "Daftar ulang"),
    (-1, 2, "evaluasi", "Evaluasi: sumber mana paling efektif"),
    (-1, 2, "referensi", "Ucapan terima kasih & apresiasi perekrut"),
]


def seed(apps, schema_editor):
    TemplatePetaJalan = apps.get_model("rencana", "TemplatePetaJalan")
    TemplateTugas = apps.get_model("rencana", "TemplateTugas")
    template, dibuat = TemplatePetaJalan.objects.get_or_create(
        nama=NAMA_TEMPLATE,
        defaults={
            "deskripsi": "Peta jalan rekrutmen 8 bulan (Desember–Juli) untuk SMK/SMA/MA swasta.",
            "is_default": True,
            "is_aktif": True,
        },
    )
    if not dibuat:
        return
    TemplateTugas.objects.bulk_create(
        TemplateTugas(template=template, bulan_relatif=b, durasi_bulan=d, kategori=k, judul=j, urutan=i)
        for i, (b, d, k, j) in enumerate(TUGAS_DEFAULT, 1)
    )


def hapus(apps, schema_editor):
    apps.get_model("rencana", "TemplatePetaJalan").objects.filter(nama=NAMA_TEMPLATE).delete()


class Migration(migrations.Migration):
    dependencies = [("rencana", "0001_initial")]
    operations = [migrations.RunPython(seed, hapus)]
