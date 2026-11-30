# SPEC — SIREKRUT
## Sistem Promosi & Rekrutmen Murid Baru
**Pemilik produk:** CV Universal Sigma Teknologi (SigmaTech Digital Solution), Kraksaan, Probolinggo
**Sekolah uji coba (pilot):** SMKS Nurul Jadid (SMKNJ), Paiton, Probolinggo, di lingkungan Pondok Pesantren Nurul Jadid
**Framework:** Django

> Dokumen ini adalah acuan utama untuk Claude Code. Simpan sebagai `SPEC.md` di root proyek.
> Kerjakan **per tahap** (lihat bagian 12). Jangan mengerjakan tahap berikutnya sebelum tahap sekarang selesai dan teruji.

---

## 1. Latar Belakang & Masalah

Sekolah swasta (SMK/SMA/MA) makin sulit mendapatkan murid baru. Tim Humas biasanya:
1. Berkunjung ke MTs/SMP untuk presentasi keunggulan sekolah
2. Membuat dan menyebar brosur ke MTs/SMP
3. Mengadakan pelatihan/lomba di sekolah untuk siswa MTs/SMP

Masalah utamanya:
- **Humas bingung harus mulai dari mana** dan apa yang dikerjakan setiap bulan
- **Tidak tahu cara promosi mana yang benar-benar menghasilkan murid** (brosur mana, sekolah mana, acara mana)
- Data calon murid tercecer (kertas, chat WA), jadi banyak calon yang **tidak di-follow up** dan hilang
- Kepala sekolah tidak punya gambaran progres terhadap target

## 2. Tujuan Aplikasi

1. **Memandu** tim Humas lewat Rencana Kerja (peta jalan bulanan, tugas, penanggung jawab, target)
2. **Mencatat** setiap calon murid beserta **sumbernya** (kunjungan, brosur, pelatihan, referensi, medsos)
3. **Mengukur** efektivitas setiap cara promosi
4. **Mem-follow up** calon secara teratur (status + pengingat + WA)
5. **Menerima pendaftaran online** sampai daftar ulang
6. **Menampilkan dashboard** progres terhadap target untuk kepala sekolah

## 3. Target Pilot SMKNJ (data awal / seed)

- **Target murid baru:** 200 siswa/i
- **Jumlah jurusan:** 6
- Jurusan (EDIT sesuai data asli sebelum seeding):
  | Kode | Nama | Kuota |
  |---|---|---|
  | RPL | Rekayasa Perangkat Lunak | 34 |
  | DKV | Desain Komunikasi Visual | 34 |
  | TKJ | Teknik Komputer dan Jaringan | 33 |
  | DPB | (lengkapi nama jurusan) | 33 |
  | JUR5 | (isi nama jurusan ke-5) | 33 |
  | JUR6 | (isi nama jurusan ke-6) | 33 |
- **Asumsi konversi awal** (bisa diubah di pengaturan, nanti diganti data asli):
  - Calon terdata → mendaftar: **35%**
  - Mendaftar → daftar ulang: **85%**
  - Maka kebutuhan calon = 200 / (0,35 × 0,85) ≈ **673 → dibulatkan 700**
- **Target per sumber:**
  | Sumber | Target calon |
  |---|---|
  | Kunjungan ke MTs/SMP | 300 |
  | Pelatihan/acara di sekolah | 150 |
  | Referensi (alumni, wali santri, guru, guru BK mitra) | 150 |
  | Brosur & media sosial | 100 |
- **Target kumulatif per bulan:**
  | Sampai akhir bulan | Calon terdata | Pendaftar |
  |---|---|---|
  | Januari | 100 | 20 |
  | Maret | 350 | 70 |
  | Mei | 600 | 170 |
  | Juli | 700 | 235 (→ 200 daftar ulang) |

## 4. Stack Teknologi

