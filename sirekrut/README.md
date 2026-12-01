# SIREKRUT — Sistem Promosi & Rekrutmen Murid Baru

Aplikasi Django multi-sekolah untuk membantu tim Humas sekolah merencanakan promosi,
mencatat calon murid beserta sumbernya, dan memantau progres terhadap target.
Spesifikasi lengkap ada di [`SPEC.md`](SPEC.md).

## Status pengerjaan

| Tahap | Isi | Status |
|---|---|---|
| 1 | Fondasi: settings, `.env`, core/akun/sekolah, tenant, login, layout, CRUD Sekolah/Periode/Jurusan/Kuota/Gelombang | ✅ Selesai |
| 2 | Rencana Kerja Humas: template peta jalan, wizard Buat Rencana Otomatis, papan tugas, target, indikator tenggat | ✅ Selesai |
| 3 | Sumber, QR & Calon Murid: sekolah asal, sumber + QR + cetak A4, form publik “Saya Tertarik”, tabel/pipeline, follow-up, WA, duplikat, import/export Excel | ✅ Selesai |
| 4 | Referensi & Acara: perekrut + link/QR pribadi + dashboard token + peringkat; acara + pendaftaran publik + absensi QR + WA terima kasih | ✅ Selesai |
| 5 | Halaman Promosi Publik: konten editable (hero, keunggulan, video, pesantren, galeri, testimoni, FAQ), landing page, meta share WA | ✅ Selesai |
| 6 | Pendaftaran Online: wizard 5 langkah + draft, berkas privat, nomor otomatis, cek status, kartu, verifikasi panitia, daftar ulang, sinkron Calon, sisa kuota | ✅ Selesai |
| 7 | Dashboard & Laporan: kartu, funnel, grafik vs target + hijau/kuning/merah, per sumber/sekolah/jurusan/wilayah, perekrut, kinerja tim, rekomendasi, export Excel, cetak laporan bulanan | ✅ Selesai |
| 8 | Notifikasi WA & Langganan: template pesan, mode link (tercatat) & gateway Fonnte/Wablas (antrian, jeda, batas harian), log, pengingat tugas & follow-up, langganan trial/aktif/habis (hanya-baca), kelola tim | ✅ Selesai |
| 9 | Siap Produksi: hardening (kunci login, honeypot, HTTPS/cookie, halaman error, system check), WhiteNoise, cache DB, passenger_wsgi, panduan cPanel, seed_demo, test menyeluruh | ✅ Selesai (Tailwind belum di-build, lihat di bawah) |
| 10 | Pusat Import (Excel/Word/CSV + mode cek) untuk pendaftaran kolektif, calon, sekolah asal, perekrut, jurusan & kuota, akun tim; jabatan tim; Insentif Perekrut: nominal dinamis (jurusan/gelombang/kategori), bonus capaian, jejak atribusi, konfirmasi orang tua via WA, bukti unggahan, verifikasi & pencairan | ✅ Selesai |

## Kebutuhan

- Python 3.12+ (sudah diuji di Python 3.14)
- Windows PowerShell / terminal apa pun

## Instalasi (Windows PowerShell)

```powershell
cd sirekrut
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env          # lalu isi SECRET_KEY (lihat komentar di file)
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```

Buka <http://127.0.0.1:8000/> dan masuk dengan akun superuser.

> Jika PowerShell menolak `venv\Scripts\activate`, jalankan sekali:
> `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`

## Data demo

```powershell
$env:DEMO_PASSWORD = "SandiDemo-2027!"   # opsional; tanpa ini sandi dibuat acak & dicetak
python manage.py seed_demo               # gagal bila sekolah demo sudah ada
python manage.py seed_demo --reset       # HAPUS sekolah demo beserta seluruh datanya, lalu buat ulang
```

Membuat sekolah pilot dari `fixtures/demo_sekolah.json` (periode SPMB 2027/2028, 6 jurusan & kuota,
target bulanan & per sumber, 22 tugas, 15 sekolah asal, 3 gelombang, 60 calon **fiktif**,
11 pendaftaran, 5 perekrut, 2 acara, konten halaman promosi) dan akun `superadmin`,
`kepsek_demo`, `humas_demo`, `panitia_demo`. Akun `superadmin` yang sudah ada tidak diubah sandinya.

