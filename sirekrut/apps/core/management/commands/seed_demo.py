"""
Isi data DEMO (SPEC bag. 11). Identitas sekolah & konten dibaca dari fixtures/demo_sekolah.json;
seluruh data calon/pendaftar FIKTIF dan dibuat acak tetapi selalu sama (seed tetap).

    python manage.py seed_demo            # gagal bila sekolah demo sudah ada
    python manage.py seed_demo --reset    # hapus sekolah demo (beserta datanya) lalu buat ulang

Kata sandi akun demo: variabel lingkungan DEMO_PASSWORD, atau dibuat acak & dicetak.
Akun `superadmin` yang SUDAH ADA tidak diubah kata sandinya.
"""
import datetime
import io
import json
import os
import random
import secrets
from decimal import Decimal
from pathlib import Path

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.files.base import ContentFile
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from apps.acara.models import Acara, PesertaAcara
from apps.akun.models import Peran
from apps.calon.models import Calon, RiwayatFollowUp, StatusCalon
from apps.core.choices import JenisSumber
from apps.pendaftaran.layanan import nomor_berikutnya
from apps.pendaftaran.models import BerkasPendaftaran, Pendaftaran, RiwayatStatusPendaftaran, StatusPendaftaran
from apps.promosi.models import FAQ, KontenPromosi, SekolahAsal, Sumber, Testimoni
from apps.referensi.models import Perekrut
from apps.rencana.generator import buat_rencana, susun_pratinjau
from apps.rencana.models import TemplatePetaJalan, Tugas
from apps.sekolah.models import Gelombang, Jurusan, KuotaJurusan, PeriodeRekrutmen, Sekolah

User = get_user_model()
D = datetime.date.fromisoformat
AKUN_DEMO = [("kepsek_demo", Peran.KEPALA_SEKOLAH, "Kepala Sekolah Demo"),
             ("humas_demo", Peran.ADMIN_SEKOLAH, "Ketua Humas Demo"),
             ("panitia_demo", Peran.ANGGOTA, "Panitia Demo")]
# Sebaran status 60 calon (SPEC: status acak)
SEBARAN_STATUS = ([StatusCalon.BARU] * 15 + [StatusCalon.DIHUBUNGI] * 12 + [StatusCalon.TERTARIK] * 15
                  + [StatusCalon.MENDAFTAR] * 8 + [StatusCalon.DAFTAR_ULANG] * 3
                  + [StatusCalon.TIDAK_TERTARIK] * 4 + [StatusCalon.TIDAK_BISA_DIHUBUNGI] * 3)
URUTAN_STATUS = [StatusCalon.BARU, StatusCalon.DIHUBUNGI, StatusCalon.TERTARIK, StatusCalon.MENDAFTAR,
                 StatusCalon.DAFTAR_ULANG]


def png_kecil():
    from PIL import Image

    buf = io.BytesIO()
    Image.new("RGB", (60, 80), (5, 150, 105)).save(buf, "PNG")
    return buf.getvalue()