- **Python 3.12+**, **Django 5.x**
- Database: **SQLite** untuk development; **MySQL/MariaDB atau PostgreSQL** untuk produksi (diatur lewat environment variable, gunakan `django-environ`). Harus bisa dideploy di **cPanel (Setup Python App / Passenger)**.
- Frontend: **Django Templates + Tailwind CSS + HTMX + Alpine.js** (tanpa build React)
  - Tailwind lewat standalone CLI (`django-tailwind-cli`) atau CDN untuk tahap awal
- Grafik: **Chart.js**
- QR Code: `qrcode[pil]`
- Export Excel: `openpyxl`
- Upload berkas: `Pillow`, validasi ukuran & tipe file
- Notifikasi WA: lapisan abstraksi `notifikasi/wa.py` dengan 2 mode:
  1. `link` (default): membuat link `https://wa.me/62xxx?text=...` yang diklik petugas
  2. `gateway`: kirim otomatis lewat API gateway WA (Fonnte/Wablas, dll.). Token disimpan di pengaturan sekolah.
- Zona waktu: `Asia/Jakarta`; bahasa: `id`
- Konfigurasi rahasia di `.env` (jangan di-commit)

## 5. Multi-Sekolah (Multi-Tenant)

Aplikasi akan **dijual ke banyak sekolah**, jadi satu instalasi melayani banyak sekolah.
- Model `Sekolah` menjadi induk. **Semua data operasional wajib punya FK ke `Sekolah`**.
- Halaman publik memakai slug: `/s/<slug-sekolah>/...` (contoh `/s/smknj/`)
- Setiap user staf terikat ke satu sekolah. Query wajib difilter berdasarkan sekolah user (buat mixin `SekolahScopedMixin` dan manager `for_sekolah()`).
- **Super Admin CV** dapat melihat dan mengelola semua sekolah.
- Ada `PeriodeRekrutmen` (contoh "SPMB 2027/2028"). Semua target dan data mengacu ke periode aktif.

## 6. Peran Pengguna

| Peran | Akses |
|---|---|
| **Super Admin (CV)** | Kelola sekolah, langganan, akun admin sekolah, template peta jalan global |
| **Kepala Sekolah** | Lihat dashboard & laporan (read-only), setujui target |
| **Ketua Humas / Admin Sekolah** | Kelola semua data sekolahnya: periode, jurusan, target, tim, tugas, sumber, acara, pendaftaran |
| **Anggota Tim / Panitia** | Kerjakan tugas yang ditugaskan, input & follow-up calon, kelola pendaftaran |
| **Perekrut (referensi)** | Tanpa login penuh: akses dashboard sederhana lewat link token pribadi (lihat jumlah calon yang ia ajak) |
| **Calon murid / wali** | Publik: isi minat, daftar acara, mendaftar, cek status dengan No. Pendaftaran + tanggal lahir |

Gunakan `django.contrib.auth` + model `Profil` (peran, sekolah, no_wa). Gunakan Django Groups untuk izin.

## 7. Modul & Model Data

> Semua model mewarisi `BaseModel` (`created_at`, `updated_at`) dan, untuk data operasional, `SekolahScopedModel` (FK `sekolah`).

### 7.1 App `sekolah`
- **Sekolah**: nama, slug, jenjang (SMK/SMA/MA/SMP/MTs), alamat, kabupaten, no_wa_humas, email, logo, warna_utama (default `#059669`), deskripsi_singkat, is_pesantren (bool), status_langganan (trial/aktif/nonaktif), tgl_berakhir_langganan, wa_mode (link/gateway), wa_token (terenkripsi atau minimal tidak tampil di UI)
- **PeriodeRekrutmen**: sekolah, nama, tgl_mulai, tgl_selesai, is_aktif, target_total, rasio_daftar (default 0.35), rasio_daftar_ulang (default 0.85)
  - property `kebutuhan_calon` = ceil(target_total / (rasio_daftar × rasio_daftar_ulang))
- **Jurusan**: sekolah, kode, nama, deskripsi, keunggulan (text), foto, kuota (per periode → lewat `KuotaJurusan`), urutan, is_aktif
- **KuotaJurusan**: periode, jurusan, kuota
- **Gelombang**: periode, nama (Gelombang 1/2/3), tgl_buka, tgl_tutup, biaya_pendaftaran, keterangan