## Menjalankan test

```powershell
python manage.py test
```

## Mencoba Tahap 1 di browser

1. Masuk sebagai superuser → otomatis berperan **Super Admin (CV)**.
2. Menu **Kelola Sekolah** → *Tambah Sekolah* (mis. nama, slug `smknj`, warna).
3. Klik **Kelola** pada sekolah itu (atau pilih di dropdown sidebar).
4. **Periode, Kuota & Gelombang** → *Tambah Periode* (target 200, rasio 0,35 & 0,85 → kebutuhan calon 673).
5. **Jurusan** → tambahkan jurusan.
6. Kembali ke detail periode → **Atur kuota** dan **+ Tambah gelombang**.
7. Halaman publik sekolah: <http://127.0.0.1:8000/s/smknj/>.
8. Akun staf sekolah dibuat lewat **Admin Django** (`/django-admin/`) → Users → tambah user,
   lalu pada bagian *Profil* pilih **peran** dan **sekolah**. Coba masuk sebagai peran
   *Kepala Sekolah* (hanya lihat) atau *Ketua Humas / Admin Sekolah* (kelola data).

## Mencoba Tahap 2 (Rencana Kerja) di browser

1. Pastikan sekolah punya **periode aktif** (dan sebaiknya jurusan).
2. Menu **Rencana Kerja** → **✨ Buat Rencana Otomatis**:
   - Langkah 1: target murid baru (mis. 200) & kuota per jurusan.
   - Langkah 2: bulan mulai & selesai (mis. Desember 2026 – Juli 2027) dan template.
   - Langkah 3: pratinjau (700 calon, 235 pendaftar, target bulanan, target per sumber,
     22 tugas) → **Buat Rencana**.
3. **Papan Tugas**: kolom per bulan (bulan berjalan disorot), ubah status langsung dari
   kartu, filter penanggung jawab/kategori/status, tampilan **Checklist**.
4. Tugas H-3 ditandai kuning, terlambat merah. Tombol **WA** muncul bila penanggung jawab
   punya no. WA (isi di Admin Django → Profil).
5. **Target**: tabel target kumulatif per bulan & per sumber (bisa diubah manual).

Template peta jalan global dikelola Super Admin di Admin Django → *Template peta jalan*.
Template default (tabel SPEC 7.2) dibuat otomatis oleh migrasi `rencana.0002`.

## Mencoba Tahap 3 (Sumber, QR & Calon) di browser

1. **Sumber & QR → Sekolah Asal**: tambah beberapa MTs/SMP sasaran.
2. **Sumber & QR → Tambah Sumber** (mis. “Brosur Gelombang 1”): buka detailnya untuk
   link pelacakan, **Unduh PNG**, atau **Cetak A4**.
3. Buka link pelacakan di tab lain (atau scan QR bila `SITE_URL` sudah diisi): isi form
   **Saya Tertarik** → halaman terima kasih + tombol WA Humas + brosur PDF (bila diunggah
   di Kelola Sekolah).
4. **Calon Murid**: calon tadi muncul dengan sumbernya. Coba filter, daftar
   “Follow-up hari ini” / “Belum dihubungi > 3 hari”, **Pipeline** (seret kartu antar
   kolom), detail calon → **Kirim WA ke wali** → catat follow-up.
5. Isi form minat lagi dengan nama & nomor yang sama → tidak dobel.
6. **Import Excel**: unduh template, isi, unggah; **Export Excel** di tabel calon.

## Mencoba Tahap 4 (Referensi & Acara) di browser

**Perekrut**
1. Menu **Perekrut → Tambah Perekrut** (isi no. WA). Di detailnya ada link pribadi `?ref=`,
   QR, dan **link dashboard** rahasia; tombol **Kirim kedua link via WA**.
2. Buka link pribadi di tab lain, isi form → calon tercatat dengan perekrut tsb
   (dan sumber “Referensi – nama”).
3. Buka link dashboard (tanpa login): jumlah calon, nama depan & status saja, tombol
   bagikan WA. **Buat ulang link dashboard** bila link tersebar.