class Command(BaseCommand):
    help = "Isi data demo (sekolah pilot, periode, jurusan, rencana, 60 calon fiktif, perekrut, acara, akun)."

    def add_arguments(self, parser):
        parser.add_argument("--reset", action="store_true",
                            help="Hapus sekolah demo (dan akun stafnya) lalu buat ulang. Data sekolah itu HILANG.")
        parser.add_argument("--data", default=str(Path(settings.BASE_DIR) / "fixtures" / "demo_sekolah.json"))

    def handle(self, *args, reset, data, **opts):
        try:
            self.d = json.loads(Path(data).read_text(encoding="utf-8"))
        except (OSError, ValueError) as e:
            raise CommandError(f"Tidak bisa membaca {data}: {e}")
        slug = self.d["sekolah"]["slug"]
        lama = Sekolah.objects.filter(slug=slug).first()
        if lama and not reset:
            raise CommandError(f"Sekolah '{slug}' sudah ada. Jalankan dengan --reset untuk menghapus & membuat ulang "
                               "(SEMUA data sekolah itu akan hilang).")
        self.rnd = random.Random(2027)
        self.sandi = os.environ.get("DEMO_PASSWORD") or secrets.token_urlsafe(9)
        with transaction.atomic():
            if lama:
                User.objects.filter(profil__sekolah=lama, is_superuser=False).delete()
                User.objects.filter(username__in=[u for u, *_ in AKUN_DEMO]).delete()
                lama.delete()
            self.buat()
        self.cetak_ringkasan()

    # ------------------------------------------------------------------ langkah

    def buat(self):
        d, rnd = self.d, self.rnd
        hari_ini = timezone.localdate()
        s = Sekolah.objects.create(**d["sekolah"], status_langganan=Sekolah.StatusLangganan.AKTIF,
                                   tgl_berakhir_langganan=hari_ini + datetime.timedelta(days=365))
        self.sekolah = s
        pd = d["periode"]
        p = PeriodeRekrutmen.objects.create(
            sekolah=s, nama=pd["nama"], tgl_mulai=D(pd["tgl_mulai"]), tgl_selesai=D(pd["tgl_selesai"]),
            target_total=pd["target_total"], rasio_daftar=Decimal(pd["rasio_daftar"]),
            rasio_daftar_ulang=Decimal(pd["rasio_daftar_ulang"]), is_aktif=True)
        self.periode = p

        self.jurusan = []
        for i, (kode, nama, kuota, prospek) in enumerate(d["jurusan"], 1):
            j = Jurusan.objects.create(sekolah=s, kode=kode, nama=nama, urutan=i, prospek_kerja=prospek)
            KuotaJurusan.objects.create(periode=p, jurusan=j, kuota=kuota)
            self.jurusan.append(j)

        for i, (nama, buka, tutup, biaya) in enumerate(d["gelombang"]):
            buka = D(buka)
            if i == 0:  # agar pendaftaran online bisa langsung dicoba
                buka = min(buka, hari_ini)
            Gelombang.objects.create(periode=p, nama=nama, tgl_buka=buka, tgl_tutup=D(tutup), biaya_pendaftaran=biaya)
        self.gel1 = p.gelombang_set.order_by("tgl_buka").first()

        self.akun()
        template = TemplatePetaJalan.objects.filter(is_default=True).first()
        buat_rencana(p, susun_pratinjau(p, pd["target_total"], pd["target_calon"], p.tgl_mulai,
                                        p.tgl_selesai.replace(day=1), template))
        staf = [self.users["humas_demo"], self.users["panitia_demo"]]
        for t in Tugas.objects.filter(periode=p):
            t.penanggung_jawab = rnd.choice(staf)
            if t.bulan <= hari_ini.replace(day=1) + datetime.timedelta(days=31) and rnd.random() < 0.5:
                t.status = rnd.choice([Tugas.Status.PROSES, Tugas.Status.SELESAI])
            t.save()

        kec = d["kecamatan"]
        self.sekolah_asal = [
            SekolahAsal.objects.create(sekolah=s, nama=f"MTs Contoh {i}", jenjang="MTs" if i % 3 else "SMP",
                                       kecamatan=kec[i % len(kec)], kabupaten=s.kabupaten,
                                       prioritas=["tinggi", "sedang", "rendah"][i % 3],
                                       nama_kontak=f"Guru BK Contoh {i}", no_wa_kontak=f"62812010000{i:02d}")
            for i in range(1, 16)]
        self.sumber = [
            Sumber.objects.create(periode=p, jenis=JenisSumber.KUNJUNGAN, nama=f"Kunjungan {sa.nama}",
                                  sekolah_asal=sa, tanggal=hari_ini - datetime.timedelta(days=40 - i * 5), biaya=150000)
            for i, sa in enumerate(self.sekolah_asal[:5])]
        self.sumber += [
            Sumber.objects.create(periode=p, jenis=JenisSumber.BROSUR, nama="Brosur Gelombang 1", biaya=750000,
                                  tanggal=hari_ini - datetime.timedelta(days=45)),
            Sumber.objects.create(periode=p, jenis=JenisSumber.MEDSOS, nama="Instagram & Status WA", biaya=0),
        ]
        self.perekrut = [
            Perekrut.objects.create(periode=p, nama=f"Perekrut Demo {i}", kategori=kat,
                                    no_wa=f"62812020000{i:02d}", keterangan_hadiah="Apresiasi per calon yang daftar ulang.")
            for i, kat in enumerate(["alumni", "wali_santri", "guru", "guru_bk_mitra", "alumni"], 1)]
        # Skema insentif contoh (Tahap 10): guru tidak mendapat insentif, jurusan baru lebih besar, bonus capaian.
        from apps.insentif.models import AturanInsentif, BonusCapaian, SkemaInsentif

        skema = SkemaInsentif.objects.create(
            periode=p, is_aktif=True, nominal_dasar=100000, masa_tunggu_hari=14, kategori_dikecualikan=["guru"],
            keterangan_publik="Insentif dicairkan setiap akhir bulan setelah siswa daftar ulang dan dikonfirmasi orang tua.")
        jurusan_akhir = s.jurusan_set.order_by("-urutan", "-pk").first()
        if jurusan_akhir:
            AturanInsentif.objects.create(skema=skema, jurusan=jurusan_akhir, nominal=150000)
        AturanInsentif.objects.create(skema=skema, kategori="guru_bk_mitra", nominal=75000)
        BonusCapaian.objects.create(skema=skema, jumlah_minimal=5, jenis="per_siswa", nominal=25000)
        # Alur persetujuan contoh: Ketua Humas memverifikasi, Kepala Sekolah menyetujui.
        from apps.insentif.kewajiban import siapkan_perekrut_guru
        from apps.insentif.models import TahapPersetujuan

        TahapPersetujuan.objects.create(skema=skema, urutan=1, nama="Verifikasi Ketua Humas", peran=Peran.ADMIN_SEKOLAH)
        TahapPersetujuan.objects.create(skema=skema, urutan=2, nama="Persetujuan Kepala Sekolah",
                                        peran=Peran.KEPALA_SEKOLAH)
        # Kewajiban guru sertifikasi: minimal 5 siswa, kurang Rp200.000/siswa, nol Rp1.000.000.
        skema.kewajiban_aktif = True
        skema.save()
        panitia = self.users["panitia_demo"].profil
        panitia.wajib_rekrut, panitia.jabatan = True, "Guru Produktif (sertifikasi)"
        panitia.save()
        siapkan_perekrut_guru(p)

        self.acara_lalu = Acara.objects.create(
            periode=p, nama="Pelatihan Desain Grafis untuk Siswa MTs", jenis="pelatihan",
            tanggal=hari_ini - datetime.timedelta(days=14), lokasi="Lab DKV", kuota_peserta=40,
            deskripsi="Belajar dasar desain poster dengan aplikasi gratis.")
        self.acara_depan = Acara.objects.create(
            periode=p, nama="Lomba Coding Pelajar MTs/SMP", jenis="lomba",
            tanggal=hari_ini + datetime.timedelta(days=20), lokasi="Lab RPL", kuota_peserta=30,
            deskripsi="Lomba membuat program sederhana, terbuka untuk siswa kelas IX.")

        self.calon()
        self.konten()

    def akun(self):
        self.users = {}
        su = User.objects.filter(username="superadmin").first()
        self.superadmin_baru = su is None
        if su is None:
            su = User.objects.create_superuser("superadmin", "", self.sandi)
        self.users["superadmin"] = su
        for i, (username, peran, nama) in enumerate(AKUN_DEMO, 1):
            u = User.objects.create_user(username, password=self.sandi, first_name=nama)
            u.profil.peran, u.profil.sekolah, u.profil.no_wa = peran, self.sekolah, f"62812030000{i:02d}"
            u.profil.save()
            self.users[username] = u

    def calon(self):
        d, rnd, p, s = self.d, self.rnd, self.periode, self.sekolah
        sekarang = timezone.now()
        status_list = SEBARAN_STATUS[:]
        rnd.shuffle(status_list)
        petugas = [self.users["humas_demo"], self.users["panitia_demo"]]
        sumber_acara = self.acara_lalu.sumber
        bobot_sumber = self.sumber + [sumber_acara] * 2 + [None] * 2
        self.calon_list = []
        for i, status in enumerate(status_list):
            jk = "L" if rnd.random() < 0.55 else "P"
            depan = rnd.choice(d["nama_depan_l"] if jk == "L" else d["nama_depan_p"])
            nama = f"{depan} {rnd.choice(d['nama_belakang'])} {chr(65 + i % 26)}"
            sumber = rnd.choice(bobot_sumber)
            perekrut = rnd.choice(self.perekrut) if rnd.random() < 0.2 else None
            if perekrut and not sumber:
                sumber = perekrut.sumber
            sa = sumber.sekolah_asal if sumber and sumber.sekolah_asal_id else rnd.choice(self.sekolah_asal)
            j1 = rnd.choice(self.jurusan[:4])
            c = Calon.objects.create(
                sekolah=s, periode=p, sumber=sumber, perekrut=perekrut, nama=nama, jenis_kelamin=jk,
                sekolah_asal=sa, kelas="IX", jurusan_minat_1=j1,
                jurusan_minat_2=rnd.choice([None] + [j for j in self.jurusan[:4] if j != j1]),
                nama_wali=f"Wali {nama.split()[0]}", no_wa_wali=f"6281299{i:06d}", alamat_desa=f"Desa Contoh {i % 9 + 1}",
                kecamatan=sa.kecamatan, kabupaten=s.kabupaten, status=StatusCalon.BARU,
                petugas_followup=rnd.choice(petugas) if status != StatusCalon.BARU or rnd.random() < 0.5 else None,
                persetujuan_data=True)
            dibuat = sekarang - datetime.timedelta(days=rnd.randint(1, 60), hours=rnd.randint(0, 10))
            Calon.objects.filter(pk=c.pk).update(created_at=dibuat)
            self.riwayat(c, status, dibuat)
            self.calon_list.append(c)
            if sumber == sumber_acara:
                PesertaAcara.objects.create(acara=self.acara_lalu, calon=c, hadir=rnd.random() < 0.8,
                                            waktu_hadir=timezone.now() - datetime.timedelta(days=14))
        for c in rnd.sample([c for c in self.calon_list if c.status == StatusCalon.TERTARIK], 6):
            Calon.objects.filter(pk=c.pk).update(
                tgl_followup_berikutnya=timezone.localdate() + datetime.timedelta(days=rnd.randint(-2, 3)))
        for c in self.calon_list:
            if c.status in (StatusCalon.MENDAFTAR, StatusCalon.DAFTAR_ULANG):
                self.pendaftaran(c)

    def riwayat(self, c, status_akhir, dibuat):
        """Jejak status realistis: baru → … → status akhir, tercatat di riwayat."""
        if status_akhir in URUTAN_STATUS:
            jalur = URUTAN_STATUS[1:URUTAN_STATUS.index(status_akhir) + 1]
        else:
            jalur = [StatusCalon.DIHUBUNGI, status_akhir]
        lama, waktu = StatusCalon.BARU, dibuat
        for st in jalur:
            waktu = min(waktu + datetime.timedelta(days=self.rnd.randint(1, 4)), timezone.now())
            RiwayatFollowUp.objects.create(calon=c, tanggal=waktu, petugas=c.petugas_followup,
                                           metode=self.rnd.choice(["wa", "telepon", "tatap_muka"]),
                                           hasil="Data demo", status_lama=lama, status_baru=st)
            lama = st
        c.status = status_akhir
        Calon.objects.filter(pk=c.pk).update(status=status_akhir)

    def pendaftaran(self, c):
        rnd = self.rnd
        status = (StatusPendaftaran.DAFTAR_ULANG if c.status == StatusCalon.DAFTAR_ULANG
                  else rnd.choice([StatusPendaftaran.MENUNGGU, StatusPendaftaran.TERVERIFIKASI,
                                   StatusPendaftaran.DITERIMA]))
        diterima = status in (StatusPendaftaran.DITERIMA, StatusPendaftaran.DAFTAR_ULANG)
        pdf = Pendaftaran.objects.create(
            periode=self.periode, gelombang=self.gel1, calon=c, no_pendaftaran=nomor_berikutnya(self.periode),
            status=status, nama_lengkap=c.nama, jenis_kelamin=c.jenis_kelamin, tempat_lahir=self.sekolah.kabupaten,
            tanggal_lahir=datetime.date(2012, rnd.randint(1, 12), rnd.randint(1, 28)), alamat_lengkap="Jl. Contoh No. 1",
            desa=c.alamat_desa, kecamatan=c.kecamatan, kabupaten=c.kabupaten, asal_sekolah=c.nama_sekolah_asal,
            nama_ayah=c.nama_wali, no_wa_utama=c.no_wa_wali, persetujuan_data=True,
            jurusan_pilihan_1=c.jurusan_minat_1, jurusan_pilihan_2=c.jurusan_minat_2,
            jurusan_diterima=c.jurusan_minat_1 if diterima else None, diajukan_pada=c.created_at,
            tgl_daftar_ulang=timezone.localdate() if status == StatusPendaftaran.DAFTAR_ULANG else None)
        valid = status != StatusPendaftaran.MENUNGGU
        for jenis, isi, ext in (("kk", b"%PDF-1.4\n%demo\n", "pdf"), ("akta", b"%PDF-1.4\n%demo\n", "pdf"),
                                ("foto", png_kecil(), "png")):
            BerkasPendaftaran.objects.create(pendaftaran=pdf, jenis=jenis, file=ContentFile(isi, f"{jenis}-demo.{ext}"),
                                             nama_asli=f"{jenis}-demo.{ext}",
                                             status_verifikasi="valid" if valid else "menunggu")
        RiwayatStatusPendaftaran.objects.create(pendaftaran=pdf, status_lama=StatusPendaftaran.DRAFT,
                                                status_baru=StatusPendaftaran.MENUNGGU, catatan="Data demo")
        if status != StatusPendaftaran.MENUNGGU:
            RiwayatStatusPendaftaran.objects.create(pendaftaran=pdf, status_lama=StatusPendaftaran.MENUNGGU,
                                                    status_baru=status, petugas=self.users["humas_demo"],
                                                    catatan="Data demo")

    def konten(self):
        k = self.d["konten"]
        KontenPromosi.objects.create(
            sekolah=self.sekolah, hero_judul=k["hero_judul"], hero_subjudul=k["hero_subjudul"],
            keunggulan=k["keunggulan"], pesantren_asrama=k["pesantren_asrama"],
            pesantren_keagamaan=k["pesantren_keagamaan"])
        for i, (tanya, jawab) in enumerate(k["faq"]):
            FAQ.objects.create(sekolah=self.sekolah, pertanyaan=tanya, jawaban=jawab, urutan=i)
        for i, (nama, ket, isi) in enumerate(k["testimoni"]):
            Testimoni.objects.create(sekolah=self.sekolah, nama=nama, keterangan=ket, isi=isi, urutan=i)

    def cetak_ringkasan(self):
        s = self.sekolah
        self.stdout.write(self.style.SUCCESS(f"Data demo dibuat untuk {s.nama} (/s/{s.slug}/)."))
        self.stdout.write(f"  Calon: {Calon.objects.filter(sekolah=s).count()} · Pendaftaran: "
                          f"{Pendaftaran.objects.filter(sekolah=s).count()} · Tugas: "
                          f"{Tugas.objects.filter(sekolah=s).count()} · Sekolah asal: "
                          f"{SekolahAsal.objects.filter(sekolah=s).count()}")
        akun = [u for u, *_ in AKUN_DEMO] + (["superadmin"] if self.superadmin_baru else [])
        sumber_sandi = "DEMO_PASSWORD" if os.environ.get("DEMO_PASSWORD") else "dibuat acak"
        self.stdout.write(f"  Akun: {', '.join(akun)} · kata sandi ({sumber_sandi}): {self.sandi}")
        if not self.superadmin_baru:
            self.stdout.write("  Akun superadmin sudah ada → kata sandinya TIDAK diubah.")
        self.stdout.write(self.style.WARNING("  Semua data calon & pendaftar FIKTIF. Jangan dipakai sebagai data asli."))