### 7.2 App `rencana` — Rencana Kerja Humas (FITUR UNGGULAN)
- **TemplatePetaJalan** (global, dikelola Super Admin) dan **TemplateTugas**: judul, deskripsi, bulan_relatif (mis. -7 = 7 bulan sebelum tahun ajaran), kategori (data/persiapan/kunjungan/brosur/acara/referensi/medsos/followup/pendaftaran/evaluasi), urutan
- **TargetBulanan**: periode, bulan (date, tanggal 1), target_calon_kumulatif, target_pendaftar_kumulatif
- **TargetSumber**: periode, jenis_sumber, target_calon
- **Tugas**: periode, judul, deskripsi, kategori, bulan, tgl_tenggat, penanggung_jawab (FK User), status (belum/proses/selesai), catatan, bukti (file/link opsional)
- **Fitur "Buat Rencana Otomatis"** (wizard 3 langkah):
  1. Isi target total & kuota per jurusan
  2. Pilih bulan mulai dan bulan selesai rekrutmen
  3. Sistem membuat `TargetBulanan`, `TargetSumber` (proporsi default 300/150/150/100 dari 700, diskalakan), dan daftar `Tugas` dari template
- Tampilan: **papan tugas per bulan** (kanban sederhana) + checklist + progres %
- **Pengingat**: tugas yang mendekati tenggat (H-3) dan terlambat ditandai, dan bisa dikirim pengingat WA ke penanggung jawab

**Template peta jalan default (seed):**
| Bulan | Tugas |
|---|---|
| Desember | Kumpulkan data asal sekolah murid kelas X & XI · Tetapkan target per jurusan · Bentuk tim & bagi peran · Wawancara 10–20 siswa kelas X: alasan memilih sekolah |
| Januari | Tentukan 10–20 MTs/SMP sasaran prioritas · Kirim surat izin kunjungan · Siapkan brosur, video profil & materi presentasi · Buat QR Code per sumber · Buka pendaftaran gelombang 1 · Rekrut perekrut referensi (alumni, wali santri, guru, guru BK mitra) |
| Februari–Maret | Kunjungan ke sekolah sasaran (sesuaikan jadwal Ramadan) · Sebar brosur ber-QR · Konten media sosial rutin (min. 3x/minggu) · Follow-up calon baru maks. 3 hari setelah terdata |
| April–Mei | Pelatihan/lomba untuk siswa MTs/SMP · Kunjungan kedua ke sekolah penyumbang terbanyak · Follow-up semua calon status "tertarik" · Buka gelombang 2 |
| Juni–Juli | Gelombang akhir · Daftar ulang · Evaluasi: sumber mana paling efektif · Ucapan terima kasih & apresiasi perekrut |

### 7.3 App `promosi`
- **SekolahAsal** (MTs/SMP sasaran): sekolah (tenant), nama, jenjang, alamat, kecamatan, kabupaten, nama_kontak (guru BK/kepala), no_wa_kontak, prioritas (tinggi/sedang/rendah), catatan
- **Sumber** (kampanye promosi yang dilacak): periode, jenis (kunjungan/brosur/acara/referensi/medsos/walk_in/lainnya), nama (mis. "Kunjungan MTs X 12 Feb", "Brosur Gelombang 1 – Kec. Paiton"), sekolah_asal (opsional), tanggal, biaya (untuk menghitung biaya per calon), kode_unik (slug acak 8 karakter), is_aktif
  - URL pelacakan: `/s/<slug>/minat/?src=<kode_unik>`
  - Generate **QR Code** (PNG unduh + halaman cetak A4 berisi QR besar, logo sekolah, dan ajakan "Scan untuk info pendaftaran")