4. Daftar perekrut = papan peringkat (🥇🥈🥉).

**Acara**
1. Menu **Acara → Tambah Acara** (otomatis membuat sumber promosi jenis acara).
2. Detail acara: link/QR pendaftaran publik (`/s/<slug>/acara/<id>/`), **Cetak QR absensi**.
3. Hari H: peserta scan QR absensi → masukkan no. WA wali → hadir (yang belum daftar
   bisa daftar di tempat). Atau petugas klik **Tandai hadir** di daftar peserta.
   Peserta hadir otomatis berstatus minimal *Tertarik*.
4. Setelah acara: **Kirim WA terima kasih + ajakan daftar** (satu per satu, tercatat).

## Mencoba Tahap 5 (Halaman Promosi) di browser

1. Sidebar **Pengaturan → Konten Halaman Promosi**:
   - **Halaman utama**: judul hero (apit kata dengan `*bintang*` agar kuning), slogan,
     gambar hero, 6 keunggulan berikon, tentang, video YouTube, teks pesantren, dan
     judul/deskripsi/gambar saat link dibagikan di WA.
   - **Profil & tampilan**: logo, warna utama, kontak, brosur PDF.
   - **Galeri** (unggah beberapa foto sekaligus), **Testimoni**, **FAQ**.
2. **Jurusan → Ubah**: isi *prospek kerja* (dipisah koma).
3. Klik **Lihat halaman publik ↗** → `/s/<slug>/`. Bagian yang kosong otomatis disembunyikan.
4. Cek tampilan share: tempel link di WA (perlu `SITE_URL` & aplikasi online agar gambar
   muncul).

## Mencoba Tahap 6 (Pendaftaran Online) di browser

1. Pastikan ada **gelombang yang sedang dibuka** (tanggal hari ini berada di antara tanggal
   buka–tutup): Pengaturan → Periode → detail → ubah gelombang.
2. Buka `/s/<slug>/daftar/` (atau tombol **Daftar Sekarang** di halaman publik). Isi 5 langkah;
   siapkan berkas KK, akta, pas foto (JPG/PNG/PDF ≤ 2 MB). Coba **Simpan dulu, lanjutkan
   nanti** lalu buka link draft di browser lain.
3. Setelah kirim: nomor `SPMB-<tahun>-0001`, kartu cetak (berisi QR verifikasi).
4. Panel **Pendaftaran**: keterisian kuota, detail → tandai berkas **Valid** →
   status *Terverifikasi* → *Diterima* (pilih jurusan) → *Daftar ulang*. Tombol **Kirim WA hasil**.
   Status calon ikut berubah; semua perubahan tercatat di riwayat.
5. `/s/<slug>/status/`: cek status dengan nomor + tanggal lahir.

Berkas pendaftaran disimpan di `PRIVATE_MEDIA_ROOT` (default `private_media/`, **di luar**
folder publik) dan hanya bisa dibuka lewat panel oleh staf sekolah yang bersangkutan
atau oleh pendaftar di sesinya sendiri.

## Mencoba Tahap 7 (Dashboard & Laporan) di browser

1. **Dashboard** (halaman pertama setelah login): kartu target/calon/pendaftar/daftar ulang,
   indikator **hijau/kuning/merah** bulan berjalan, grafik aktual vs target, funnel,
   efektivitas per sumber, jurusan vs kuota, sekolah asal teratas, perekrut teratas,
   rekomendasi otomatis.
2. Menu **Laporan**: semua tabel (per sumber/kampanye, sekolah asal, kecamatan, perekrut,
   kinerja tim), **Export Excel** (10 sheet), **Cetak** laporan bulanan untuk rapat, dan
   export data pendaftar.
3. Indikator & grafik butuh target bulanan → jalankan **Buat Rencana Otomatis** dulu.

Definisi angka: *pendaftar* = calon berstatus mendaftar/daftar ulang; *daftar ulang* =
murid pasti; *% tercapai* = daftar ulang ÷ target. Rekomendasi rule-based ada di
`apps/dashboard/statistik.py` (`_rekomendasi`).

## Mencoba Tahap 8 (WhatsApp, Langganan, Tim) di browser