- **Halaman Promosi Publik** `/s/<slug>/`:
  - Gaya visual seperti LMS Sigma: **layout hero hijau** (warna sekolah), slogan, keunggulan sekolah, kartu jurusan (foto, keunggulan, prospek kerja), galeri/video, testimoni alumni, info gelombang & biaya, FAQ, tombol **"Saya Tertarik"** dan **"Daftar Sekarang"**, tombol WA Humas
  - Konten dikelola admin sekolah (model `KontenPromosi`: hero_judul, hero_subjudul, keunggulan [JSON list], video_url, galeri [model Foto], testimoni [model Testimoni], faq [model FAQ])
  - Bagian khusus pesantren bila `is_pesantren=True` (kehidupan asrama, program keagamaan)
  - SEO & share WA: meta title/description/og:image per sekolah (jangan hardcode nama SMKNJ)

### 7.4 App `calon` — Data Calon Murid (lead)
- **Calon**: sekolah, periode, sumber (FK, nullable), perekrut (FK, nullable), nama, jenis_kelamin (L/P → putra/putri), sekolah_asal (FK SekolahAsal atau teks bebas `sekolah_asal_lain`), kelas (mis. IX), jurusan_minat_1, jurusan_minat_2 (opsional), nama_wali, no_wa_wali (**wajib**; banyak siswa MTs tidak pegang HP), no_wa_siswa (opsional), alamat_desa, kecamatan, kabupaten, status, petugas_followup (FK User), tgl_followup_berikutnya, catatan, persetujuan_data (bool, wajib), created_at
- **Status calon (pipeline):** `baru` → `dihubungi` → `tertarik` → `mendaftar` → `daftar_ulang` (selesai) | `tidak_tertarik` | `tidak_bisa_dihubungi`
- **RiwayatFollowUp**: calon, tanggal, petugas, metode (WA/telepon/kunjungan rumah/tatap muka), hasil, catatan, status_baru
- **Deteksi duplikat**: no_wa_wali + nama mirip → beri peringatan, jangan buat dobel
- Tampilan:
  - Tabel dengan filter (status, sumber, sekolah asal, jurusan, petugas, kecamatan) + pencarian
  - **Papan pipeline** (kolom per status, drag/klik untuk ubah status lewat HTMX)
  - Tombol **"Kirim WA"** per calon (template pesan, isi otomatis nama & sekolah)
  - Daftar **"Follow-up Hari Ini"** dan **"Belum Dihubungi > 3 hari"**
  - Input cepat untuk petugas di lapangan (form mobile-friendly)
  - Import dari Excel (template disediakan) & export Excel

**Form publik "Saya Tertarik"** `/s/<slug>/minat/?src=<kode>`:
- Field singkat: nama, jenis kelamin, asal sekolah (autocomplete dari SekolahAsal + "lainnya"), kelas, jurusan minat, nama wali, no WA wali, kecamatan/desa, centang persetujuan
- Sumber & perekrut otomatis dari parameter `src` / `ref`
- Setelah submit: halaman terima kasih + tombol WA ke Humas + brosur digital (PDF) untuk diunduh

### 7.5 App `referensi`
- **Perekrut**: sekolah, periode, nama, kategori (alumni/siswa/guru/wali_santri/guru_bk_mitra/lainnya), no_wa, kode_ref (unik), token_dashboard (unik, panjang), is_aktif, keterangan_hadiah
- Link referensi: `/s/<slug>/minat/?ref=<kode_ref>` dan `/s/<slug>/daftar/?ref=<kode_ref>`
- **Dashboard perekrut** `/s/<slug>/perekrut/<token>/`: jumlah calon yang diajak, berapa yang mendaftar & daftar ulang (tanpa menampilkan data pribadi calon secara lengkap; cukup nama depan & status), link & QR pribadi, tombol bagikan ke WA
- **Papan peringkat perekrut** untuk admin (dan opsional ditampilkan publik tanpa data sensitif)

### 7.6 App `acara`
- **Acara**: sekolah, periode, nama (mis. "Pelatihan Desain Grafis untuk Siswa MTs"), jenis (pelatihan/lomba/open_house/kunjungan_balik/lainnya), deskripsi, tanggal, jam, lokasi, kuota_peserta, poster, sumber (auto-buat `Sumber` jenis `acara`), is_publik
- **PesertaAcara**: acara, calon (FK; registrasi acara otomatis membuat/menghubungkan `Calon`), hadir (bool), waktu_hadir
- Halaman publik pendaftaran acara `/s/<slug>/acara/<id>/`
- **Absensi QR**: QR khusus acara di lokasi → peserta scan → konfirmasi hadir (atau petugas mencari nama lalu centang)
- Setelah acara: aksi massal **"Kirim WA terima kasih + ajakan daftar"** ke peserta yang hadir; status calon peserta otomatis minimal `tertarik`
- Sertifikat peserta (PDF sederhana, opsional di tahap akhir)

### 7.7 App `pendaftaran`
- **Pendaftaran**: sekolah, periode, gelombang, calon (OneToOne), no_pendaftaran (format `SPMB-2027-0001`, auto), data siswa lengkap (NISN, NIK opsional, tempat/tgl lahir, agama, alamat lengkap, anak ke-, asal sekolah, tahun lulus), data wali (ayah, ibu, wali: nama, pekerjaan, penghasilan [rentang, opsional], no WA), jurusan_pilihan_1, jurusan_pilihan_2, ukuran_seragam (opsional), status, catatan_panitia, tgl_daftar_ulang
- **Status pendaftaran:** `draft` → `menunggu_verifikasi` → `terverifikasi` → `diterima` → `daftar_ulang` | `ditolak` | `mengundurkan_diri`
- **BerkasPendaftaran**: pendaftaran, jenis (KK, akta, ijazah/SKL, foto, rapor, lainnya), file (maks 2 MB, jpg/png/pdf), status_verifikasi, catatan
- Form publik bertahap (multi-step wizard: Data Siswa → Data Wali → Pilihan Jurusan → Unggah Berkas → Ringkasan & Kirim), bisa disimpan sebagai draft
- **Cek status** `/s/<slug>/status/` dengan no_pendaftaran + tanggal lahir
- **Kartu/bukti pendaftaran** (halaman cetak / PDF) berisi no pendaftaran & QR
- Panitia: verifikasi berkas, ubah status, kirim WA hasil, catat daftar ulang
- Saat status `daftar_ulang` → status `Calon` ikut menjadi `daftar_ulang`
- Mengisi kuota per jurusan: tampilkan sisa kuota; peringatan bila jurusan penuh

### 7.8 App `dashboard`
**Dashboard Kepala Sekolah / Humas:**
- Kartu utama: Target · Calon terdata · Pendaftar · Daftar ulang · % tercapai
- **Funnel**: calon → tertarik → mendaftar → daftar ulang (dengan % konversi nyata)
- **Progres vs target bulanan** (line chart: aktual kumulatif vs target kumulatif) + indikator **hijau/kuning/merah**
  - Hijau ≥ 100% target bulan berjalan, Kuning 75–99%, Merah < 75%
- **Per sumber**: jumlah calon, pendaftar, konversi %, biaya per calon & per pendaftar
- **Per sekolah asal**: 10 penyumbang terbanyak (tabel + bar chart)
- **Per jurusan**: pendaftar vs kuota (bar)
- **Per wilayah** (kecamatan): tabel
- **Perekrut teratas**
- **Kinerja tim**: tugas selesai/terlambat, jumlah follow-up per petugas
- **Rekomendasi otomatis** (aturan sederhana, rule-based):
  - "Progres bulan ini merah: tambah kegiatan kunjungan/acara"
  - "MTs X menyumbang ≥ 20% calon: jadwalkan kunjungan kedua"
  - "Sumber Y biayanya tinggi tapi konversi rendah: pertimbangkan dihentikan"
  - "Ada N calon belum dihubungi lebih dari 3 hari"
  - "Jurusan Z baru terisi < 50% kuota: perlu promosi khusus jurusan Z"