**WhatsApp** — Pengaturan → *WhatsApp & Template*
- **Template pesan**: ubah kata-kata tiap jenis pesan (placeholder `{nama}`, `{sekolah}`,
  `{jurusan}`, `{no_pendaftaran}`, `{link}`, …) dengan pratinjau; bisa dikembalikan ke bawaan.
- **Mode link** (default): semua tombol WA membuka wa.me dengan pesan terisi dan tercatat di
  **Log pesan**.
- **Mode gateway**: isi token Fonnte/Wablas → tombol WA menjadi “(otomatis)” dan pesan masuk
  antrian. Juga otomatis: sambutan setelah form minat, konfirmasi setelah pendaftaran dikirim,
  dan pengingat harian. Pendaftaran → **Ingatkan yang belum daftar ulang** (kirim massal).
- Server perlu menjalankan (cron):

  ```
  * * * * *  cd /path/sirekrut && venv/bin/python manage.py kirim_wa
  0 7 * * *  cd /path/sirekrut && venv/bin/python manage.py buat_pengingat
  ```

  Windows (uji lokal): `python manage.py kirim_wa` dan `python manage.py buat_pengingat`.

**Kelola tim** — Pengaturan → *Tim*: tambah anggota (username + sandi awal), atur peran &
no. WA, nonaktifkan, atur ulang sandi.

**Langganan** — Super Admin → *Langganan*: sekolah baru otomatis **trial 30 hari**;
**Perpanjang** (1–24 bulan, nominal, catatan) & **Nonaktifkan/Aktifkan**. Saat habis/nonaktif:
panel sekolah **hanya-baca** (banner merah), WA otomatis berhenti; halaman publik tetap
tampil, formulir publik ditutup hanya bila dinonaktifkan.

## Mencoba Tahap 10 (Pusat Import & Insentif Perekrut) di browser

**Pusat Import** (menu *Pengaturan → Pusat Import*): unduh template **Excel atau Word**, isi, unggah.
Centang **Cek dulu** untuk melihat hasil tanpa menyimpan, lalu unggah lagi tanpa centang.

| Jenis | Catatan |
|---|---|
| Pendaftaran kolektif | Satu MTs/guru BK/perekrut mendaftarkan banyak siswa: langsung bernomor, status *Menunggu verifikasi*, berkas menyusul. Pilih asal sekolah, perekrut, sumber, gelombang untuk seluruh rombongan. NISN/nama+WA dobel dilewati, kuota jurusan dicek. |
| Calon murid | Seperti sebelumnya + kolom kode perekrut; kini juga Word/CSV. |
| Sekolah asal, perekrut, jurusan & kuota | Nama/kode yang sudah ada diperbarui (sekolah asal, jurusan) atau dilewati (perekrut). |
| Akun tim | Semua Waka & Kajur sekaligus, kolom **Jabatan**; sandi awal acak ditampilkan sekali. |

**Insentif Perekrut** (menu *Insentif Perekrut*):