- Export laporan ke Excel; halaman cetak laporan bulanan untuk rapat

### 7.9 App `notifikasi`
- **TemplatePesan**: sekolah, kode (sambutan_minat, followup, undangan_acara, terima_kasih_acara, konfirmasi_daftar, hasil_seleksi, pengingat_daftar_ulang, pengingat_tugas), isi (dengan placeholder `{nama}`, `{sekolah}`, `{jurusan}`, `{no_pendaftaran}`, `{link}`)
- **LogPesan**: tujuan, isi, status, waktu, terkait (generic FK)
- Mode `link`: tampilkan tombol buka WA; mode `gateway`: kirim via API dalam background (mulai dengan management command / cron; Celery tidak wajib)
- Batasi pengiriman massal (jeda antar pesan) agar nomor tidak diblokir

### 7.10 App `akun` & `langganan` (untuk dijual)
- Login staf (username/email + password), lupa password via email (opsional)
- Kelola tim: tambah anggota, peran, no WA
- Super Admin: daftar sekolah, status langganan (trial 30 hari / aktif / habis), batas fitur saat habis (read-only)
- Halaman login bergaya simpel (seperti E-Jurnal PKL): logo, judul aplikasi, form, catatan "Lupa password? Hubungi admin sekolah"
- Teks login **netral**, jangan menulis "Super Admin" untuk semua pengguna

## 8. Tampilan (UI/UX)

- **Halaman publik**: gaya LMS Sigma, yaitu hero hijau dengan slogan kuning aksen, kartu fitur ber-ikon, sudut membulat, banyak ruang kosong, ramah HP (mayoritas wali membuka dari HP)
- **Panel admin**: sidebar kiri (Dashboard, Rencana Kerja, Calon Murid, Sumber & QR, Perekrut, Acara, Pendaftaran, Laporan, Pengaturan), konten kartu putih di latar abu muda
- Warna utama diambil dari `Sekolah.warna_utama` (CSS variable), default `#059669`
- Font: Plus Jakarta Sans / Inter
- Semua tabel responsif; aksi utama bisa dilakukan dari HP
- Bahasa Indonesia seluruhnya; format tanggal `30 November 2026`; angka dengan titik ribuan

## 9. Keamanan & Privasi Data

- Data calon kebanyakan **anak di bawah umur** → wajib centang **persetujuan wali** sebelum data disimpan; tampilkan kalimat tujuan penggunaan data (mengacu prinsip UU No. 27 Tahun 2022 tentang Pelindungan Data Pribadi)
- Data hanya bisa diakses staf sekolah yang bersangkutan (isolasi tenant ketat + test)
- Dashboard perekrut tidak menampilkan no WA / alamat calon
- Berkas pendaftaran disimpan di luar folder publik atau dilayani lewat view yang memeriksa izin
- Rate limiting sederhana & honeypot/CAPTCHA ringan di form publik untuk mencegah spam
- CSRF aktif, `DEBUG=False` di produksi, `SECRET_KEY` & token WA dari `.env`
- Audit sederhana: siapa mengubah status calon/pendaftaran dan kapan

## 10. Struktur Proyek

```
sirekrut/
├── config/              # settings (base/dev/prod), urls, wsgi
├── apps/
│   ├── core/            # BaseModel, mixin tenant, utils, context processor
│   ├── akun/
│   ├── sekolah/
│   ├── rencana/
│   ├── promosi/
│   ├── calon/
│   ├── referensi/
│   ├── acara/
│   ├── pendaftaran/
│   ├── dashboard/
│   ├── notifikasi/
│   └── langganan/
├── templates/           # base_public.html, base_admin.html, partials HTMX
├── static/
├── media/
├── fixtures/            # seed template peta jalan & data demo SMKNJ
├── requirements.txt
├── .env.example
├── passenger_wsgi.py    # untuk cPanel
└── README.md
```

## 11. Data Demo (Seed)