1. *Pengaturan nominal*: aktifkan skema, pilih pemicu (mendaftar/diterima/**daftar ulang**), nominal dasar,
   masa tunggu, wajib konfirmasi orang tua, kategori yang dikecualikan. Tambah **aturan nominal khusus**
   per jurusan/gelombang/kategori (yang paling spesifik dipakai) dan **bonus capaian** (per siswa mulai
   siswa ke-N, atau bonus sekali).
2. Klaim dibuat **otomatis** untuk setiap calon yang punya perekrut dan ikut berubah bersama status siswa
   (mundur → batal). Nominal dihitung ulang sampai klaim disetujui (lalu dikunci).
3. Halaman klaim menampilkan **bukti atribusi** dan penilaian *kuat/sedang/lemah*:
   jejak link/QR perekrut (otomatis, tidak bisa diubah), siswa sudah terdata sebelum perekrut,
   diklaim >1 perekrut, no. WA perekrut = keluarga siswa, **konfirmasi orang tua** (tombol WA berisi link
   satu-klik; atau dicatat manual dari telepon), bukti unggahan (panitia atau perekrut dari dashboardnya).
4. Setujui (wajib alasan bila orang tua belum mengonfirmasi; ditolak otomatis bila orang tua membantah) →
   *Rekap & pencairan* → **Cairkan** dengan bukti transfer → status *Dibayar*. Ekspor Excel tersedia.
5. Perekrut melihat insentif & mengunggah bukti di dashboard pribadinya (link token).

**PJ sekolah asal** (guru BK/penanggung jawab di MTs/SMP): di form perekrut isi *PJ untuk sekolah asal*.
Semua siswa dari sekolah itu otomatis dihitung untuk PJ (klaim dasar *PJ sekolah*), cair setelah syarat
(bawaan: **daftar ulang**). Kebijakan bila siswa juga dibawa perekrut lain diatur di skema
(PJ dapat bila tanpa perekrut lain / keduanya dapat / PJ tidak dihitung). Satu PJ per sekolah per periode.
Bukti: asal sekolah cocok, ijazah/SKL terverifikasi atau formulir, konfirmasi orang tua.

**Persetujuan dinamis** (*Pengaturan nominal → 4. Alur persetujuan*): tahap berurutan, masing-masing
berdasarkan **peran** (mis. Kepala Sekolah) dan/atau **orang tertentu** (mis. Bendahara), opsional hanya untuk
klaim mulai nominal tertentu. Satu orang hanya boleh memutuskan satu tahap per klaim, dan **tidak ada yang boleh
memutuskan klaim miliknya sendiri**. Pemutus melihat “N klaim menunggu keputusan Anda”. Tanpa tahap = satu
persetujuan Ketua Humas/Admin.

**Kewajiban rekrut guru** (mis. guru sertifikasi): centang *Wajib membawa siswa* di Tim (atau kolom di import
akun tim) → guru otomatis punya link/QR perekrut dan menu **Kewajiban Rekrut Saya**. Aktifkan & atur angkanya di
skema: minimal N siswa (bawaan 5), penggantian per siswa yang kurang (Rp200.000), penggantian bila nol
(Rp1.000.000). Siswa dihitung **sah** hanya bila klaimnya lulus semua tahap persetujuan **dan** (bawaan)
dibenarkan orang tua; yang masih diproses ditampilkan terpisah. Rekap & ekspor di *Insentif → Kewajiban guru*.

**Akun perekrut & kunci klaim**: perekrut bisa punya akun login sendiri (peran **Perekrut**; dibuat dari
detail perekrut → *Buat akun login perekrut*, dari Tim, atau import akun tim). Guru wajib rekrut memakai akunnya
sendiri. Menu **Siswa Bawaan Saya**: daftar siswa bawaan + status klaim + link/QR, dan **Tambah siswa bawaan**
(NISN wajib). Satu siswa hanya bisa diklaim satu orang: dikenali lewat NISN, atau no. WA wali + nama mirip, dan
nama mirip dari sekolah asal yang sama ditahan untuk dicek panitia. Siswa yang sudah diklaim tidak bisa diklaim
orang lain (nama pengklaim tidak ditampilkan); di form calon panel, kolom perekrut terkunci kecuali untuk
Ketua Humas/Admin, dan setiap pemindahan tercatat di jejak atribusi. Peran Perekrut tidak bisa melihat data lain.

**Pendaftaran relawan mandiri**: bagikan link `/s/<slug>/jadi-perekrut/` (ada di *Perekrut → Pendaftaran
relawan*, plus QR & tombol bagikan WA; juga tampil di halaman promosi). Pendaftar mengisi data diri, opsional
memilih MTs/SMP tempatnya menjadi PJ, serta membuat username & sandi sendiri (disimpan ter-hash). Humas cukup
mencentang lalu **Setujui** (bisa sekaligus banyak; kategori bisa dikoreksi) → akun login + link/QR pribadi
langsung aktif, lalu tombol *Kirim info akun via WA*. No. WA/username dobel ditolak, ada honeypot & batas kiriman.
Buka/tutup lewat data sekolah (*buka pendaftaran relawan/perekrut*).

Data demo (`seed_demo`) sudah berisi skema contoh: Rp100.000 per siswa daftar ulang, jurusan terakhir
Rp150.000, guru BK mitra Rp75.000, guru tidak mendapat insentif, bonus +Rp25.000 mulai siswa ke-5.

## Peran & hak akses

| Peran | Hak |
|---|---|
| Super Admin (CV) | Kelola semua sekolah & langganan, pilih sekolah yang dikelola, Admin Django (tidak terkena mode hanya-baca) |
| Ketua Humas / Admin Sekolah | Kelola semua data sekolahnya; wizard; Pusat Import; pengaturan WA & template; kelola tim; atur, setujui & cairkan insentif perekrut |
| Kepala Sekolah | Lihat saja + laporan & export Excel (termasuk melihat insentif, tanpa menyetujui) |
| Anggota Tim / Panitia | Lihat (kecuali insentif); input & follow-up calon; absensi & WA acara; verifikasi berkas & ubah status pendaftaran; ubah tugas yang ditugaskan kepadanya |

Izin disimpan sebagai Django Groups dan disinkronkan otomatis setiap `migrate`
(lihat `apps/akun/peran.py`).

## Struktur & konsep penting

```
config/settings/   base.py, dev.py (default), prod.py
config/formats/id/ format tanggal "30 November 2026" & titik ribuan
apps/core/         BaseModel, SekolahScopedModel, SekolahScopedMixin, context processor
apps/akun/         Profil (peran, sekolah, no_wa), login username/email, grup peran
apps/sekolah/      Sekolah, PeriodeRekrutmen, Jurusan, KuotaJurusan, Gelombang
apps/rencana/      TemplatePetaJalan, TemplateTugas, TargetBulanan, TargetSumber, Tugas
                   generator.py = logika "Buat Rencana Otomatis"
apps/promosi/      SekolahAsal, Sumber (kode unik + QR); KontenPromosi, FotoGaleri,
                   Testimoni, FAQ (halaman promosi publik)
apps/calon/        Calon, RiwayatFollowUp (sekaligus audit status), form publik minat,
                   excel.py (import/export), pesan.py (template WA mode link),
                   layanan.py (simpan calon dari form publik + cek duplikat)
apps/referensi/    Perekrut (kode ref, token dashboard, sumber otomatis)
apps/acara/        Acara (sumber otomatis, token absensi), PesertaAcara
apps/notifikasi/   TemplatePesan, LogPesan; wa.py (mode link/gateway, antrian), gateway.py
                   (Fonnte/Wablas), registry.py (jenis pesan), pengingat.py; perintah
                   kirim_wa & buat_pengingat
apps/langganan/    PerpanjanganLangganan, middleware hanya-baca
apps/dashboard/    statistik.py (semua angka dashboard/laporan & rekomendasi), excel.py
apps/pendaftaran/  Pendaftaran, BerkasPendaftaran (penyimpanan privat), RiwayatStatusPendaftaran;
                   layanan.py = kuota, nomor, kirim, alur status & sinkron Calon
templates/         base_admin.html, base_public.html, base_auth.html
```

- **Multi-tenant**: semua data operasional mewarisi `SekolahScopedModel` (FK `sekolah`)
  dan view panel wajib memakai `SekolahScopedMixin`, yang menyaring queryset ke sekolah
  user. Objek sekolah lain menghasilkan 404. `Model.objects.for_sekolah(sekolah)` tersedia
  untuk query manual.
- **Periode aktif**: hanya satu per sekolah; mengaktifkan satu periode menonaktifkan yang lain.
- **Tema**: warna `Sekolah.warna_utama` menjadi CSS variable dan kelas Tailwind `utama`.
- Frontend: Tailwind (CDN untuk tahap awal), HTMX, Alpine.js.

## Produksi (ringkas — panduan cPanel lengkap di Tahap 9)

- Set `DJANGO_SETTINGS_MODULE=config.settings.prod`, isi `SECRET_KEY`, `ALLOWED_HOSTS`,
  `DATABASE_URL` di `.env`.
- `python manage.py migrate` dan `python manage.py collectstatic`.

## Deploy ke cPanel (Setup Python App)

Kebutuhan hosting: cPanel dengan menu **Setup Python App**, Python **3.10+**
(disarankan 3.12), MySQL 8 / MariaDB 10.5+, SSL (AutoSSL/Let's Encrypt), akses Terminal.
Contoh di bawah memakai subdomain `sirekrut.sekolah.sch.id` dan username cPanel `AKUN`.

**1. Buat paket di komputer Anda**
```powershell
python deploy\buat_paket.py
```
Hasilnya `dist\sirekrut-TANGGAL.zip` (tanpa `.env`, database lokal, venv, dan berkas
pendaftaran) beserta **SECRET_KEY baru**; simpan kuncinya.

**2. Siapkan di cPanel**
- *Domains/Subdomains*: buat subdomain, catat document root-nya (mis. `/home/AKUN/sirekrut.sekolah.sch.id`).
- *MySQL Databases*: buat database + user, beri **ALL PRIVILEGES**.
- *SSL/TLS Status*: jalankan AutoSSL untuk subdomain tersebut.
- *File Manager*: unggah ZIP ke `/home/AKUN/`, **Extract** menjadi folder `/home/AKUN/sirekrut`
  (di luar `public_html`).

**3. Setup Python App → Create Application**
- Python version 3.12 (atau tertinggi yang tersedia ≥ 3.10)
- Application root: `sirekrut` · Application URL: subdomain tadi
- Application startup file: `passenger_wsgi.py` · Entry point: `application`
- Environment variable: `DJANGO_SETTINGS_MODULE` = `config.settings.prod`
- Klik *Create*, lalu salin perintah `source /home/AKUN/virtualenv/sirekrut/3.12/bin/activate && cd /home/AKUN/sirekrut` di bagian atas.

**4. Isi `.env`** — salin `deploy/env.produksi.contoh` menjadi `/home/AKUN/sirekrut/.env`
lalu ganti semua `<...>` (SECRET_KEY dari langkah 1, domain, DATABASE_URL, ADMIN_URL,
STATIC_ROOT & MEDIA_ROOT di document root subdomain, PRIVATE_MEDIA_ROOT di luar document root).

**5. Terminal cPanel** — tempel perintah `source …` dari langkah 3, lalu:
```bash
bash deploy/pasca_unggah.sh        # pasang paket, migrate, cache, collectstatic, check, restart
python manage.py createsuperuser   # sekali saja
```
Buka `https://sirekrut.sekolah.sch.id/akun/masuk/`, masuk sebagai super admin, buat sekolah
pertama dan akun Ketua Humas-nya. (Data demo: `python manage.py seed_demo` — jangan di sekolah sungguhan.)

**6. Cron Jobs** (ganti `3.12` sesuai versi Anda):
```
* * * * *  cd /home/AKUN/sirekrut && /home/AKUN/virtualenv/sirekrut/3.12/bin/python manage.py kirim_wa >/dev/null 2>&1
0 6 * * *  cd /home/AKUN/sirekrut && /home/AKUN/virtualenv/sirekrut/3.12/bin/python manage.py buat_pengingat >/dev/null 2>&1
0 3 * * 0  cd /home/AKUN/sirekrut && /home/AKUN/virtualenv/sirekrut/3.12/bin/python manage.py clearsessions >/dev/null 2>&1
```
(`kirim_wa` hanya perlu bila memakai gateway WA.) Cron & terminal otomatis memakai pengaturan
produksi karena `.env` berisi `DJANGO_SETTINGS_MODULE=config.settings.prod`.

**Memperbarui aplikasi**: buat ZIP baru, extract menimpa folder `sirekrut` (`.env`, media,
dan berkas privat tidak tersentuh karena tidak ada di ZIP), lalu `bash deploy/pasca_unggah.sh`.

**Cadangan**: unduh database lewat *phpMyAdmin → Export* dan folder `sirekrut_private` +
media secara berkala (mis. dengan *Backup* cPanel).

**Bila error 500**: lihat `logs/app.log` (LOG_FILE) dan `stderr.log` di folder aplikasi;
pastikan `.env` lengkap — aplikasi sengaja menolak jalan bila SECRET_KEY/ALLOWED_HOSTS kosong.

### Deploy di hosting LMS Sigma (repo lmsnj, akun cPanel `sigmatek`)

SIREKRUT berada di folder `sirekrut/` repo **lmsnj** dan ikut ter-deploy oleh `.cpanel.yml`
di akar repo (setelah langkah LMS): folder disalin ke `/home/sigmatek/sirekrut`, lalu
`deploy/cpanel_deploy.sh` mencadangkan database, pip install, migrate, collectstatic, restart.
Selama Python App/`.env` SIREKRUT belum ada, bagian ini dilewati tanpa mengganggu LMS.
Workflow GitHub **Test SIREKRUT** menjalankan seluruh test setiap ada perubahan di `sirekrut/`.

Persiapan sekali di cPanel:
1. **Domains → Create A New Domain/Subdomain** `rekrut.sigmateknologi.my.id`, document root
   `/home/sigmatek/rekrut.sigmateknologi.my.id`. Subdomain eksplisit ini mengalahkan wildcard
   sekolah LMS (`*.sigmateknologi.my.id`); jangan pakai kode sekolah LMS `rekrut`.
2. **SSL/TLS Status** → pastikan subdomain tersebut ber-SSL (Run AutoSSL bila perlu).
3. Git Version Control → repo `lmsnj` → **Update from Remote** → **Deploy HEAD Commit**
   (menyalin kode ke `/home/sigmatek/sirekrut`; deploy SIREKRUT masih "dilewati").
4. **Setup Python App → Create**: Python 3.12, Application root `sirekrut`, URL
   `rekrut.sigmateknologi.my.id`, startup file `passenger_wsgi.py`, entry point `application`.
5. Salin `deploy/env.sigmatek.contoh` menjadi `/home/sigmatek/sirekrut/.env`, isi SECRET_KEY & ADMIN_URL.
6. **Deploy HEAD Commit** sekali lagi → kali ini SIREKRUT ikut dipasang (cek `~/sirekrut/logs/deploy.log`).
7. Terminal: `source /home/sigmatek/virtualenv/sirekrut/3.12/bin/activate && cd ~/sirekrut`
   lalu `python manage.py createsuperuser`.
8. Cron Jobs:
   `0 6 * * * cd /home/sigmatek/sirekrut && /home/sigmatek/virtualenv/sirekrut/3.12/bin/python manage.py buat_pengingat >/dev/null 2>&1`
   (+ `kirim_wa` tiap menit bila memakai gateway WA), dan cadangan harian
   `0 1 * * * cp /home/sigmatek/sirekrut/db.sqlite3 ~/backup/sirekrut-$(date +\%F).sqlite3; tar czf ~/backup/sirekrut-privat-$(date +\%F).tgz -C ~ sirekrut_private`.

**Deploy otomatis** (`.github/workflows/deploy-cpanel.yml`): setiap push ke `multi-sekolah`, GitHub
menjalankan test SIREKRUT; bila lulus, cPanel diminta *Update from Remote* + *Deploy HEAD Commit* lewat API
(menjalankan `.cpanel.yml`: backend LMS + SIREKRUT). Persiapan sekali:
1. cPanel → **Manage API Tokens → Create**: nama `github-deploy`, tanpa tanggal kedaluwarsa (atau catat
   tanggalnya). Salin token (hanya tampil sekali).
2. GitHub repo `lmsnj` → *Settings → Secrets and variables → Actions → New repository secret*:
   `CPANEL_HOST` = alamat cPanel tanpa `https://` dan tanpa port (mis. `sigmateknologi.my.id`),
   `CPANEL_USER` = `sigmatek`, `CPANEL_TOKEN` = token langkah 1.
3. GitHub → *Actions → Deploy otomatis cPanel → Run workflow* untuk uji pertama.

Selama secrets belum diisi, langkah deploy dilewati (deploy manual tetap bisa). Bila gagal “Could not
connect”, hosting memblokir port 2083 dari luar: minta hosting membukanya untuk GitHub Actions.

### Build CSS Tailwind (disarankan sebelum produksi)
Unduh Tailwind standalone CLI v3.4 untuk OS Anda, lalu dari root proyek:
`tailwindcss -c tailwind.config.js -i static/src/tailwind-input.css -o static/css/tailwind.css --minify`.
Setelah `static/css/tailwind.css` ada, aplikasi otomatis berhenti memakai CDN.