Management command `python manage.py seed_demo`:
- Sekolah: SMKS Nurul Jadid (slug `smknj`, is_pesantren=True, warna `#059669`)
- Periode: "SPMB 2027/2028", target 200, rasio 0.35 & 0.85
- 6 jurusan & kuota (bagian 3)
- Target bulanan & per sumber (bagian 3)
- Tugas dari template peta jalan default (bagian 7.2)
- 15 contoh SekolahAsal (nama fiktif, mis. "MTs Contoh 1")
- 3 gelombang
- 60 calon fiktif dengan status & sumber acak, 5 perekrut, 2 acara
- Akun: `superadmin`, `kepsek_demo`, `humas_demo`, `panitia_demo` (password dari `.env` atau dicetak di terminal)

> Gunakan **data fiktif** saja untuk demo; jangan memasukkan data asli siswa.

## 12. Tahapan Pengerjaan (kerjakan berurutan)

**Tahap 1 — Fondasi**
Setup proyek Django, settings per lingkungan, `.env`, app `core`, `akun`, `sekolah`; BaseModel & mixin tenant; login/logout; layout `base_admin.html` & `base_public.html` dengan Tailwind; CRUD Sekolah (super admin), Periode, Jurusan, Kuota, Gelombang; test isolasi tenant.

**Tahap 2 — Rencana Kerja Humas**
App `rencana`: template peta jalan + seed, wizard "Buat Rencana Otomatis", papan tugas per bulan, status & penanggung jawab, indikator tenggat/terlambat.

**Tahap 3 — Sumber, QR & Calon Murid**
App `promosi` (SekolahAsal, Sumber, QR Code + halaman cetak) dan `calon` (model, form publik "Saya Tertarik" dengan `src`, tabel + filter, papan pipeline HTMX, riwayat follow-up, tombol WA mode link, deteksi duplikat, import/export Excel).

**Tahap 4 — Referensi & Acara**
App `referensi` (perekrut, link & QR pribadi, dashboard token, peringkat) dan `acara` (pendaftaran acara publik, absensi QR, aksi massal WA pasca-acara).

**Tahap 5 — Halaman Promosi Publik**
Konten promosi yang dapat diedit admin, halaman landing per sekolah bergaya LMS Sigma, meta share WA.

**Tahap 6 — Pendaftaran Online**
Wizard pendaftaran multi-step, unggah berkas, nomor pendaftaran otomatis, cek status, kartu pendaftaran cetak, verifikasi panitia, daftar ulang, sinkron status Calon, sisa kuota per jurusan.

**Tahap 7 — Dashboard & Laporan**
Semua grafik & tabel bagian 7.8, indikator hijau/kuning/merah, rekomendasi rule-based, export Excel, halaman cetak laporan.

**Tahap 8 — Notifikasi WA & Langganan**
Template pesan, mode gateway (Fonnte/Wablas) dengan antrian & jeda, log pesan, pengingat tugas & follow-up; modul langganan (trial/aktif/habis) untuk penjualan ke sekolah lain.

**Tahap 9 — Siap Produksi**
Hardening keamanan, rate limit form publik, `passenger_wsgi.py`, panduan deploy cPanel di README, `seed_demo`, pengujian menyeluruh.

## 13. Aturan Kerja untuk Claude Code

- Baca SPEC ini sebelum mulai; kerjakan **hanya tahap yang diminta**
- Setiap tahap: buat migrasi, admin Django untuk model baru, **test** (minimal: isolasi tenant, alur utama), lalu jalankan `python manage.py test` dan pastikan lulus
- Kode, nama model, dan komentar boleh bahasa Indonesia; teks UI **wajib bahasa Indonesia**
- Jangan hardcode nama SMKNJ di kode; semua dari data `Sekolah`
- Di akhir setiap tahap tulis ringkasan: apa yang dibuat, cara mencoba, dan apa yang belum
- Perbarui `README.md` (cara instal, menjalankan, seed demo, deploy)
- Lingkungan pengembang: **Windows PowerShell**, jadi berikan perintah yang kompatibel (mis. `python -m venv venv`, `venv\Scripts\activate`)
