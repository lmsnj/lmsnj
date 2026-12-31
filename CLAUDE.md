# LMS Sigma

Learning Management System dari Sigma Teknologi untuk banyak sekolah pelanggan (SD/MI, SMP/MTs, SMA/MA/SMK),
dipasang di `sigmateknologi.my.id`: sekolah di `<kode>.sigmateknologi.my.id`, Super Admin di
`admin.sigmateknologi.my.id`. Awalnya untuk sekolah Biro Pendidikan Pondok Pesantren Nurul Jadid (dimulai
dari SMKS Nurul Jadid). Dikembangkan oleh guru RPL, sekaligus dapat dipakai sebagai contoh proyek
pembelajaran bagi siswa. Identitas aplikasi bawaan: "Sigma Teknologi" / "LMS Sigma" (`DEFAULT_*` di
`apps/branding/models.py` dan `SCHOOL` di `utils/constants.js`; nilai sebenarnya diatur Super Admin).

**Bahasa komunikasi:** selalu jawab dan jelaskan dalam Bahasa Indonesia.

> **Folder `sirekrut/`** adalah aplikasi TERPISAH (SIREKRUT – promosi & rekrutmen murid baru; Django 5.2,
> template server, database sendiri). Spesifikasi & aturannya ada di `sirekrut/SPEC.md` dan `sirekrut/README.md`;
> jangan mencampur kode/model-nya dengan `backend/`.

## Tujuan MVP

- Login dengan JWT untuk tiga peran: **admin**, **guru**, **siswa**.
- Manajemen kelas & mata pelajaran (mapel), termasuk penugasan guru ke mapel di kelas tertentu.
- Materi pembelajaran: file PDF, video (link YouTube / URL), dan link eksternal.
- Tugas & pengumpulan tugas oleh siswa (file dan/atau teks), dengan tenggat waktu.
- Penilaian pengumpulan tugas (nilai + umpan balik) oleh guru.
- Dashboard berbeda untuk tiap peran.

Fitur tambahan setelah MVP (sudah dibuat): pengumuman, laporan nilai per kelas, jadwal sesi mengajar,
ruang obrolan (pesan langsung), lembar asesmen (kuis online), dan jadwal pelajaran mingguan
(diimpor dari JSON, lihat `docs/jadwal/README.md`).

Belum dikerjakan (jangan dikerjakan kecuali diminta): forum diskusi, notifikasi real-time
(push/WebSocket), terjemahan bahasa lain, aplikasi mobile, integrasi Dapodik.

## Stack

| Bagian    | Teknologi                                                       |
|-----------|-----------------------------------------------------------------|
| Frontend  | React + Vite + Tailwind CSS, React Router, Axios                |
| Backend   | Django + Django REST Framework                                  |
| Auth      | JWT via `djangorestframework-simplejwt` (access + refresh token)|
| Database  | SQLite (tahap pengembangan), siap migrasi ke PostgreSQL/MySQL   |
| Lainnya   | `django-cors-headers`, `django-filter`, Pillow (bila perlu)     |

Versi terpasang: Python 3.14, Django 6.1, DRF 3.18, SimpleJWT 5.5, React 19, Vite 8, Tailwind CSS 4 (plugin `@tailwindcss/vite`), React Router 7. Versi lengkap ada di `backend/requirements.txt` dan `frontend/package.json`.

## Struktur Folder

```
lms-smknj/
├── CLAUDE.md
├── README.md            # Cara menjalankan, akun demo
├── docs/DEPLOY.md       # Panduan memasang di server sekolah
├── docs/REQUIREMENTS.md # Requirement tracking (ID, Priority, Acceptance Criteria, ...)
├── docs/spesifikasi-mapel-umum.md # Spesifikasi fitur Mapel Umum (8 tahap)
├── backend/
│   ├── manage.py
│   ├── requirements.txt
│   ├── .env.example
│   ├── config/              # settings.py, urls.py, wsgi.py, asgi.py
│   ├── apps/
│   │   ├── common/          # Kode bersama: pagination, mixin, files.py, exceptions.py, perintah seed_demo
│   │   ├── accounts/        # User custom (role), login JWT, manajemen user; user_import.py = impor Excel
│   │   ├── academics/       # Kelas, Mapel, Pengampu (guru–mapel–kelas); selectors.py = filter data per peran
│   │   ├── materials/       # Materi (PDF/video/link); selectors.py = materi yang boleh dilihat
│   │   ├── tasks/           # Tugas, Pengumpulan, Penilaian; services.py = aturan, gradebook.py = rekap nilai & CSV
│   │   ├── dashboard/       # Ringkasan per peran (tanpa model); services.py memakai selector modul lain
│   │   ├── announcements/   # Pengumuman sekolah (admin) & kelas-mapel (guru)
│   │   ├── schedule/        # Sesi mengajar (TeachingSession) + jadwal pelajaran mingguan (Timetable);
│   │   │                    #   timetable_import.py = impor JSON, services.py = aturan bentrok & beban guru
│   │   ├── chat/            # Ruang obrolan; rules.py = siapa boleh mengobrol dengan siapa
│   │   ├── assessments/     # Lembar asesmen (kuis); services.py = aturan mengerjakan & menilai;
│   │   │                    #   interactive.py = soal interaktif; videos.py = streaming video soal
│   │   ├── exams/           # Acara ujian, syarat & pengecualian kartu ujian; services.py = aturan syarat
│   │   ├── learning_media/  # Media Pembelajaran Interaktif: schema.py = isi JSON, steps.py = jenis langkah
│   │   │                    #   & kontrak plugin, services.py = progres/bintang/kunci stasiun
│   │   ├── branding/        # Identitas sekolah (nama, slogan, nama aplikasi, logo) yang diatur admin
│   │   ├── grading/         # Penilaian langsung (nilai tanpa pengumpulan); scales.py = aturan skala, services.py
│   │   ├── qr_quiz/         # Kuis kartu QR: peta kartu, sesi, jawaban pindai; services.py = nilai -> penilaian langsung
│   │   ├── monitoring/      # Monitoring progres guru (Tahap 8): access.py = siapa boleh membuka, services.py =
│   │   │                    #   hitungan (baca saja), scores.py = skor murni, activity.py = middleware log
│   │   ├── school_settings/ # Pengaturan Pembelajaran & saklar fitur per sekolah; registry.py = daftar kunci + bawaan,
│   │   │                    #   services.py = get_setting (kelas -> mapel -> kategori -> sekolah -> bawaan)
│   │   └── schools/         # Sekolah (multi-sekolah); context.py = sekolah aktif (header X-School / X-School-Code),
│   │                        #   domains.py = aturan kode subdomain sekolah
│   └── media/               # File upload (tidak di-commit, TIDAK disajikan publik)
└── frontend/
    ├── index.html
    ├── package.json
    ├── .env.example
    └── src/
        ├── main.jsx
        ├── App.jsx
        ├── api/             # Instance Axios + fungsi pemanggil API per modul
        ├── context/         # AuthContext (user, token, role)
        ├── routes/          # Definisi route + ProtectedRoute/RoleRoute
        ├── layouts/         # DashboardLayout (header + bar menu), navigation.js (menu per peran)
        ├── components/      # Komponen UI reusable (Button, DataTable, FormModal, DeleteDialog, dll.)
        │   ├── brand/       # SchoolLogo (placeholder)
        │   └── home/        # ActionCard, HomePanel, HomeTop (Beranda)
        ├── pages/
        │   ├── auth/
        │   ├── admin/
        │   ├── guru/
        │   └── siswa/
        ├── hooks/           # useAuth, useFetch, useFormSubmit, useDebounce, useTabs, useQueryFlag, useScrollToHash
        └── utils/
```

Setiap app Django mengikuti pola: `models.py`, `serializers.py`, `views.py`, `urls.py`, `permissions.py` (bila perlu), `admin.py`, `tests.py` (atau folder `tests/`).

Pola yang wajib dipakai ulang:
- **Backend:** batasi data per peran DAN sekolah aktif lewat `apps/academics/selectors.py` (`classrooms_for(user, school)`, `teaching_assignments_for(user, school)`; `school = active_school(request)`). Modul materi/tugas harus memakai fungsi ini, jangan menulis ulang aturan aksesnya. Relasi yang datanya tidak boleh hilang memakai `on_delete=PROTECT` + `ProtectedDeleteMixin` di view.
- **File upload:** simpan dengan `RandomUploadPath` (nama diacak), validasi dengan `validate_upload` (ekstensi + ukuran `MAX_UPLOAD_SIZE_MB`) dan cek isi file bila memungkinkan. File **tidak pernah** disajikan lewat `/media/`; sediakan action `download` yang memakai `get_queryset` (cek akses) dan mengembalikan `FileResponse`. Path file tidak dikirim ke klien (`write_only`). Hapus file dari disk saat data dihapus atau file diganti.
- **Frontend:** muat data dengan `useFetch`, kirim form dengan `useFormSubmit` + `FormModal`, tabel dengan `DataTable`, hapus dengan `DeleteDialog`. Isi dropdown memakai `ALL` (`page_size=500`) dan `toOptions` dari `utils/academic.js`. File dari API diambil sebagai blob (`responseType: 'blob'`) lalu ditampilkan lewat `URL.createObjectURL`; upload memakai FormData dengan progress (`onUploadProgress`).

## Model Data

- **School** (sekolah): `code` (slug unik, mis. `smknj`), `name`, `level` (sd/mi/smp/mts/sma/ma/smk), `slogan`, `logo`, `theme_color`, `is_active`. `grades` = tingkat per jenjang (SD/MI I–VI, SMP/MTs VII–IX, SMA/MA/SMK X–XII).
- **User** (custom, `AUTH_USER_MODEL = "accounts.User"`): username, `full_name`, email, `role` (nilai: `foundation`/`admin`/`teacher`/`student`, label: Admin Yayasan/Admin/Guru/Siswa; `ADMIN_ROLES` = admin + yayasan, cek dengan `user.is_admin_role`), `nis` (siswa, unik per sekolah — dicek di serializer & impor) / `nip` (guru, unik global), `classroom` (FK ke Classroom, khusus siswa, SET_NULL), `schools` (M2M ke School; guru & admin boleh lebih dari satu sekolah).
- **Classroom** (kelas): `school` (PROTECT), `name` (mis. "XI RPL 1"), `grade` (harus ada di `school.grades`), `major` (huruf besar), `academic_year` ("2026/2027"), `homeroom_teacher` (wali kelas). Unik per (sekolah, nama, tahun ajaran).
- **Subject** (mapel): `school` (PROTECT), `code` (unik per sekolah, huruf besar), `name`.
- Pengampu, materi, tugas, asesmen, dll. TIDAK punya kolom sekolah: sekolahnya = sekolah kelasnya.
  Guru, mapel, dan kelas pada pengampu (juga wali kelas & siswa di kelas) wajib dari sekolah yang sama.
  **Announcement** punya `school` sendiri (pengumuman seluruh sekolah).
- **Sekolah aktif** (`apps/schools/context.py`): frontend mengirim header `X-School: <id>`; `active_school(request)`
  mengecek keanggotaan (bukan anggota = 403), tanpa header = sekolah pertama milik user. Serializer data
  milik sekolah mewarisi `SchoolOwnedSerializer` (field `school` terisi otomatis, tidak bisa dipindah);
  impor Excel menitipkan sekolah lewat `context["school"]`. Test memakai `apps/common/testing.py::default_school`.
- **Subdomain per sekolah** (Fase 10, untuk dijual ke banyak sekolah; `apps/schools/domains.py`,
  `frontend/src/utils/tenant.js`): dengan `VITE_BASE_DOMAIN=sigmateknologi.my.id`, frontend membaca
  alamat browser — `<kode>.domain` = sekolah (mode `school`), `admin.domain`/`www`/domain dasar =
  Super Admin (mode `platform`), alamat lain atau tanpa `VITE_BASE_DOMAIN` = mode lama (`single`,
  pilih sekolah lewat "Ganti Sekolah"). Mode `school` mengirim header `X-School-Code: <kode>` (bukan
  `X-School`); backend (`context.school_from_code`) menolak kode tidak dikenal (404) / sekolah
  nonaktif (403), mengunci sekolah aktif ke sekolah itu (header `X-School` diabaikan), `/api/schools/`
  hanya mengembalikan sekolah itu, dan login hanya untuk anggotanya + Super Admin. Kode sekolah wajib
  sah sebagai label DNS (`validate_school_code`; `RESERVED_CODES` mis. admin/www/api) dan tidak bisa
  diubah di form (alamat yang sudah dibagikan akan putus). Halaman login: identitas dari
  `/api/schools/public/?code=` (`BrandingProvider` → `tenant`), pesan khusus untuk alamat tidak
  dikenal/nonaktif; di mode `platform` akun non-Super Admin ditolak dan diberi tautan alamat
  sekolahnya. Tambah Sekolah (`NewSchoolSerializer`) boleh sekaligus membuat akun admin pertama
  (`admin_username`, `admin_full_name`, `admin_password` kosong = dibuat otomatis, dikembalikan
  sekali di `admin.password`). Panduan server (DNS wildcard, Nginx, sertifikat wildcard): `docs/DEPLOY.md` bagian 9.
- **Super Admin** (dulu "Admin Yayasan"; nilai peran tetap `foundation`/`Role.FOUNDATION`, `createsuperuser` otomatis peran ini): tidak perlu terdaftar di sekolah,
  bisa membuka semua sekolah aktif dan di sana bertindak sebagai admin (`IsAdmin` mencakup yayasan). Khusus
  yayasan (`IsFoundation`): tambah/hapus/nonaktifkan sekolah, ubah jenjang (dikunci jika tingkatnya beda dan
  sudah ada kelas), identitas aplikasi (`/api/branding/`), memberi peran Admin Yayasan, ringkasan lintas sekolah.
  Admin sekolah hanya boleh mengubah nama/slogan/logo/warna tema sekolahnya (`SchoolIdentitySerializer`).
  Upload logo memakai `apps/common/images.py::LogoSerializerMixin`.
- **Frontend multi-sekolah:** `AuthProvider` memuat `/api/schools/` setelah login dan menyediakan
  `school`, `schools`, `selectSchool`, `reloadSchools` (lewat `useAuth`). Id sekolah aktif disimpan di
  `schoolStore` (`api/client.js`, localStorage) dan dikirim sebagai header `X-School` oleh interceptor.
  `layouts/SchoolSwitcher.jsx` = tombol "Ganti Sekolah" (tampil jika >1 sekolah atau admin yayasan);
  `DashboardLayout` diberi `key` = id sekolah agar semua halaman dimuat ulang saat pindah sekolah.
  `useBranding()` mengembalikan `branding` (identitas sekolah aktif, cadangan identitas yayasan) dan
  `app` (identitas yayasan; dipakai halaman login). Tingkat kelas: `hooks/useGrades.js` (jangan menulis
  X/XI/XII langsung). Peran admin dicek dengan `isAdminRole(role)`; route admin memakai `ADMIN_ROLES`.
  Halaman `/admin/sekolah` (Daftar Sekolah) khusus admin yayasan; `/admin/identitas` = identitas
  sekolah yang dibuka, atau identitas yayasan (admin yayasan di mode yayasan). Fungsi murni: `utils/schools.js`.
- **Mode yayasan:** admin yayasan TIDAK otomatis membuka sekolah. Tanpa sekolah (`school = null`, tanpa
  header `X-School` — backend juga mengembalikan `active_school = None`) header menampilkan identitas
  Biro Pendidikan, menu = `navigationFor()` (Beranda ringkasan semua sekolah `FoundationDashboard`,
  Daftar Sekolah, Obrolan, Identitas Yayasan), dan halaman data sekolah dilindungi `SchoolRoute`
  (dialihkan ke `/admin`). Setelah memilih sekolah di "Ganti Sekolah" berlaku menu admin sekolah;
  pilihan "Biro Pendidikan" (`selectSchool(null)`) kembali ke mode yayasan.
- **Masuk sebagai pengguna** (impersonate, `ImpersonationView` di `apps/accounts/views.py`): admin yayasan
  mendapat token akun admin sekolah/guru/siswa yang aktif (bukan sesama yayasan) dengan klaim JWT
  `impersonator` (ikut tersalin saat token di-refresh); `/auth/me/` mengembalikan `impersonator`
  ({id, full_name} atau null). Setiap kali masuk dicatat di `ImpersonationLog` (baca saja di admin Django).
  Selama menyamar: ganti password ditolak, tidak bisa menyamar lagi. Frontend: halaman
  `/admin/masuk-sebagai` (`ImpersonatePage`), `AuthProvider.impersonate/stopImpersonating` — refresh token
  admin disimpan di `impersonatorStore` (`api/client.js`) lalu dipulihkan saat kembali (token akun yang
  dimasuki di-blacklist). Pita kuning `layouts/ImpersonationBanner.jsx` + item "Kembali ke ..." di menu akun.
  Keluar saat menyamar = keluar dari kedua sesi. `DashboardLayout` diberi `key` = user + sekolah.
- **Hak Akses & Mode Admin** (`apps/access`, halaman Super Admin `/admin/hak-akses` = `AccessPage`): fitur admin dipinjamkan ke guru
  lewat ceklis per sekolah. `AccessGrant` = satu jabatan (`LeadershipAccess` atau "Semua Guru") ATAU satu akun guru/admin; `modules` = kode dari
  `modules.py`, `is_full` = sama dengan admin (ikut fitur baru); hak guru = gabungan semuanya (`services.modules_for`). Akun tetap guru:
  tombol Guru | Admin (`ModeSwitcher`) mengirim header `X-Mode: admin`; `authentication.ModeJWTAuthentication` mengubah peran DI MEMORI
  menjadi admin (`User.act_as_admin`, `base_role`; tidak pernah tersimpan) HANYA untuk alamat fitur yang dicentang, selain itu tetap hak
  guru. Fitur admin baru = tambah `Module` + `PAGE_MODULES` di `utils/access.js` (kode sama, ada test). Guru ber-Mode Admin tidak bisa
  (juga admin yang dibatasi: `user.limited_access`, frontend `user.limited`) membuat admin, memberi jabatan, atau mengubah akun admin/pemegang hak akses (`privileged_users`). Frontend: `user.role` = peran efektif,
  `user.base_role` = asli, `user.acting`, `user.modules` (null = tidak dibatasi). Monitoring & obrolan selalu memakai peran asli.
  Admin sekolah: kolom `position="admin"` (tanpa baris = semua fitur) + akunnya; alamat fitur yang tidak dicentang ditolak 403 di
  autentikasi (`closed_for_admin`; `SHARED_READS` = yang tetap dibaca semua akun), Super Admin tidak pernah dibatasi.
  Fitur sensitif = `Module(explicit=True)` (`masuk_sebagai`): tidak ikut `is_full` / kolom Admin bawaan, harus dicentang; frontend
  `user.can_impersonate`. Pemegangnya hanya bisa memasuki `services.impersonation_targets` (guru & siswa sekolah itu, bukan pimpinan /
  pemegang hak akses); token berklaim `impersonation_school` = terkunci di sekolah itu, tanpa Mode Admin, 401 begitu hak dicabut.
- **Kartu akun** (cetak & WhatsApp; `apps/accounts/cards.py`, `components/AccountList.jsx`,
  `hooks/useAccountCards.js`, `utils/accountCards.js`): password tersimpan sebagai hash, jadi password LAMA
  tidak pernah bisa ditampilkan — kartu hanya berisi password jika password dibuat ulang. `POST
  /api/users/account-cards/` (`user_ids` | `classroom` | `role`, `reset_password`) mengembalikan kartu;
  reset massal memakai hash ringan seperti impor dan tidak pernah mengganti password akun sendiri (maks.
  `MAX_CARDS`). Reset password satu akun boleh dikosongkan (dibuat otomatis, dikembalikan sekali).
  Halaman Pengguna punya mode **Pilih** (centang per kartu lewat prop `selection` di `AdminCard`; pilihan
  disimpan per id sehingga tetap ada saat pindah halaman/penyaring) -> bilah bawah "Cetak Kartu (N)" ->
  `AccountCardsModal users=...` (`user_ids`). `AccountList` dipakai setelah reset, impor, dan "Cetak Kartu Akun": tombol WhatsApp
  (`wa.me/?text=`, pilih kontak di WhatsApp) & Salin per akun + Cetak Kartu. Halaman cetak
  `/cetak/kartu-akun` (`AccountCardsPrintPage`, di luar `DashboardLayout`, 10 kartu per A4) menerima data
  lewat `cardStore` (sessionStorage, dihapus saat halaman ditinggalkan — password tidak dikirim balik ke server).
- **Pengaturan Pembelajaran & feature flag** (Mapel Umum Tahap 1, `docs/spesifikasi-mapel-umum.md`, `apps/school_settings`):
  aturan yang bisa berubah (KKM, skala, predikat, bobot, opsi kuis QR, LKPD, monitoring, ...) = DATA, bukan konstanta.
  `registry.py`: `SETTINGS` (kunci, tab, jenis isian int/choice/bool/multi/bands/weights/fields, bawaan sistem, `scopes`
  yang boleh menimpa) + `FEATURES` (presentasi, penilaian_langsung, kuis_qr, lkpd_foto) + `clean_value`. Fitur baru =
  tambah kunci di registry, tanpa kolom baru. `SchoolSetting` (school, scope school/category/subject/classroom,
  scope_id, key, value JSON) hanya berisi nilai yang DIUBAH; tanpa baris = bawaan (sekolah baru otomatis dapat paket
  bawaan). `SettingChange` = riwayat (nilai lama/baru, null = bawaan; fitur dicatat dengan kunci `fitur.<kode>`).
  `SchoolFeature`: tanpa baris = MATI; ubah khusus Super Admin. Fitur belum jadi = `Feature(available=False)` ("Segera", tidak bisa dinyalakan). Baca HANYA lewat `services.get_setting(school, key,
  classroom=, subject=, category=)` / `SettingReader` (satu query per sekolah, sengaja tanpa cache lintas request
  karena cPanel multi-proses) dan `feature_enabled(school, code)`. Frontend: `DashboardLayout` memuat `/api/school-settings/effective/` ke `SettingsContext`;
  `useSetting(key)`, `useFeature(code)`; item menu boleh diberi `feature: '<kode>'` (disaring
  `utils/settings.js::filterNavByFeatures`). Halaman `/admin/pengaturan-pembelajaran` (`LearningSettingsPage`, tab per
  grup + Fitur + Riwayat, isian `components/settings/SettingEditor.jsx`, "Kembalikan ke default", "Pakai nilai lama").
  **Kategori mapel & mode kelas** (Tahap 2, `master_views.py`): `ClassMode` (global, kode tetap, tidak bisa dihapus,
  diubah Super Admin; 3 mode awal dari migrasi data), `SubjectCategory` (per sekolah; dipakai mapel = tidak bisa
  dihapus, nonaktifkan), `SubjectProfile` (mapel -> kategori, CASCADE ke mapel; tanpa baris = tanpa kategori). Mode
  TIDAK punya kolom: bawaan kategori / mapel / kelas = pengaturan `kelas.mode_default` (jenis isian `mode`, pilihan
  dari ClassMode aktif) di cakupan itu. `SettingReader.resolve(subject=...)` otomatis memakai kategori mapel, jadi
  aturan per kategori berlaku untuk semua kunci. `/effective/` mengirim `class_mode` {code, name,
  needs_student_device}. Admin: tab Kategori Mapel (`SubjectCategoriesPanel`: kategori, kategori & mode tiap mapel +
  isi massal, master mode). Guru: `components/ClassModePanel.jsx` di Ringkasan kelas, hanya jika fitur `mode_kelas`
  menyala DAN mode tanpa perangkat siswa (alat Kuis QR masih "Segera").
  **Penilaian langsung** (Tahap 3, `apps/grading`, fitur `penilaian_langsung`): `GradeType` (jenis per sekolah, kelompok
  formatif/sumatif, `default_weight` untuk Tahap 7; dipakai = tidak bisa dihapus; "Buat jenis awal"), `GradeActivity`
  (per pengampu, dipakai bersama tim seperti konten; `scale` + `bands` DISALIN dari nilai.skala/nilai.predikat saat
  dibuat; `source` manual/kuis_qr/lkpd), `GradeEntry` (satu per kegiatan-siswa: `value` sesuai skala, `score` skala 100,
  `status` hadir/tidak_hadir; kosong + hadir + tanpa catatan = dihapus). Konversi di `scales.py` dan
  `frontend/src/utils/grading.js` WAJIB sama: 0-4 x 25, predikat = (min + min di atasnya) // 2 (A95 B85 C77 D37).
  KKM = get_setting nilai.kkm (kelas/mapel/kategori/sekolah). Menulis hanya saat fitur menyala (baca tetap boleh);
  admin hanya melihat; siswa tidak punya akses (nilai baru tampil di laporan Tahap 7). Halaman guru
  `/guru/kelas/:id/penilaian` (`DirectGradingPage`, grid `components/grading/ScoreGrid.jsx`: Enter ke baris berikut,
  simpan otomatis 600 ms, "Isi yang kosong dengan", Tidak hadir, catatan). Pintu masuk: `ClassModePanel` (tombol kecil
  jika mode memakai perangkat). Admin: `GradeTypesPanel` di tab Penilaian.
  **Mode presentasi kelas** (Tahap 4, fitur `presentasi`, TANPA tabel/endpoint baru): halaman di luar `DashboardLayout`
  `/presentasi/materi/:id` (`MaterialPresentationPage`: slide pembuka judul + capaian, satu slide per konten PDF/video/
  link, penutup; materi media dialihkan) dan `/presentasi/media/:id` (`MediaPresentationPage`: `MediaPlayer` mode
  pratinjau = jawaban tidak disimpan, siswa tidak login, guru mengklik jawaban). Bingkai `components/presentation/
  PresentationFrame.jsx`: tombol Mulai -> layar penuh, panah/Spasi/PageUp/PageDown (remote), B/titik = layar hitam,
  tombol & kursor hilang saat tetikus diam, timer, A-/A+ (CSS zoom), tema. Pengaturan dibaca sendiri lewat
  `/effective/` + mapel/kelas materi (`loadPresentation.js`): `presentasi.ukuran_huruf`, `.tema`, `.tampil_timer`,
  `.timer_default`. Remote di media "menekan" tombol berpenanda `data-present="next|prev|map"` (StepPlayer/MediaPlayer).
  Fungsi murni + test: `utils/presentation.js`. Pintu masuk (hanya jika fitur menyala): `ClassModePanel` ->
  `/guru/kelas/:id/presentasi` (`ClassPresentationPage`), tombol Presentasi di `MaterialsManager` & `MediaPlayerPage`.
  **Kuis kartu QR** (Tahap 5, `apps/qr_quiz`, fitur `kuis_qr`; cukup fitur ini untuk menyimpan nilai): kartu = nomor 1..N
  (tanpa tabel kartu), QR berisi `SG:<nomor>` (koreksi galat H), huruf A atas / B kanan / C bawah / D kiri; ARAH QR =
  jawaban (`utils/qrQuiz.js::optionFromPosition`, sudut garis kiri-atas -> kanan-atas). `CardAssignment` (peta kartu
  kelas -> siswa, unik nomor & siswa per kelas; isi otomatis urutan nama), `QuizSession` (per pengampu/tim, `questions`
  = SALINAN soal [{text, choices, correct}] 2..`kuis_qr.jumlah_opsi`, bisa diambil dari soal PG asesmen kelas-mapel;
  `current_question` + `revealed` = keadaan TV; soal terkunci setelah ada jawaban), `QuizAnswer` (satu per sesi-soal-
  siswa; pindai ulang mengganti jika `kuis_qr.boleh_pindai_ulang`). Selesai (`services.finish`) = `GradeActivity`
  sumber `kuis_qr`, jenis "Kuis QR" (dibuat otomatis), nilai = benar / jumlah soal x 100 dikonversi ke skala sekolah,
  siswa tanpa jawaban = tidak hadir; setelah selesai terkunci. Pemindai `/kuis-qr/:id/pindai` (HP guru, `zxing-wasm`
  reader, wasm disajikan sendiri lewat `?url`, `components/qrQuiz/qrScanner.js`; bacaan dikirim otomatis bila pilihan
  sama di 2 gambar berturut-turut, `updateStreaks`), layar TV `/kuis-qr/:id/layar` (bingkai presentasi, grafik tanpa
  nama jika `kuis_qr.tampil_hasil_layar`); keduanya membaca sesi tiap 2 detik (`hooks/useQuizSession.js`, polling).
  Halaman kelas `/guru/kelas/:id/kuis-qr` (`QrQuizPage`: sesi, `QuizFormModal`, `CardMapModal`); cetak set kartu
  `/cetak/kartu-qr?dari=&sampai=` (`QrCardsPrintPage`, pustaka `qrcode`, A5 = 2 / A6 = 4 per A4; tombol juga di tab Kuis
  QR Pengaturan Pembelajaran). Uji baca banyak QR dengan gambar buatan sudah lolos; jarak baca di kelas asli belum diuji.
  **Monitoring progres guru** (Tahap 8, `apps/monitoring`, fitur `monitoring`): pimpinan melihat keaktifan guru.
  Akses (`access.py`): fitur menyala DAN jabatan ada di `monitoring.jabatan_akses` — `superadmin` (peran), `admin_sekolah`
  (peran, bawaan TIDAK dicentang), atau jabatan `LeadershipAccess` (school, user, position kepala_sekolah/waka_kurikulum/
  waka_kesiswaan/lainnya, is_active; akun guru tetap guru; dikelola admin di tab Monitoring Pengaturan Pembelajaran,
  `LeadershipPanel`). Guru biasa & siswa 403. Indikator DINAMIS: `monitoring.indikator_guru` jenis isian `indicators` =
  [{code, weight, target?}] dari katalog `registry.INDICATORS` (presensi, nilai, materi, kuis, tugas, aktivitas; indikator
  `counted` punya target per kelas-mapel per pekan, lainnya target dari jadwal). Indikator baru = tambah di `INDICATORS` +
  hitungannya di `services.counted_sources`/`teacher_progress`. Skor (`scores.py`, murni): capaian = tercapai/target maks.
  100%, indikator tanpa target (mis. guru tanpa jadwal) dilewati & bobotnya dibagi ulang, status dari
  `monitoring.ambang_status`. Pertemuan terjadwal = blok jam jadwal aktif (`schedule.services._lesson_blocks`, sama dengan
  "Buat sesi dari jadwal"; pelajaran hari ini yang belum mulai tidak dihitung), tercatat = ada sesi pengampu di tanggal itu
  yang berpresensi; tanpa jadwal aktif = sesi yang dibuat guru. Konten dihitung untuk PEMBUATNYA di kelas-mapel tersaring
  (tim ikut). Periode `periods.py` (minggu/bulan/semester ini, rentang; akhir maks. hari ini). `ActivityLog` hanya untuk
  aktivitas yang tidak tercatat di tabel lain (login, buka materi, presentasi, isi penilaian langsung, kuis QR), ditulis
  `activity.ActivityLogMiddleware` setelah respons 2xx (respons tidak diubah, error ditelan, hanya jika fitur menyala,
  aksi+objek sama dalam 10 menit = sekali); presentasi lewat `POST /api/monitoring/log/` (`usePresentationLog`). Frontend:
  menu `MONITORING` (`feature` + `access: 'monitoring'`, izin dari `/api/monitoring/access/` di `DashboardLayout`),
  halaman `/monitoring` (`pages/monitoring/`: Ringkasan, Progres Guru + `TeacherDetailModal` riwayat, Per Kelas + siswa,
  Peringatan), ekspor Excel (`export.py`), cetak/PDF `/cetak/monitoring` (kop Identitas + tanda tangan diketik), fungsi
  murni `utils/monitoring.js`.
  **JP terlaksana** (Tahap 8b): `services.meeting_stats` juga mengembalikan `jp` = {pengampu: {(tanggal, id jam): [bobot,
  tercatat]}} — blok berpresensi dipasangkan ke blok paling awal hari itu; tanpa jadwal = sesi (durasi/45 menit JP).
  `teacher_jp` menggabungkan per guru (kelas gabungan dihitung sekali) + `weekly` = JP resmi (`weekly_hours` Distribusi
  JP) atau jam di jadwal mingguan. Indikator katalog `jp`, peringatan `low_jp` (`monitoring.batas_jp`, bawaan 80%), kolom
  JP di Progres Guru/rincian/Excel/cetak.
  **Surat teguran** (Tahap 8b, `letters.py`, `letter_views.py`): `WarningLetter` (nomor urut per sekolah per tahun dari
  `Letterhead.number_format` {no}/{bulan}/{tahun}/{kode}; tingkat Teguran I-III, saran = jumlah surat terkirim + 1; isi
  dari `draft_letter` (temuan Monitoring) bisa diedit; kop & penanda tangan DISALIN saat terbit; tidak bisa diubah/dihapus,
  hanya `cancel` dengan alasan; `read_at`, `whatsapp_sent_at`). Menerbitkan/batal/WA = HANYA Kepala Sekolah
  (`letters.can_issue`: LeadershipAccess kepala_sekolah aktif + fitur menyala); pimpinan Monitoring melihat semua; guru
  hanya miliknya (`?mine=1`, `read`, `unread-count`). `Letterhead` (kop per sekolah: yayasan, alamat, telp, email, web,
  NPSN, kota, format nomor; nama/slogan/logo dari Identitas) diisi admin (`LetterheadPanel`). `TeacherContact.whatsapp`
  (tabel baru, `normalize_whatsapp` -> 62...) diisi guru sendiri (Profil, `WhatsAppCard`), admin, atau Kepala Sekolah.
  WA = tautan `wa.me/<nomor>?text=` berisi nomor/perihal + tautan `/surat?id=` (tanpa lampiran otomatis). Frontend:
  `components/monitoring/LetterDocument.jsx` (surat ber-kop, dipakai pratinjau/Surat Saya/cetak), `LetterFormModal`,
  `LetterShare`, `LettersTab` (tab Surat Teguran), halaman guru `/surat` (`MyLettersPage`, menu "Surat Saya" + badge
  `letters`), cetak `/cetak/surat/:id`, fungsi murni `utils/letters.js`.
  Format surat (Tahap 8c) mengikuti surat dinas sekolah: `components/monitoring/LetterheadHeader.jsx` (logo kiri, baris
  serif tebal abu-abu: yayasan, `official_name`, “`tagline`”, `region`; satu baris alamat/telp/fax/email/web huruf ramping
  di antara dua garis — dipakai juga cetak laporan Monitoring), isi Arial, Nomor/Lampiran/Perihal sejajar, salam
  `greeting_open`/`greeting_close` dari Kop Surat (kosong = "Dengan hormat,"; pembuka silaturahim di draf hanya jika ada salam).
  Aturan fitur Mapel Umum: hanya MENAMBAH (tabel/endpoint/halaman baru), fitur lama tidak diubah, fitur baru dibungkus
  feature flag, migrasi bisa rollback, satu tahap per branch.
- **TeachingAssignment** (pengampu): `teacher` + `subject` + `classroom` (semua PROTECT, kombinasi unik) → unit utama tempat materi & tugas ditempelkan. `weekly_hours` = JP resmi per minggu (opsional, dari distribusi JP).
- **Tim pengampu** (`docs/REQUIREMENTS.md` MAT-TEAM): beberapa guru satu mapel di kelas yang sama = satu tim
  (`TeachingAssignment.team()`, `class_subject`, `has_team_member`). Materi, bab, konten, kuis/latihan, tugas,
  asesmen, pengumpulan & nilai kelas-mapel itu DIPAKAI BERSAMA: selector konten memakai
  `team_assignments_for(user, school)` (bukan `teaching_assignments_for`; presensi/sesi/jadwal tetap per guru),
  `?teaching_assignment=<id>` disaring `academics/filters.py::TeamContentFilter` (= seluruh tim), field FK di
  serializer memakai `team_assignments_for_request`, cek "guru pengampu" memakai `has_team_member`, validasi
  syarat/bab/Post Test = kelas-mapel sama. Jalur belajar siswa dikelompokkan per (kelas, mapel)
  (`progress.group_key`), jadi satu urutan & progres tidak ganda; urutan materi/bab dihitung per tim. Konten tetap
  tercatat di pengampu pembuatnya (tanpa migrasi). Rekap nilai memuat tugas seluruh tim; laporan kelas satu kolom
  per mapel. `/api/teaching-assignments/` mengirim `team_teachers`; frontend `utils/teams.js` (siswa: satu kartu
  per kelas-mapel). `materials/sharing.py`: **Salin ke Kelas Lain** (`copy_materials`, mapel sama kelas lain,
  hasil DRAF, file disalin, bab dicocokkan judul, syarat tugas/asesmen & progres tidak ikut) dan **Gabungkan
  materi kembar** (`merge_materials`: siswa yang menuntaskan materi kembar -> `unlocked` di materi yang
  dipertahankan, refleksi & pengesahan ikut, materi kembar dihapus).
- **Praktik menulis kode** (MAT-CODE-A; `apps/materials/code_practice.py` + `code_views.py`): `CodeExercise` (1-5 per
  materi, `language` html/python/php/flowchart/math, `checks`, `variables`) dan `CodeAttempt` (kode terakhir, `passed_code`, `passed_at`, `check_count`).
  Kode siswa dijalankan & diperiksa di BROWSER (jangan pernah menjalankan kode siswa di server): HTML/CSS/JS di iframe
  `sandbox="allow-scripts allow-modals"` (tanpa allow-same-origin) + skrip `RUNNER` di `utils/codePractice.js`;
  Python & PHP di Web Worker (`workers/pythonWorker.js`, Pyodide disajikan sendiri dari `/pyodide/` lewat plugin di
  `vite.config.js`, `.htaccess` memberi MIME `.wasm`/`.mjs`; `PYTHON_RUNNER` membungkus input() & error per baris).
  Syarat `coding` di `progress.material_checks` (`code_passed`); alur: konten -> Latihan Pemahaman -> Praktik ->
  Cerita Reflektif. Editor CodeMirror 6 (`components/code/CodeEditor.jsx`) dimuat lazy. PHP (MAT-CODE-B):
  `workers/phpWorker.js` (php-wasm 8.4 saja, proses baru per run, STDIN dari `phpPrelude`, pesan error lewat
  `splitPhpOutput`); worker dijalankan lewat `components/code/workerRunner.js::runCode`; `vite.config.js`:
  `worker.format = 'es'`, `optimizeDeps.exclude: ['php-wasm']`. Matematika (MAT-CODE-C, `math_check.py`):
  satu-satunya jenis yang diperiksa di SERVER (`/check/`, sympy) dan kuncinya (`checks`, `variables`) dihapus dari
  respons siswa; siswa menerima `questions` berangka acak (`values_for`). JANGAN memakai sympify/parse_expr untuk
  jawaban siswa (eval) — pakai `parse_math`. Flowchart (MAT-CODE-D): editor blok `FlowchartEditor` + diagram SVG
  otomatis (`utils/flowchart/layout.js`), dijalankan `utils/flowchart/program.js::runProgram` (tanpa worker, batas
  langkah), program = teks JSON. Impor Excel soal Praktik (MAT-CODE-E): `materials/code_excel.py`, lembar Soal +
  Cek Program/Cek HTML/Soal Matematika/Variabel, judul sama = diganti, divalidasi `CodeExerciseSerializer`.
- **Impor Bab, Materi & Tugas** (`apps/materials/plan_excel.py`, `docs/REQUIREMENTS.md` MAT-PLAN, tombol
  "Impor Excel" di tab Materi & Tugas -> `PlanImportModal`): satu file "Rencana Pembelajaran" per kelas-mapel
  (lembar Bab, Materi, Tugas). Template berisi data seluruh tim (atau contoh jika kosong, contohnya diuji lolos).
  Dicocokkan lewat JUDUL: sama = diperbarui, baru = dibuat; tidak ada yang dihapus; urutan baris = urutan.
  Validasi memakai `MaterialSerializer`/`TaskSerializer`; materi PDF baru ditolak (file lewat form). Capaian &
  konsep = satu per baris di sel. Lembar ganda memakai `common/excel.py::fill_data_sheet`, `open_workbook`, `sheet_rows`.
- **Jadwal pelajaran mingguan** (`apps/schedule`, panduan `docs/jadwal/README.md`): **Timetable** (versi jadwal milik
  satu sekolah: `school`, `code` unik per sekolah, `academic_year`, `semester`, `effective_from`, `is_active` = satu
  yang aktif PER SEKOLAH). **TimeSlot**: `day` (Senin = 0 … Ahad = 6, sama dengan `date.weekday()`), `period`,
  `starts_at`, `ends_at`, `kind` (`lesson`/`activity`), `label`. **TimetableEntry**: `time_slot` + `teaching_assignment`.
  `User.teacher_code` (kode guru di jadwal, mis. A0372) TIDAK unik global — dicocokkan hanya di antara anggota
  sekolah itu. Pekan sekolah boleh Sabtu–Kamis (Jumat libur). Kelas gabungan = guru & mapel sama di beberapa kelas
  pada jam yang sama; bukan bentrok (`services.find_conflicts`). Impor: `python manage.py import_timetable
  <file.json> --school <kode> [--dry-run]` (`timetable_import.py`; mapel/kelas/guru dicari & dibuat di sekolah itu,
  guru baru otomatis terdaftar di sekolah itu; aman diulang). File JSON berisi nama guru: simpan lokal
  (`docs/jadwal/*.json` di-.gitignore). `GET /api/timetable/` (jadwal aktif sekolah aktif, isi sesuai peran; admin
  bisa `?classroom=`/`?teacher=`) dan `GET /api/timetable/teacher-loads/` (admin).
  Impor Excel di menu admin (`timetable_excel.py`: lembar Info, Slot Waktu, Jadwal, Guru, Mapel, Distribusi JP
  opsional -> diubah ke bentuk JSON lalu `import_timetable` yang sama; kelas diambil dari kolom Kelas,
  tingkat = kata pertama; contoh template diuji lolos impor). `TimetableImportModal` (Periksa -> Impor, akun
  guru baru lewat `AccountList`). **Buat sesi dari jadwal** (`services.sessions_from_timetable`): guru memilih
  rentang tanggal (maks. 31 hari), satu `TeachingSession` per pengampu per blok jam berurutan (dipisah
  istirahat/kegiatan), judul "Mapel (Jam 1-2)", sesi yang sudah ada (pengampu + jam mulai sama) dilewati,
  tanggal sebelum `effective_from` dilewati. Tombol "Buat dari Jadwal" di halaman Sesi Mengajar.
- **Material** (materi): `teaching_assignment` (PROTECT, tidak bisa dipindah), `title`, `description`, `material_type` (`pdf`/`video`/`link`), `file` + `original_filename` (khusus PDF, maks. 10 MB), `url` (video/link), `is_published` (draf tidak terlihat siswa), `created_by`.
- **Capaian & urutan materi** (`apps/materials/progress.py`): `Material.order` (urutan per kelas-mapel, materi
  baru = terakhir, ubah lewat `reorder`), `objectives` (daftar capaian, dicentang siswa; multipart dikirim
  sebagai teks JSON), `required_task` (+ `min_task_score` skala 100, kosong = cukup kumpul),
  `required_assessment` (harus `passed`/`graded` di `results.py`), `require_teacher_approval`. Syarat
  "dibuka" selalu ada. `MaterialProgress` per siswa: `opened_at`, `checked_objectives`, `teacher_approved`,
  `unlocked` (guru menandai tercapai + `note`). Materi ke-N terbuka jika SEMUA materi terbit sebelumnya
  tercapai (`chain_locks`); materi terkunci: `url`/file disembunyikan, download & open 403. Tugas/asesmen
  syarat materi terkunci ikut terkunci (`locked_by_material` di serializer; `ensure_content_unlocked` di
  my-submission PUT & start). Frontend: `utils/learningPath.js`, `MaterialViewer` (panel capaian),
  `MaterialProgressModal` (guru), tombol urutan di `MaterialsManager` (halaman satu kelas-mapel).
  **Cerita reflektif:** `Material.require_reflection` (bawaan True untuk materi baru; materi lama dimigrasi
  False agar progres siswa tidak terkunci) -> syarat `reflection`; `MaterialProgress.reflection` +
  `reflected_at`, ditulis/diubah siswa lewat `POST .../reflection/` (min. 20 karakter), dibaca guru di
  `MaterialProgressModal`. **Tampilan modul** (tab Materi di `StudentSubjectPage`,
  `components/MaterialModule.jsx`): kiri "Yang akan dipelajari" + daftar materi berurutan (gembok/centang),
  kanan "Daftar Aktivitas" (isi materi per konten, Latihan Pemahaman/capaian, tugas, asesmen, pengesahan —
  `utils/learningPath.js::moduleActivities`) + Cerita Reflektif (`ReflectionBox`). Isi materi dibuka lewat
  `MaterialViewer contentOnly` (`itemId` = konten tambahan yang dibuka).
  **Beberapa konten per materi** (`MaterialItem`, `docs/REQUIREMENTS.md` MAT-MOD-A): konten utama tetap di
  `Material` (file/url); konten tambahan (maks. 10, PDF/video/link, `order`) dikelola guru lewat
  `/api/material-items/` (tombol "Konten (N)" -> `MaterialItemsModal`). Syarat `opened` = konten utama
  dibuka DAN semua id konten ada di `MaterialProgress.opened_items` (`POST /api/material-items/{id}/open/`).
  File dihapus lewat sinyal `post_delete` (ikut terhapus saat materi dihapus).
  **Latihan Pemahaman** (MAT-MOD-B): `Material.practice_quiz` (bentuk & penilaian sama dengan kuis capaian,
  `objective_quiz.py`, maks. 10 soal), syarat `practice` (lulus = `MaterialProgress.practice_passed_at`).
  Alur siswa: semua konten dibuka -> latihan (`components/PracticeQuiz.jsx`, satu soal per layar, benar
  semua, boleh ulang) -> Cerita Reflektif (endpoint `reflection` menolak sebelum lulus). Guru: tombol
  "Latihan (N)" -> `PracticeImportModal` (Excel lembar "Latihan", isi file mengganti semua soal; pola
  impor bersama `QuizImportModal`).
  **Bab + Post Test** (MAT-MOD-C): `Chapter` (per kelas-mapel: `title`, `description` = "yang akan dipelajari",
  `order`, `post_test` = asesmen kelas-mapel yang sama) dan `Material.chapter` (kosong = tanpa bab; hapus bab ->
  materi jadi tanpa bab). Urutan belajar (`progress.sort_key`): tanpa bab dulu, lalu per bab, lalu `order`.
  `chain_blockers`: materi bab berikutnya terkunci sampai Post Test (terbit) bab sebelumnya passed/graded;
  `locked_by` bisa berisi judul Post Test. Post Test terkunci (`content_locks`) sampai semua materi babnya
  tercapai. Siswa: jika ada bab, `StudentSubjectPage` memakai `components/ChapterModule.jsx` (daftar bab kiri,
  akordeon materi + kartu Post Test kanan); tanpa bab tetap `MaterialModule`. Guru: tombol "Bab" ->
  `ChaptersModal`, pilihan "Bab" di form materi, daftar materi dikelompokkan per bab.
- **Media Pembelajaran Interaktif (MPI)** (`apps/learning_media`, `docs/REQUIREMENTS.md` MPI-*): Media → Bagian →
  Stasiun → Langkah sebagai DATA JSON (`schema.py`, `schema_version`), bukan kode. `InteractiveMedia` (`school`
  kosong = Pustaka Super Admin, dibagikan lewat `InteractiveMediaShare`; diubah pembuatnya/admin) menyimpan `draft`
  (simpan = cek ringan; pratinjau/terbit = cek lengkap, pesan per lokasi). Terbit = `InteractiveMediaVersion` baru
  (`source` draf, `content` untuk siswa, `keys` kunci terpisah). Id bagian/stasiun/langkah TETAP; progres per id,
  jadi edit setelah terbit aman (bintang & selesai tidak pernah turun). Dipasang di kelas sebagai Materi
  `material_type = "media"` (`interactive_media` PROTECT + `media_settings`: unlock sequential/free, schedule,
  leaderboard, pretest/posttest = asesmen kelas-mapel sama) → syarat `media` di `progress.material_checks`.
  Jenis langkah = subkelas `steps.StepKind` + `register()` (kontrak plugin mapel); isian/seret/jodoh memakai
  `assessments/interactive.py`. Semua latihan dinilai di SERVER dengan kunci versi yang dipakai siswa; id pilihan
  acak saat terbit, urutan diacak per siswa (seed materi-siswa). Bintang: `services.stars_for` (salah, petunjuk,
  buka jawaban). Guru/admin = pratinjau tidak disimpan; "masuk sebagai" = lihat saja (`impersonator_id`).
  `client_uid` mencegah jawaban ganda dari antrean offline. Frontend `src/mpi/`: `engine.js` (fungsi murni, ada test),
  `registry.js` (komponen per jenis langkah; plugin = `registerStep`), `MediaPlayer` -> `StationMap` / `StepPlayer`;
  halaman `/siswa|guru|admin/media/:id` (`MediaPlayerPage`, guru/admin = pratinjau) dan `/cetak/ringkasan-media/:id`.
  Tipe materi `media` ada di `MATERIAL_TYPES`; pilihan konten unggahan/tautan memakai `CONTENT_TYPES` (tanpa media).
  Studio: `/guru|admin/media-interaktif` (daftar; Super Admin mode yayasan = Pustaka) dan `.../:id`
  (`MediaStudioPage`; fungsi murni `mpi/studio.js`, komponen `mpi/studio/`). Gambar = `InteractiveMediaAsset`
  (`assets.py`: cek isi, kompres WEBP ≤1600 px), dirujuk "asset:<id>", ditampilkan lewat `useImageSrc`/`AuthImage`.
  **Impor** (MPI-G, `importers/`): setiap sumber (Excel/CSV, JSON, Word, PPTX, PDF, tautan, bank soal) -> `ImportResult`
  (potongan draf + errors/warnings + gambar "pending:<n>") -> `merge` (append: bagian berjudul sama digabung, id bentrok
  dibuat baru; replace) -> cek ringan (wajib) & lengkap (catatan) -> diterapkan ke draf; gambar diunggah saat diterapkan.
  **Ambil dari Sekolah** (`library.py`, Super Admin, Pustaka Media -> `TakeFromSchoolModal`): media TERBIT sekolah disalin ke
  Pustaka beserta gambarnya, langsung terbit + dibagikan; semua atau tidak sama sekali. `origin` mencegah diambil dua kali,
  `origin_label` = pembuat & sekolah asal.
  **Pasang ke Kelas** (`attach.py`, guru, `AttachMediaModal` di kartu media & Studio): terbit saja belum terlihat siswa; tombol ini
  membuat Materi terbit di banyak kelas-mapel guru sekaligus lewat `MaterialSerializer` (draf yang ada diterbitkan, tidak dobel).
  Template Excel = isi draf + kolom Id (bolak-balik identik, ada test); jenis khusus Studio (hotspot/plugin) dipertahankan
  lewat Id. Wizard `mpi/studio/ImportMediaModal.jsx`. Langkah `link` (Tautan) dibuat untuk impor tautan.
  **Plugin mapel** (MPI-H): backend `apps/learning_media/plugins/` (dimuat `LearningMediaConfig.ready()`), frontend
  `src/mpi/plugins/index.js` (diimpor MediaPlayer & Studio: `registerStep`, `registerStudioKind`, `registerStepForm`).
  Flowgorithm: interpreter JS (`plugins/flowgorithm/interpreter.js`) dan Python (`plugins/flowgorithm/interpreter.py`)
  WAJIB identik (pesan, batas, urutan hitung langkah) — ubah keduanya bersamaan dan tambahkan kasus ke
  `conformance.json` (dipakai test kedua sisi). Jangan pernah memakai eval untuk program siswa. Uji tersembunyi
  hanya di kunci versi. Contoh plugin kedua: `exposure` (DKV).
  Konten HTML5/H5P (MPI-K): langkah `embed`/`embed_task` di iframe sandbox dari ORIGIN LAIN (alamat domain LMS ditolak:
  `steps.blocked_embed_host`, setting `EMBED_BLOCKED_DOMAINS`; pemutar `mpi/bridge.js::isSafeEmbed`). Pesan bridge
  divalidasi (asal iframe + origin + nonce); laporan skor dari browser tidak terbukti -> hanya untuk latihan.
  Simulasi (langkah `simulation`, `docs/mpi-simulasi.md`): peraga HTML mandiri di `frontend/public/mpi/.../sim/*.html`
  (`src` WAJIB path `/mpi/...html`, URL luar ditolak backend `steps.SIMULATION_SRC` & frontend `mpi/simulation.js` — aturan
  sama), iframe `sandbox="allow-scripts allow-downloads"` saja, protokol `mpi:ready/resize/progress/done` + `mpi:init {params}`. Tidak
  berskor; `mpi:done` -> aksi stasiun `complete` (hanya `StepKind.completable`) menandai `run[step].done`, menahan Lanjut
  jika `require_done`; tanpa `mpi:ready` 8 detik = Lanjut dibuka.
  Laporan (MPI-J): `reports.py` (N-Gain dari nilai pengerjaan pertama Tes Awal/Akhir), halaman `MediaReportPage`.
  Isi siap impor ada di `docs/mpi/` (dibuat skrip, dijaga `ContentTests`); ubah lewat skripnya lalu buat ulang.
- **Task** (tugas; sengaja bukan "Assignment" agar tidak rancu dengan TeachingAssignment): `teaching_assignment` (PROTECT, tidak bisa dipindah), `title`, `instructions`, `attachment` + `attachment_filename` (opsional), `due_at`, `max_score` (1–1000), `allow_late`, `is_published`, `created_by`.
- **Submission** (pengumpulan): `task` (PROTECT), `student` (PROTECT), `text_answer`, `file` + `original_filename`, `is_late` (disimpan saat mengumpulkan), `submitted_at`. Satu per (tugas, siswa).
  - Aturan (`apps/tasks/services.py`): sebelum tenggat siswa boleh kumpul/ganti/batal; setelah tenggat pengumpulan pertama diterima dan ditandai terlambat jika `allow_late`, pengumpulan yang sudah ada terkunci. Minimal ada teks atau file.
  - Penilaian: `score` (Decimal 0–`max_score`, null = belum dinilai), `feedback`, `graded_by`, `graded_at`. Pengumpulan yang sudah dinilai terkunci bagi siswa sampai guru menghapus nilainya (`score: null`).
  - Rekap nilai hanya memuat tugas yang terbit; rata-rata = rata-rata (nilai/maks × 100) dari tugas yang sudah dinilai. CSV memakai pemisah `;`, koma desimal, dan BOM UTF-8 (untuk Excel berbahasa Indonesia).

## Aturan Coding

### Umum
- Nama variabel, fungsi, class, model, field, dan endpoint menggunakan **bahasa Inggris**; teks yang tampil ke pengguna (label, pesan error, notifikasi) menggunakan **Bahasa Indonesia**.
- Kode sederhana dan mudah dibaca — proyek ini juga bahan belajar siswa. Hindari abstraksi berlebihan.
- Komentar secukupnya, dalam Bahasa Indonesia, untuk menjelaskan *mengapa*, bukan *apa*.
- Jangan commit rahasia. Konfigurasi lewat file `.env` (sediakan `.env.example`).
- Kerjakan per fase sesuai rencana; jangan menambah fitur di luar lingkup tanpa persetujuan.

### Backend (Django/DRF)
- Semua endpoint di bawah prefix `/api/`, gaya REST, nama resource jamak (`/api/classes/`, `/api/subjects/`, `/api/materials/`, `/api/assignments/`, `/api/submissions/`).
- Gunakan `ModelViewSet` + router bila cocok; logika bisnis yang kompleks taruh di model/service, bukan di view.
- Pesan error yang tampil ke pengguna harus berbahasa Indonesia. 404 bawaan Django diganti otomatis oleh `apps/common/exceptions.py`.
- Pengaturan yang berbeda antar lingkungan dibaca dari `.env` (lihat `backend/.env.example`); `DEBUG=False` tanpa `SECRET_KEY` sengaja gagal dijalankan.
- Queryset yang memakai `annotate(Count(...))` wajib diberi `.order_by(...)` eksplisit: Django tidak menerapkan `Meta.ordering` pada query GROUP BY.
- Impor pengguna hanya MEMBUAT akun; melengkapi data akun lama lewat "Lengkapi NIS/NIP" (`apps/accounts/user_update.py`,
  `UpdateUsersModal`). Impor pengguna: password kosong dibuat otomatis (kata + 4 angka) dan hanya dikembalikan sekali; password awal di-hash dengan iterasi ringan (`IMPORT_HASH_ITERATIONS`) lalu otomatis di-upgrade Django saat login pertama. Username siswa kosong = NIS.
- Permission konten kelas (materi, tugas) memakai `ContentPermission`; action khusus peran menimpa `permission_classes` di `@action`.
- **Hak akses wajib dicek di backend** (permission class per peran + filter queryset), jangan hanya mengandalkan frontend:
  - Admin: kelola semua data.
  - Guru: hanya kelas/mapel yang ia ampu.
  - Siswa: hanya materi/tugas di kelasnya dan pengumpulan miliknya sendiri.
- Validasi upload: batasi ekstensi (PDF, DOC/DOCX, ZIP, gambar) dan ukuran maksimum (mis. 10 MB).
- Gunakan pagination default DRF untuk list.
- Format waktu disimpan UTC, `TIME_ZONE = "Asia/Jakarta"`, `LANGUAGE_CODE = "id"`.
- Style: PEP 8, format dengan `black` dan urutkan import dengan `isort` (konfigurasi di `backend/pyproject.toml`, panjang baris 110).
- Tulis test (`APITestCase`) minimal untuk hak akses dan alur utama tiap modul.

### Frontend (React/Vite/Tailwind)
- Komponen fungsional + hooks, file komponen `PascalCase.jsx`, hooks `useSesuatu.js`.
- Semua panggilan API lewat folder `src/api/`, memakai satu instance Axios (`src/api/client.js`) dengan interceptor untuk menambahkan token dan auto-refresh saat access token kedaluwarsa.
- Access token disimpan di memori, refresh token di `localStorage`. Refresh token dirotasi (sekali pakai) dan di-blacklist saat logout.
- URL halaman memakai Bahasa Indonesia (`/admin/pengguna`, `/guru`, `/siswa`, `/profil`).
- Base URL API dari `import.meta.env.VITE_API_URL`.
- Route diproteksi berdasarkan login dan peran (`ProtectedRoute`, `RoleRoute`).
- Styling hanya dengan kelas Tailwind; buat komponen reusable untuk elemen yang berulang.
- Tampilan responsif (banyak siswa mengakses dari HP).
- Setiap halaman menangani state *loading*, *error*, dan *data kosong*.
- Format kode dengan Prettier (`npm run format`), lint dengan oxlint (`npm run lint`).
- Test frontend (`npm test`) memakai runner bawaan Node (`node --test`) untuk fungsi murni di
  `src/**/*.test.js` (tanpa browser). Logika yang rawan salah dipisah menjadi fungsi murni agar bisa
  diuji, contoh `utils/richText.js` dan `utils/examMonitor.js`.

## Aturan Tampilan (UI)

Semua halaman baru wajib mengikuti aturan ini agar tampilan konsisten.

### Identitas & gaya
- Identitas sekolah diatur admin di menu **Identitas Sekolah** (`/admin/identitas`): nama sekolah,
  slogan, nama aplikasi (judul tab), dan logo. Disimpan di `SiteSettings` (satu baris, `load()`),
  dimuat sekali oleh `context/BrandingProvider.jsx`; komponen membaca lewat `useBranding()` —
  JANGAN menulis nama sekolah langsung di komponen. `SCHOOL` di `utils/constants.js` hanya nilai
  bawaan. `SchoolLogo` menampilkan logo unggahan, atau logo placeholder bawaan jika belum ada.
  **Jangan** menyalin merek, logo, atau ilustrasi dari produk lain.
- Warna utama hijau `brand-600` = `#1F8A4C` (palet `brand-50`–`brand-900` di `src/index.css`).
  Latar halaman `bg-surface` (abu-abu sangat muda). Jangan menulis kode warna hex langsung di
  komponen (kecuali di file logo SVG); pakai token `brand-*` atau warna Tailwind.
- **Warna tema per sekolah** (`School.theme_color`, dipilih di Identitas Sekolah / Daftar Sekolah lewat
  `components/ThemePicker.jsx`): palet siap pakai `[data-theme='...']` di `src/index.css` menimpa `--color-brand-*`,
  `--color-sas-*`, dan aksen (`--color-sas-gold`, `--color-accent`, `--color-accent-light`); `BrandingProvider` memasangnya di `<html>` (`utils/theme.js::applyTheme`, diingat di localStorage).
  Palet baru = blok CSS + `THEMES` + `ThemeColor` di backend (`utils/theme.test.js` menjaga kesamaan & kontras). Mode
  Super Admin selalu hijau. Warna yang berarti benar/lulus/hadir/berhasil memakai `ok-*` (hijau tetap),
  bukan `brand-*`, agar tidak ikut merah di tema marun.
  **Warna sendiri** (`theme_color = "custom"` + `theme_primary`, `theme_accent` hex; aksen kosong = kuning): palet dihitung di
  browser oleh `utils/palette.js::buildPalette` (OKLCH, kontras dijamin untuk warna apa pun, ada test-nya) dan dipasang
  sebagai variabel CSS. `ThemePicker` menawarkan kombinasi dari logo (`utils/logoColors.js` -> `extractColors`);
  `ThemePreview` = Beranda/Login/HP. Selalu baca lewat `themeFields`/`themeProps`/`applyTheme` (`utils/theme.js`).
- **Gaya tampilan per sekolah** (pengaturan `tampilan.gaya`, tab Umum Pengaturan Pembelajaran; bawaan `standar`). `ringan` = menu
  samping putih, bar atas `brand-700`, huruf Segoe UI/Roboto bawaan perangkat, `StatCard` berwarna penuh + "Selengkapnya", banner
  `PageHero` polos, tabel lapang. `hooks/useAppearance.js` (di `DashboardLayout`) memasang `<html data-style="ringan">`; variabel
  huruf/sudut di `index.css`, sisanya varian Tailwind `ringan:` di komponen bersama. Halaman cetak & login selalu standar. Komponen
  berlatar warna yang baru: pastikan terbaca juga di gaya ringan.
- **Huruf tampilan per sekolah** (pengaturan `tampilan.huruf`, tab Umum; bawaan `bawaan` = ikut gaya). Daftar pilihan:
  `backend/apps/common/appearance.py` = `frontend/src/utils/fonts.js` (WAJIB sama, ada test), berkasnya dimuat hanya saat dipakai
  (`utils/loadFont.js`). Segoe UI milik Windows, tidak boleh dibundel: perangkat lain memakai Open Sans. Mode Super Admin tidak
  punya pengaturan sekolah: gaya & hurufnya `SiteSettings.style`/`font` (Identitas Aplikasi), dikirim lewat `/effective/`.
- Kartu/panel: `rounded-xl bg-white shadow-sm ring-1 ring-slate-200`. Tombol & input: `rounded-lg`.
- Font bawaan: Plus Jakarta Sans (dibundel lewat `@fontsource-variable`, tidak bergantung internet).
- Ikon hanya dari `lucide-react`, selalu dengan `aria-hidden="true"` jika ada teks di sebelahnya.
  Ilustrasi = ikon lucide berukuran besar di dalam kotak berwarna muda (lihat `ActionCard`).

### Tata letak (`layouts/DashboardLayout.jsx`)
- Header putih: logo + nama sekolah (tebal) + slogan; kanan: lonceng pemberitahuan, pilihan
  bahasa, menu avatar (Profil, Ganti Password, Keluar).
- Menu per peran **hanya** diatur di `layouts/navigation.js`: `{ home, groups: [{ id, label, info, icon, color, items }], account }`.
  Halaman baru = item (dengan `info`) di KELOMPOK yang sesuai kegiatannya; jangan membuat bagian "Lainnya". Menu yang sama
  dipakai sidebar, "Cari menu", penunjuk halaman di bar atas, dan "Mau ke mana?" di Beranda (`components/home/MenuExplorer.jsx`).
  Warna kelompok `utils/menuColors.js`, fungsi murni `utils/menu.js`. Kelompok yang semua itemnya tersembunyi ikut hilang.
- **Semua peran** (Super Admin, admin, guru, siswa) memakai `layouts/SidebarLayout.jsx` lewat `DashboardLayout.jsx`:
  sidebar hijau tua `bg-brand-900` di kiri (logo + nama, Cari menu, Beranda, kelompok menu yang bisa dilipat, Profil & Keluar
  di bawah; item aktif kuning `bg-sas-gold`; terbuka hanya kelompok halaman aktif, menu ≤ 12 item terbuka semua), bar atas putih (Ganti Sekolah, lonceng, pilihan bahasa, menu akun). Di < `lg`
  sidebar jadi laci hamburger. Beranda yayasan bergaya panel admin: judul "Dashboard" + tombol
  "Tambah Sekolah" (`/admin/sekolah?baru=1`), kartu angka putih (`NumberCard`), daftar sekolah.
- Menu **Panduan** (`/admin|guru|siswa/panduan`, `pages/guide/`, buku per peran di `guides.js`): rak buku digital `/buku-panduan/:id`
  (`BookReader`: isi dibagi menjadi halaman oleh kolom CSS, dua halaman ≥ 900px, balik halaman 3D, cari, daftar isi; fungsi
  murni `utils/digitalBook.js`) + PDF di `frontend/public/panduan/`. Sumber keduanya `docs/panduan/*.md` -> `buat-pdf.mjs`
  (JSON buku + PDF). Nama tombol/menu berubah = perbarui panduannya.
- Setiap halaman di `routes/AppRoutes.jsx` dimuat dengan `lazy()` (code splitting) kecuali halaman login.
- Lonceng pemberitahuan memakai data asli dari `/api/dashboard/` (bukan angka buatan).
- Grafik: komponen sendiri tanpa pustaka (`components/charts/`: `ChartCard` + tombol Tabel, `ColumnChart`
  batang tegak per minggu dengan bacaan saat hover/fokus, `BarList` batang mendatar per kelas), satu seri warna
  `brand-600`; fungsi murni di `utils/statistics.js`. Dipakai halaman `/admin/statistik` (`StatisticsPage`).

### Fitur yang belum ada
- Saat ini semua menu & tombol Beranda sudah aktif. Untuk fitur baru yang belum selesai, jangan
  membuat tombol/tautan ke halaman yang belum ada. Beri `soon: true` (menu, kartu Beranda)
  atau pakai `SoonBadge` / `DropdownItem soon` → tampil nonaktif dengan label "Segera" dan tooltip
  "Segera hadir".
- Saat fitur selesai: hapus `soon`, isi `to`, dan pastikan route-nya ada di `routes/AppRoutes.jsx`.

### Beranda (`/admin`, `/guru`, `/siswa`)
- Banner sapaan (`PageHero` di `components/home/HomeTop.jsx`): "Halo, [nama depan]! 👋", sapaan
  sesuai jam (`utils/greeting.js`) + "Apa langkah pertama Anda hari ini?", tanggal, nama sekolah, dan
  info per peran (`stats`). Lalu "Mau ke mana?" (kelompok menu), siswa: "Belajar interaktif" (`MediaSpotlight`; semua media di
  `/siswa/media`, `StudentMediaPage` + `MediaCard`, `utils/mediaCards.js`), guru & admin: "Aksi cepat" = grid 2×2 kartu (`components/home/ActionCard.jsx`: kotak judul
  berwarna lembut + ikon besar di pojok), panel tab `HomePanel` (guru & siswa: Jadwal Hari Ini dari `/api/timetable/` lewat
  `utils/timetable.js::todayLessons`; lalu Papan Pengumuman, Tugas Hari Ini,
  Tugas Mendatang — data dari API), lalu bagian "Ringkasan" (`StatCard` berikon, `Panel`).
- **Dua gaya Beranda per sekolah** (pengaturan `tampilan.beranda`, tab Umum Pengaturan Pembelajaran; bawaan `klasik` = uraian di
  atas). `interaktif` (dibuat untuk SMK Insan Terpadu): `components/home/HomeSwitch.jsx` memilih halaman klasik atau
  `pages/home/live/{Admin,Teacher,Student}Live.jsx`; komponen di `components/home/live/`, data `hooks/useLiveHome.js` =
  `/api/dashboard/` + `/api/dashboard/live/` (`apps/dashboard/live.py`, baca saja, disegarkan berkala), fungsi murni
  `utils/liveHome.js`. Isi: `LiveHero` (satu langkah terpenting + kartu keadaan sekarang), `NowCard` (hitung mundur
  pelajaran memakai jam server WIB), `WeekAgenda` (7 hari bisa diklik), `MissionList` (siswa, dari tugas/asesmen/materi
  asli), `ClassBoard` (admin, penggeser jam), `SetupGuide` (admin, langkah menyiapkan sekolah baru sampai jadwal diimpor). Dua gaya memakai `pages/home/cards.js` & `attention.js` yang sama. Super
  Admin di mode Super Admin tidak terpengaruh.
- Halaman login: dua kolom di layar lebar (panel hijau identitas sekolah + keunggulan aplikasi,
  lalu kartu formulir dengan ikon & tombol tampilkan password); di HP hanya pita logo + formulir.
- Kartu Beranda admin berisi data asli di kotak judulnya (`key` kartu -> `pages/admin/AdminCardContent.jsx`, lewat
  prop `cardContent` di `HomeTop`): jumlah siswa/guru, kelas/mapel/pengampu (+ peringatan), grafik mini pengumpulan
  8 minggu + kehadiran (`trends` di `/api/dashboard/`), pengumuman sekolah terbaru (`school_announcements`).
- Isi kartu per peran di `pages/home/cards.js`: setiap kartu tepat 2 tombol; setiap tombol punya
  ikon, teks, dan `info` (tooltip penjelasan). Warna tombol: `orange`, `green`, `slate`, `blue`.
- Tombol Beranda boleh membuka aksi di halaman tujuan lewat parameter sekali-pakai
  (`?baru=1`, `?impor=1`, `?filter=...`, `?status=...`) yang dibaca dengan `hooks/useQueryFlag.js`.

### Halaman kelas (Kelas Saya guru, Mapel Saya siswa, detail kelas admin)
- Daftar kelas memakai `components/ClassCard.jsx` (kotak judul berwarna lembut sesuai mapel +
  garis hiasan `STRIPES`, ikon mapel, info "N Siswa • Tahun Ajaran"). Guru: tab per tahun ajaran
  (terbaru = "Kelas Aktif").
- Halaman isi kelas diawali `components/ClassHero.jsx` (tombol kembali + remah roti, judul besar,
  baris info mapel • tahun ajaran • guru dengan `Avatar` inisial). Tab pertama "Ringkasan"
  (`components/ClassOverview.jsx`): kartu aksi cepat (`QuickAction`), panel Pembelajaran (langkah
  "Rencanakan Pembelajaran" jika kosong), Daftar Tugas, Daftar Siswa / Guru Pengampu.
- Ikon & warna mapel: `utils/subjectStyles.js` + `components/SubjectIcon.jsx` (dipakai juga di
  halaman materi). Tab (`hooks/useTabs.jsx`) bergaris bawah tebal hijau; `useTabs` mengembalikan
  `[tab, bar, selectTab]`.

### Halaman daftar bergaya "Materi" (materi, tugas, asesmen, nilai, obrolan)
- Banner hijau `components/PageHero.jsx` (judul, deskripsi, pencarian opsional, `stats` dari data
  asli, `actions` dengan `HeroButton`; hiasan = ikon lucide per halaman). Panel penyaring di
  `components/ExplorePanels.jsx` (`SubjectPanel` kuning, `OptionPanel` biru muda, `FilterChips`).
- Tugas & asesmen memakai `components/ListExplorer.jsx`: data dimuat sekali (`ALL`) lalu disaring di
  browser dengan `utils/listFilters.js` (`filterList`, `countStatuses`, `countByAssignment`,
  `filterChips`, `EMPTY_FILTERS`). Status tiap halaman = daftar `{ id, title, description, icon,
  tile, match }`; id status harus sama dengan penanda dari Beranda (`?filter=`, `?status=`).
- Kartu: `TaskList` & `AssessmentCard` (kotak ikon berwarna sesuai keadaan, `ProgressBar`
  pengumpulan untuk guru, tombol Kerjakan/Lanjutkan/Lihat Hasil untuk siswa).
- Halaman admin (Pengguna, Ruang Kelas, Mata Pelajaran, Pengampu) memakai pola yang sama:
  `PageHero` (tombol Tambah + Impor Excel), panel penyaring, lalu kartu `components/AdminCard.jsx`
  dalam `CardGrid` (bukan tabel). Halaman yang punya panel penyaring (Pengguna, Ruang Kelas, Pengampu) memakai
  `components/SplitExplorer.jsx`: panel di kolom kiri (menempel saat digulir), hasil di kanan; klik panel
  memanggil `revealResults()` (`utils/results.js`) agar hasil terlihat di HP. `CardGrid` memakai container
  query (`@container`), jadi jumlah kolomnya mengikuti lebar tempatnya. Kelas, mapel, pengampu dimuat `ALL` dan disaring di browser
  (`utils/adminFilters.js`); Pengguna tetap dicari & dipaginasi di server karena jumlahnya bisa
  ribuan (angka per peran diambil dengan `page_size: 1`).

### Materi Pembelajaran (`/guru/materi`, `/siswa/materi`)
- `components/MaterialExplorer.jsx`: banner hijau dengan kotak pencarian + tombol Cari (hiasan =
  ikon lucide dalam kotak berwarna, bukan ilustrasi dari produk lain), panel kuning "Pilihan Mata
  Pelajaran" (kartu mapel 2 kolom, ikon besar mengintip dari tepi kanan, maks. 4 + "Lihat Semua"),
  dan panel biru muda "Eksplorasi Tipe Materi" (PDF/Video/Link). Kartu = tombol penyaring.
- Materi dimuat sekali (`ALL`) lalu disaring di browser dengan `utils/materialFilters.js`
  (`filterMaterials`, `countBy`, `subjectIconKey` — ikon mapel ditebak dari nama mapel).

### Responsif & aksesibilitas
- Grid kartu: 1 kolom di HP, 2 kolom mulai `md`. Tabel lebar dibungkus `overflow-x-auto`.
- Input memakai `text-base` di HP (mencegah zoom otomatis iPhone), `sm:text-sm` di layar besar.
- Tooltip (`components/Tooltip.jsx`) muncul saat hover **dan** fokus, agar bisa dipakai dengan
  keyboard dan ketuk di HP. Menu dropdown (`components/Dropdown.jsx`) tertutup dengan klik di luar
  atau tombol Escape.
- Form yang sering diisi diberi `TemplatePicker` ("Gunakan contoh"); isi contoh ada di
  `utils/formTemplates.js`. Impor massal memakai pola template Excel → Periksa → Impor
  (`ImportExcelModal` untuk data admin, `ImportQuestionsModal` untuk soal).
- Pakai ulang komponen yang ada sebelum membuat yang baru: `PageHeader`, `DataTable`, `FormModal`,
  `DeleteDialog`, `MaterialList`, `TaskList`, `AssignmentSelect`, `StatCard`, `Panel`, `EmptyState`.

## Perintah Pengembangan

Backend (dari folder `backend/`, Windows):
```
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt -r requirements-dev.txt
copy .env.example .env
python manage.py migrate
python manage.py createsuperuser   # atau: python manage.py seed_demo (data contoh)
python manage.py runserver
python manage.py test
```

Frontend (dari folder `frontend/`):
```
npm install
copy .env.example .env
npm run dev
npm run build
npm run lint
npm run format
```

Default: backend di `http://localhost:8000`, frontend di `http://localhost:5173`.

### Fitur tambahan — aturan penting
- **Teks soal kaya (rumus, Arab, gambar):** teks stimulus/pertanyaan/pilihan boleh berisi LaTeX di
  antara `$...$` (dalam kalimat) atau `$$...$$` (baris sendiri); `\$` = dolar biasa, dan `$5 dan $10`
  tidak dianggap rumus. Selalu tampilkan dengan `RichText` / `QuestionBody` / `ChoiceContent`
  (KaTeX, `trust` mati). Teks Arab disimpan APA ADANYA — jangan dinormalisasi (NFC/NFKC) atau
  dirapikan spasinya; hanya karakter kontrol arah tak terlihat (LRM/RLM/isolate/BOM) yang dibuang
  saat impor. Arah teks per soal: `text_direction` auto/rtl/ltr (`dir` di HTML); potongan Arab
  otomatis memakai font Noto Naskh Arabic lebih besar (utility `arabic-text`). Gambar soal
  (`QuestionImage`: stimulus/question/choice) hanya lewat `/api/assessment-images/{id}/` — siswa
  baru bisa melihatnya setelah mulai mengerjakan; tampilkan dengan `AuthImage`. PNG/JPG/GIF/WEBP
  saja (SVG ditolak), dicek dari isi file. File gambar dihapus lewat sinyal `post_delete`.
  Format tambahan (`utils/richText.js` → `parseBlocks`, `parseEmphasis`): baris kosong = paragraf
  baru; `*miring*`, `**tebal**`; tabel dengan garis tegak `| a | b |` — baris sebelum `|---|` =
  judul (baris pertama merah marun serif, berikutnya sub-judul merah muda), sel `<` = gabung dengan
  sel kiri (colspan), `\|` = garis tegak biasa. Format ini hanya dibaca di frontend; backend
  menyimpan teks apa adanya.
- **Impor soal** (`apps/assessments/question_import.py`): Excel (lembar Soal + Contekan Rumus) atau
  teks tempel dari Word, plus ZIP gambar (nama file dicocokkan tanpa folder & huruf besar). Setiap
  soal divalidasi `QuestionSerializer` (sama dengan form). Semua-atau-tidak-sama-sekali. Kolom Jenis:
  pg / pg kompleks / kategori / esai; Kunci PG kompleks "A, C", kategori "B, S, B" (mengikuti huruf
  awal label); kolom Grup & Label Kategori. Pilihan dua kolom dalam satu baris ("a. x   d. y" / "b. ...   e. ..." / "c. ...", juga a/b + c/d)
  dipisah otomatis oleh `split_columns` (teks tempel & Word) hanya jika hurufnya pasti berurutan; minimal 2 penanda. Semua contoh di template harus lolos impor (ada test).
  **Unggah Word** (`question_word.py`, mode `word`, tab bawaan di `ImportQuestionsModal`): file .docx dibaca
  langsung karena menempel ke kotak teks menghilangkan rumus Equation & gambar. Rumus Word (OMML) -> LaTeX
  lewat `omml.py` (pecahan, akar, pangkat, nary, limit, kurung, matriks -> pmatrix/vmatrix, `{`+eqArr/matriks
  -> cases; hasil wajib bisa dirender KaTeX), gambar sisipan -> gambar soal/stimulus/pilihan tanpa ZIP
  (BMP/TIFF/>2 MB dikonversi Pillow, EMF/WMF ditolak dengan pesan), penomoran otomatis Word dibaca
  (`Numbering`), tabel data -> `| a | b |`, tabel tata letak dibaca per sel, MathType/Equation 3.0 = error.
  Hasilnya diubah ke format teks tempel lalu `parse_text` (aturan sama). Isi di atas baris "MULAI SOAL"
  diabaikan. Template Word (`question_word_template.py`) berisi rumus Word & gambar asli; semua contohnya
  diuji lolos impor (`test_word_import.py`). Template Word juga berisi contoh soal bahasa Arab (paragraf
  kanan-ke-kiri `w:bidi` — wajib SEBELUM `w:spacing` di pPr, kalau tidak Word menolak file; pilihan أ ب ج د, kunci huruf
  Arab, kategori berlabel Arab). Kunci boleh dipisah koma/titik koma Arab (، ؛).
  **Template Bahasa Arab** (`?jenis=arab`, `build_arabic_word_template`, tombol "Template Bahasa Arab"): gaya lembar
  soal Arab — judul bagian Arab + terjemahan bergaya Heading (paragraf Heading/Title/Judul TIDAK diimpor,
  `question_word.is_heading`), nomor ١ ٢ ٣, soal bergambar = tabel tata letak tanpa garis (gambar di sel sendiri pada
  baris yang berisi soal = gambar soal, `row_question_images`), pilihan 2 kolom = tabel kecil `bidiVisual`.
- **Data demo:** `seed_demo` membuat 3 sekolah (SMKS lengkap; MTs & MI ringkas, `OTHER_SCHOOLS`), akun
  Admin Yayasan `yayasan`, guru `bu.siti` di SMKS & MTs, dan NIS yang sama di sekolah berbeda. Juga ujian contoh "Simulasi TKA" (isi di
  `apps/common/management/commands/_demo_exam.py`) berisi semua bentuk soal.
- **Tahun ajaran baru / kenaikan kelas** (`apps/academics/promotion.py`, halaman `/admin/tahun-ajaran`):
  tahun ajaran aktif = tahun ajaran TERBARU yang punya kelas (tidak ada pengaturan terpisah). Proses
  membuat kelas di tahun baru (nama diganti tingkatnya: "X RPL 1" -> "XI RPL 1"), memindahkan siswa,
  XII lulus (dinonaktifkan/dibiarkan aktif tanpa kelas), siswa `hold_back` tinggal kelas (kelas
  bernama sama), kelas X dibuat ulang kosong, pengampu disalin dari kelas bernama sama tahun lalu,
  wali kelas ikut siswanya. Data lama TIDAK dihapus; kelas yang sudah ada dipakai ulang (aman diulang).
- **Impor data admin** (`apps/academics/imports.py`): mapel, kelas, pengampu — helper bersama di
  `apps/common/excel.py` (`Column`, `build_template`, `read_rows`, `import_response`).
- Editor rumus visual MathLive dimuat lazy (`MathFieldDialog`); font-nya dari `mathlive/fonts.css`
  (`fontsDirectory = null`), jadi tetap jalan tanpa internet.
- **Pengumuman:** `teaching_assignment` kosong = seluruh sekolah (hanya admin); guru wajib memilih
  kelas-mapel miliknya. Ubah/hapus: penulis atau admin.
  **Pop-up siswa** (`show_popup` bawaan nyala, `level` info/important/warning, `popup_until` opsional; pengumuman lama
  dimigrasi mati): `components/AnnouncementPopup.jsx` di `DashboardLayout`, khusus siswa, satu per satu, hanya tertutup
  lewat "Saya mengerti" (`AnnouncementRead`, sekali per siswa; "masuk sebagai" tidak dicatat). Tidak tampil di halaman
  mengerjakan asesmen (`utils/announcements.js::isExamPath`). Penulis/admin melihat `read_count` di kartunya.
- **Laporan nilai kelas** (`apps/tasks/reports.py`): dibangun dari `build_gradebook`, jadi rata-ratanya
  sama dengan rekap guru. Akses: admin dan wali kelas (hanya kelasnya).
- **Rekap asesmen** (`apps/assessments/recap.py`, `recap_views.py`; tab "Nilai Asesmen" & "Asesmen Semua Kelas" di
  `pages/ReportPage.jsx` -> `pages/AssessmentRecap.jsx`): baca saja, asesmen TERBIT. Per kelas = siswa x asesmen (per mapel)
  + rata-rata per mapel; nilai sel = `final_result` (sama dengan layar guru), rata-rata hanya dari nilai yang ada. Lulus remedial
  tetap dicatat = KKM, tetapi sel menampilkan nilai asli remedial terakhir: "35 (R: 80)" (`remedial_score`, `recap.remedial_text`,
  `utils/assessmentRecap.js::recapCellText`; Excel per kelas berisi teks itu, Excel lintas kelas punya kolom Nilai Remedial). Akses
  sama dengan Laporan Nilai (admin, wali kelas untuk kelasnya). "Asesmen Semua Kelas" (admin): asesmen kembar = mapel +
  judul (huruf besar/spasi diabaikan) + tahun ajaran sama, mis. hasil Salin ke Kelas Lain. Laporan Nilai tugas & syarat
  kartu ujian `min_average` TIDAK memakai nilai asesmen (menunggu Tahap 7).
- **Sesi mengajar:** mode `offline` (ruang) atau `online` (wajib link). Guru pengampu yang mengatur.
- **Presensi** (`apps/attendance`): satu `Attendance` = satu siswa di satu sesi mengajar (status H/S/I/A,
  unik per sesi-siswa, PROTECT — sesi berisi presensi tidak bisa dihapus). Diisi guru pengampu (atau
  admin) lewat `/api/sessions/{id}/attendance/`, hanya setelah sesi dimulai dan hanya untuk siswa kelas
  itu. Rekap & rumus di `services.py` (dipakai juga syarat kartu ujian): persentase = Hadir / pertemuan
  yang SUDAH dicatat (`count_excused` = Sakit & Izin dihitung hadir). Rekap per kelas-mapel: guru
  pengampu, wali kelas, admin; per kelas (semua mapel): wali kelas & admin; siswa: miliknya sendiri.
  Frontend: tab "Presensi" di kelas guru (tombol "Pertemuan Hari Ini" membuat sesi lalu membuka lembar
  presensi), `AttendanceSheetModal`, `AttendanceSummaryTable`, `/admin/presensi`, `/guru/presensi`,
  `/siswa/presensi`.
- **Status pembayaran** (`apps/payments`): `PaymentStatus` per siswa per tahun ajaran = `paid_months`, lunas sampai
  BULAN ke-N (0–12, 1 = Juli; tanpa catatan = 0). Periode tagihan per sekolah = pengaturan `pembayaran.periode`
  (bulanan/triwulan/caturwulan/semester/tahunan, bawaan triwulan) hanya mengatur pilihan & namanya, jadi boleh diganti tanpa
  mengubah catatan (nama: `periods.py` = `utils/payments.js`, WAJIB sama). Sengaja sederhana, bukan sistem keuangan. Khusus admin:
  halaman `/admin/pembayaran` (ubah per baris, simpan sekaligus) + impor Excel (dicocokkan lewat NIS; judul kolom & pilihan
  mengikuti periode). `services.paid_months()` dipakai syarat kartu ujian.
- **Acara ujian & kartu ujian** (`apps/exams`): `ExamEvent` milik sekolah (tahun ajaran, `grades` kosong =
  semua tingkat, tanggal ujian, periode hitung opsional, penanda tangan & catatan kartu). Batas syarat yang
  kosong = tidak dipakai: `min_attendance` (+ `count_excused`), `min_task_rate` (tugas terbit yang tenggatnya
  sudah lewat dalam periode), `min_average` (rata-rata laporan nilai kelas, tidak dibatasi periode),
  `min_paid_months` (bulan), `require_homeroom_check`. Data yang belum ada (None) = lolos. `ExamParticipant`
  (per siswa, hanya dibuat jika ada isian): centang wali kelas, pengecualian (KHUSUS admin, alasan wajib),
  ruang (admin). Layak = semua syarat lolos ATAU dikecualikan. Nomor peserta = `<id acara 3 digit>-<NIS>`.
  Aturan di `services.py` (`check_requirements` murni). Akses kelas: admin semua kelas acara, guru hanya
  kelas yang ia walikan. Frontend: `pages/ExamsPage.jsx` (`/admin/ujian`, `/guru/ujian`),
  `pages/ExamEventPage.jsx` (tabel kelayakan per kelas, simpan sekaligus), form `ExamEventFormModal`,
  fungsi murni `utils/exams.js`.
  **Syarat tambahan dinamis** (`ExamRequirement` + `ExamRequirementResult`, `test_requirements.py`): admin menambah
  syarat sendiri per acara (`ExamRequirementsPanel` di halaman acara): jenis `check` (centang) atau `number` (angka >=
  `minimum`, `unit`), `allow_not_applicable` ("Tidak berlaku", mis. lunas Kos Makan hanya santri Wilayah Pusat), pemeriksa
  `checker` admin / homeroom (wali kelas siswa itu) / users (`checkers` = guru sekolah itu; boleh membuka SEMUA kelas
  acara, hanya mengisi syaratnya). Tanpa isian = BELUM memenuhi (beda dengan syarat otomatis); isian dikosongkan = baris
  dihapus. Aturan lolos `services.requirement_check` = `utils/exams.js::mergeRequirementCheck`. Eligibility mengirim
  `editable_requirements` + `can_homeroom`; PUT records boleh berisi `requirements: [{requirement, checked, value,
  not_applicable}]` (dicek `services.can_check`). Jenis terkunci setelah ada isian. Menu guru: "Syarat & Kartu Ujian".
  **Isi lewat Excel** (`excel.py`, `test_excel.py`; tombol "Isi Syarat lewat Excel" -> `ImportExcelModal kind="exam-events/<id>"`):
  template per pengguna = siswa kelas yang boleh ia buka + HANYA kolom syarat miliknya (+ Persetujuan Wali Kelas), terisi
  data saat ini (dropdown Sudah/Belum/Tidak berlaku, angka; sel abu-abu = bukan tugasnya). Impor: dicocokkan kolom ID
  (cadangan NIS), sel kosong = tidak diubah, semua kolom syarat acara dikenali (isian di kolom bukan tugasnya = error),
  hanya baris berubah yang ditampilkan, disimpan lewat `save_participants` (semua atau tidak sama sekali).
  Cetak kartu: `/cetak/kartu-ujian/:id?kelas=` (`ExamCardsPrintPage`, DI LUAR
  `DashboardLayout` agar header/menu tidak ikut tercetak; 8 kartu per A4, `@page` di `index.css`).
  **Token kartu:** `ExamParticipant.token` (6 karakter tanpa 0/O/1/I, unik per acara) dibuat saat endpoint
  `cards` pertama kali dibuka untuk siswa yang layak, lalu tetap; admin bisa membuat ulang (`reset-token`,
  kartu lama tidak berlaku). `Assessment.exam_event` (opsional, PROTECT, dipilih guru di form asesmen;
  harus acara yang mencakup kelasnya): siswa hanya bisa MULAI jika masih layak dan token cocok
  (`exams.services.verify_card`, huruf kecil/spasi diabaikan); melanjutkan pengerjaan tidak perlu token.
- **Ruang obrolan:** hanya antar pengguna yang satu sekolah. Aturan di `apps/chat/rules.py` (`can_chat` & `contacts_for` harus selalu
  sejalan — ada test yang memeriksa semua pasangan). Siswa–siswa tidak boleh. Pesan baru dicek
  berkala (polling 4 detik saat percakapan terbuka), bukan WebSocket. Pemberitahuan pesan baru:
  `hooks/useChatNotifications.js` (tiap 15 detik cek `unread-count`; daftar percakapan diambil hanya
  jika jumlahnya berubah) -> badge menu, isi lonceng, dan pemberitahuan melayang `ChatToasts`
  (bukan di halaman Ruang Obrolan). Tautan `/obrolan?c=<id>` membuka percakapan itu.
  Kirim pesan dibatasi 30/menit.
  **Tampilan bergaya WA** (`components/chat/`, fungsi murni `utils/chatFormat.js`; di HP isi obrolan menutupi seluruh layar):
  percakapan terbuka memanggil `.../sync/` tiap 3 detik (pesan baru, `read_up_to` = centang dibaca, id pesan dihapus, status
  lawan bicara). `after` = id terakhir dari SERVER, bukan pesan yang baru dikirim (pesan lawan bicara bisa terlewat). Online /
  terakhir dilihat / mengetik = `ChatPresence` (`presence.py`, ditulis maks. semenit sekali; "masuk sebagai" tidak dicatat).
  Balas = `Message.reply_to` (percakapan yang sama). Hapus = `deleted_at`, hanya pengirim, maks. 24 jam: isi disembunyikan dari
  API tetapi tetap ada di admin Django untuk pemeriksaan sekolah.
  **Lampiran** (`attachments.py`, satu file per pesan: `attachment_kind` image/document/audio; frontend `Attachment.jsx`,
  `useVoiceRecorder`, `preparePhoto`, batas di `utils/chatFiles.js` WAJIB sama): foto dikompres (HP lalu server WEBP 1600 px),
  dokumen <= 10 MB, suara <= 3 menit, 100 MB per orang per hari. File > `CHAT_FILE_DAYS` (180) hari dihapus bertahap setiap ada
  unggahan baru (tanpa cron; pesannya tetap, `expired`).
  **Grup kelas** (`groups.py`): `Conversation.classroom` terisi (user_a/user_b kosong), dibuat otomatis saat daftar dibuka. Anggota
  DIHITUNG (siswa kelas, guru pengajar, wali kelas; guru hanya tahun ajaran terbaru; admin bukan anggota), mengirim hanya guru &
  wali kelas. Dibaca = `GroupRead.last_read_id` per anggota, bukan `Message.read_at`; dua centang = semua siswa sudah membaca.
  Dimatikan per sekolah: pengaturan `obrolan.grup_kelas` (tab Umum, bawaan nyala). Pengirim diperiksa lewat `is_sender`.
  Sumber `<audio>` dipasang langsung, bukan lewat atribut React.
- **Lembar asesmen:** soal terkunci setelah ada `Attempt`; kunci jawaban (`correct_choice`,
  `correct_choices`) hanya lewat `QuestionSerializer` (guru) — siswa memakai
  `StudentQuestionSerializer` dan `answer_sheet` membuka kunci hanya setelah tenggat jika
  `show_answers` (`key_revealed`). Tenggat ini = `services.review_opens_at` (tenggat terakhir asesmen
  ini DAN kembarannya yang terbit: mapel + judul + tahun ajaran sama). Sebelum itu siswa hanya menerima
  nilai total: `questions` kosong + `review_hidden` (soal, jawaban sendiri, poin per soal tidak dikirim,
  agar tidak difoto & dibagikan ke kelas/sesi berikutnya), kecuali pengaturan `ujian.rincian_hasil` = "langsung". Batas waktu = mulai + durasi (maks. tenggat); lewat batas tetap
  disimpan tapi `is_late`. Esai kosong = 0, esai berisi dinilai guru; `Attempt.score` terisi setelah
  semua jawaban dinilai.
- **Salin asesmen ke kelas lain** (`apps/assessments/sharing.py`, `pages/guru/CopyAssessmentModal.jsx`, tombol di
  halaman detail asesmen): untuk mapel lintas jurusan (mis. Bahasa Indonesia). Tujuan = `materials.sharing.copy_targets`
  (mapel sama, kelas lain, boleh kelas guru lain), banyak kelas sekaligus. Tiap kelas mendapat salinan SENDIRI (bukan
  asesmen bersama): pengaturan + soal + kunci + gambar/video (file baru), DRAF, tanpa pengerjaan. `due_at` kosong =
  tenggat asal (wajib diisi jika sudah lewat), tenggat remedial ikut bergeser. `exam_event` ikut hanya jika acara
  mencakup kelas tujuan (`event_covers`, dipakai juga serializer). Semua atau tidak sama sekali.
- **Acak soal & pilihan** (`apps/assessments/shuffle.py`, `Assessment.shuffle_questions` / `shuffle_choices`, untuk CBT di lab):
  hanya URUTAN TAMPIL yang diacak, seed = id Attempt (tetap saat refresh/pindah perangkat, beda antar siswa & remedial).
  `start` mengirim soal teracak (blok grup stimulus tidak dipisah) + `choice_order` per soal PG/PG kompleks (nomor
  pilihan asli per posisi tampil). Frontend `utils/exam.js::displayChoices`: huruf = posisi tampil, jawaban & pintasan
  A-E tetap nomor ASLI, jadi penilaian, kunci, `answer_sheet`, rekap tidak berubah (tampilan hasil memakai urutan asli).
- **Panel pengawas** (`apps/assessments/proctoring.py`, tab "Pengawasan" di halaman asesmen guru -> `pages/guru/ProctorTab.jsx`,
  fungsi murni `utils/proctoring.js`): guru tim & admin melihat tiap siswa (belum mulai / mengerjakan / tidak terhubung /
  waktu habis / selesai, jumlah dijawab & ragu-ragu, sisa waktu, keluar halaman), dibaca ulang tiap 10 detik.
  `Attempt.last_seen_at` diisi saat simpan draf; halaman ujian menyimpan draf minimal tiap 30 detik (heartbeat), "terhubung" =
  ≤75 detik. Tindakan (`ProctorAction`, catatan baca saja di admin Django): **tambah waktu** (`Attempt.extra_minutes`, ditambahkan
  ke `deadline`, boleh melewati tenggat; jika sudah habis dihitung dari sekarang; respons draf mengirim `deadline` baru ke
  siswa), **buka kembali** (jawaban akhir -> draf, nilai & `violation_count` dinolkan, catatan keluar halaman tetap; sisa waktu
  minimal N menit), **ulang dari awal** (pengerjaan dihapus; ditolak jika tenggat utama lewat; halaman siswa menerima 404 lalu
  kembali ke layar mulai).
  **Kunci satu perangkat** (`Assessment.lock_device`, centang di form): browser siswa mengirim `device` (kode acak di
  localStorage, `utils/device.js`) di start/draft/submit/violation/checkpoint (my-attempt: `?device=`). `services.check_device`:
  perangkat pertama mengikat `Attempt.device_id` (update bersyarat agar dua perangkat tidak sama-sama lolos), perangkat lain
  -> 409 `OtherDevice` + `other_device_at` (lencana merah di panel); pengerjaan yang sudah dikumpulkan bebas dilihat.
  Pengawas: tindakan `unlock` "Pindah perangkat" (kosongkan `device_id`, perangkat berikutnya memegang); buka kembali juga
  mengosongkannya. Halaman ujian yang menerima 409 menampilkan layar "Ujian Dibuka di Perangkat Lain" + Coba Lagi.
  **Guru pengawas dinamis** (`Assessment.proctors`, M2M, dipilih guru tim di form asesmen dari `GET .../proctor-options/` =
  guru aktif sekolah itu): `proctoring.proctorable` = asesmen tim + yang menunjuk guru itu (admin: semua). Hanya action
  `monitor`/`proctor` memakai queryset ini (`get_queryset`), jadi pengawas tidak bisa membuka detail/soal/hasil/mengubah
  asesmen. Menu "Pengawasan Ujian" guru & admin (`/guru|admin/pengawasan[/:id]`, `pages/ProctoringPage.jsx`): daftar
  `GET /api/assessments/proctoring/` (terbit, tenggat ≥ 3 hari lalu; satu baris per waktu ujian: `phase` main / remedial
  berjadwal, + `opens_at`, `grade`; penyaring hari/sesi/tingkat/mapel/status/cari di `utils/proctoringList.js`) lalu `ProctorTab withHeader` (info dari `monitor.assessment`).
  `proctors` tidak dikirim ke siswa dan tidak ikut Salin ke Kelas Lain.
- **Jam dibuka asesmen** (`Assessment.opens_at`, kosong = langsung bisa dikerjakan saat terbit): siswa baru bisa MULAI
  sejak waktu itu (`services.start_attempt`; remedial/lanjut tidak terpengaruh), `is_open` dihitung server. Diisi guru di
  form asesmen, atau panitia (admin) sekaligus banyak lewat `/admin/jadwal-ujian` (`pages/admin/ExamSchedulePage.jsx`,
  fungsi murni `utils/examSchedule.js`) -> `POST /api/assessments/schedule/` (`services.apply_schedule`, semua atau tidak
  sama sekali). Salin ke Kelas Lain menggeser jam buka sejauh tenggat. Aturan sekolah (tab "Jadwal Ujian" Pengaturan
  Pembelajaran, boleh per kategori/mapel/kelas): `ujian.wajib_jadwal` (tidak bisa terbit tanpa jam dibuka) dan
  `ujian.satu_hari` (tenggat = hari yang sama dengan jam dibuka), `ujian.diujikan` (bawaan nyala; dimatikan per mapel mis. BK =
  mapel itu tidak dihitung di Rekap Soal Guru, Rekap Peserta Ujian, Kesiapan Ujian; `exam_recap.examined`), diperiksa `services.schedule_errors` (form, tombol
  Terbitkan, dan Jadwal Ujian). Halaman Jadwal Ujian (`components/examSchedule/`,
  fungsi murni `utils/examCalendar.js`, semua jam WIB): tab Kalender (`CalendarView`: kartu per ujian = mapel + judul + jam sama,
  diseret ke hari lain / ditekan; tampilan "Per kelas" = `DayTimeline`), Daftar (`ListView`, bilah tindakan untuk yang
  dicentang), Kesiapan, Aturan & Panitia. SEMUA ubah jadwal lewat `ScheduleModal` (hari, sesi, durasi, atau mode bebas;
  bentrok kelas hanya peringatan); menyeret hanya membuka dialog. "Urungkan" (`undoRequests`) menarik dulu yang baru
  terbit, baru mengembalikan jadwal. `NextSteps` = yang perlu dikerjakan (`STATUS_TESTS`). `ujian.penerbit` (guru / panitia): "panitia" = guru hanya menyiapkan DRAF
  (serializer menolak guru mengubah `is_published`, field `publish_by_teacher`), admin menerbitkan/menarik sekaligus
  lewat Jadwal Ujian -> `POST /api/assessments/publish/` (`services.set_published`, cek soal/kunci + jadwal, semua atau
  tidak sama sekali). Menjadwalkan lewat Jadwal Ujian mengisi `Assessment.scheduled_by` (migrasi 0013): bagi guru
  SELURUH info asesmen terkunci (`check_committee_lock`, form `FormModal readOnly`, hapus 403; soal tetap bisa
  diubah) sampai panitia menekan "Serahkan jadwal ke guru" (`schedule` dengan `release: true`).
  Impor Excel (`schedule_excel.py`, tombol "Impor Excel" -> `ImportExcelModal kind="assessments/schedule"`): template =
  semua asesmen sekolah + isian sekarang (dropdown): jadwal (Tanggal Ujian/Jam Mulai/Jam Selesai bersamaan, Durasi,
  Terbitkan) dan SEMUA isian Info Asesmen (judul, petunjuk, KKM, remedial + tenggatnya, kunci, kumpul otomatis, layar
  penuh, acak, kunci perangkat, kartu ujian, Pengawas 1-4 = dropdown guru). Dicocokkan lewat ID, sel kosong = tidak diubah,
  hanya baris berubah ditampilkan; tiap baris divalidasi `AssessmentSerializer` (aturan = form), semua atau tidak sama
  sekali, baris yang diubah (selain hanya terbit) mengisi `scheduled_by`. Tambah field Info Asesmen = tambah kolomnya juga.
  Pengaturan sekaligus di halaman (`ExamSettingsPanel`, `POST /api/assessments/bulk-settings/` `{assessments, settings}`,
  `bulk_settings.py`): KKM, remedial + tenggat, kunci, kumpul otomatis, layar penuh, acak, kunci perangkat, kartu ujian,
  pengawas (`components/ProctorPicker.jsx`, dipakai juga form); "tidak diubah" = tidak dikirim, divalidasi
  `AssessmentSerializer`, semua atau tidak sama sekali, mengisi `scheduled_by`. Kolom tabel "Pengaturan" = `settingsSummary`.
- **Panitia ujian** (`apps/exams/committee.py`, model `ExamCommittee` school+user+note): admin & Super Admin SELALU panitia;
  guru hanya jika dipilih admin (panel "Panitia Ujian" di Jadwal Ujian, `ExamCommitteePanel`, `/api/exam-committee/`).
  Izin `IsExamCommittee` dipakai endpoint panitia (schedule, publish, bulk-settings, schedule import/template,
  question-collection, participation); panitia bekerja atas SEMUA asesmen sekolah (`views.school_assessments`; daftar
  Jadwal Ujian memakai `?committee=1`), `acts_as_teacher(request)` = guru BUKAN panitia (kena kunci jadwal panitia &
  larangan terbit), `proctoring.proctorable` = semua asesmen untuk panitia. Menu guru panitia (`access: 'committee'`,
  izin dari `/api/exam-committee/access/` di `DashboardLayout`): `/guru/jadwal-ujian`, `/guru/rekap-soal`,
  `/guru/rekap-peserta-ujian` (halaman sama dengan admin). Kelola daftar panitia: admin saja.
- **Kesiapan Ujian** (`apps/assessments/readiness.py`, `pages/admin/ExamReadinessPanel.jsx` di tab Kesiapan Jadwal Ujian,
  fungsi murni `utils/examReadiness.js`; panitia, baca saja): per kelas-mapel yang ujian pada satu tanggal (dijadwalkan
  panitia untuk tingkatnya, atau punya asesmen hari itu) ditandai `missing` (tak ada yang terbit), `multiple` (>1 terbit),
  `no_questions`, `no_key`, `time` (jam buka beda dengan SESI kelas = jam buka panitia paling sering di kelas itu, min. 80%).
  **Salin ke Kelas Lain** (`sharing.panitia_schedule`): jika kelas-mapel tujuan sudah dijadwalkan panitia (judul sama, atau
  satu jadwal panitia yang belum lewat), salinan memakai jam dibuka/tenggat/durasi panitia itu + `scheduled_by`.
- **Rekap panitia ujian** (`apps/assessments/exam_recap.py`, panitia ujian, baca saja; disaring `?q=` kata judul mis. "SAS" +
  `?year=` tahun ajaran, bawaan terbaru): **Rekap Soal Guru** `/admin/rekap-soal` (`QuestionRecapPage`) = satu baris per
  pengampu, status kelas-mapel ready / no_key (soal tanpa kunci) / empty (asesmen tanpa soal) / missing (belum ada asesmen),
  asesmen tim ikut dihitung untuk semua guru tim; guru "sudah" jika semua kelas-mapelnya ready. **Rekap Peserta Ujian**
  `/admin/rekap-peserta-ujian` (`ExamParticipationPage`) = asesmen TERBIT: siswa aktif kelasnya sudah mengumpulkan / sedang
  (belum dikumpulkan) / belum ikut, tab "Siswa Belum Ikut" per siswa untuk ujian susulan. Penyaring bersama
  `ExamRecapFilters` + `hooks/useRecapQuery.js` (kata judul diingat di localStorage) + `hooks/useRecapFilters.js`
  (centang "Tingkat yang ikut ujian", mis. X & XI saat XII prakerin, diingat; berlaku juga untuk teks WA, PDF `?grades=X,XI`, CSV), fungsi murni `utils/examRecap.js`,
  unduhan CSV dari browser (`utils/csv.js`). **Bagikan ke Grup WA** (`RecapShareModal`): teks WA (`collectionShareText`/
  `participationShareText`, bisa diedit, Salin / `wa.me/?text=` pilih grup) + Unduh PDF = halaman cetak ber-kop
  `/cetak/rekap-ujian?jenis=soal|peserta&q=&year=&grade=&subject=&status=` (`ExamRecapPrintPage`, kop dari Kop Surat Monitoring).
  **Daftar Siswa Remedial** (`exam_recap.remedial_list`, `GET /api/assessments/remedial-list/` `q`, `year`; tombol "Cetak Daftar
  Remedial" di Rekap Peserta Ujian -> `/cetak/daftar-remedial?q=&year=&grades=` = `RemedialListPrintPage`): siswa berstatus
  remedial (di bawah KKM, masih ada kesempatan) per kelas + mapelnya + jadwal remedial terbanyak, satu kelas per halaman,
  nilai disembunyikan bawaan (ditempel di lab), catatan bisa diubah. Fungsi murni `remedialByClass`, `remedialScheduleText`.
- **Bank Soal** (`apps/assessments/question_bank.py`, panitia ujian, baca saja; menu `/admin|guru/bank-soal`
  `QuestionBankPage` -> `/bank-soal/:id` `QuestionBankDetailPage`, cetak `/cetak/bank-soal/:id?tampil=&urut=&kunci=0`
  `QuestionBankPrintPage`, kartu soal `components/questionBank/BankQuestionCard.jsx`, fungsi murni `utils/questionBank.js`):
  soal semua asesmen sekolah per PAKET = mapel + isi soal sama persis (`fingerprint`; salinan antar kelas jadi satu, wakil =
  yang terbit/id terkecil, asesmen tanpa soal dilewati). Analisis butir HANYA dari pengerjaan pertama yang dikumpulkan
  (remedial tidak): kesukaran P = rata-rata poin/poin soal x 100 (sulit/mudah dari `ujian.batas_sulit` 30 /
  `ujian.batas_mudah` 70), daya beda D = P 27% atas - 27% bawah (min. 10 siswa, < `ujian.batas_daya_beda` 20 = perlu
  ditinjau), sebaran pilihan PG + pengecoh terbanyak. Unduh Excel: lembar Soal = format template impor soal (bisa diimpor
  lagi, ada test; gambar & video interaktif tidak ikut) + Analisis + Info. Unduh Word (`question_bank_word.py`, menu `components/questionBank/DownloadMenu.jsx`):
  format template impor Word (nomor, [jenis], A. B., Kunci/Poin/Grup/Label/Arah, gambar disisipkan sebagai PNG, rumus tetap
  $...$) + tabel analisis di atas MULAI SOAL -> bisa diimpor lagi (ada test); `?kunci=0` = versi siswa tanpa kunci (isian =
  titik-titik, jodohkan kiri/kanan terpisah).
  Mutu soal (`item_analysis.py`, fungsi murni + test): reliabilitas Cronbach alpha / KR-20 (+ SEM skala 100, alpha jika soal
  dibuang; baik >= `ujian.batas_reliabilitas` 70), point-biserial terkoreksi `r` (semua siswa lengkap nilainya, min. 10),
  pengecoh per pilihan (pemilih total/kelompok atas/bawah; < `ujian.batas_pengecoh` 5% = tidak berfungsi), temuan otomatis
  (`diagnose`: kunci mungkin salah = pengecoh dipilih kelompok atas lebih banyak dari kunci, daya beda negatif/rendah, banyak
  kosong >= 20%, alpha naik jika dibuang) -> rekomendasi keep/revise/replace (Pakai lagi / Perbaiki / Ganti), kesukaran per
  kelas & rata-rata per kelas (`PackageQuality`). Ikut di Excel (lembar Analisis/Info) dan Word (tabel analisis). Panitia boleh membuka gambar soal semua asesmen
  sekolah (`AssessmentImageView`).
- **Dokumen ujian** (`apps/assessments/exam_documents.py`, halaman `/cetak/dokumen-ujian?tanggal=&q=&jenis=hadir|berita|lab&sesi=`
  = `ExamDocumentsPrintPage`, tombol "Cetak Dokumen Ujian" di panel Kesiapan Ujian; panitia, baca saja; fungsi murni
  `utils/examDocuments.js`): satu halaman per ruang = asesmen kelas-mapel yang dibuka di tanggal itu (terbit; jika belum
  ada yang terbit, draf jadwal panitia), dikelompokkan per sesi. Nomor sesi tetap = urutan jam dibuka di jadwal panitia
  (judul `q`, tahun ajaran sama), jadi 09.15 tetap "Sesi 2" walau hari itu tanpa sesi 08.00. Daftar Hadir (tanda tangan
  zig-zag), Berita Acara (kalimat terbilang, kop Kop Surat, Ketua Panitia opsional), Daftar Siswa per Sesi (ditempel di lab;
  satu lembar per SESI per LAB: tempat tiap kelas (mis. Lab Putra/Putri) diisi di `LabPicker`
  (= isian ruang Daftar Hadir/Berita Acara, localStorage); tempat yang diberi daftar lab & kapasitas ("Lab RPL=15, Lab
  DKV=20") dibagi otomatis `allocateLabs` (kelas ke lab jurusannya dulu, sisa utuh ke lab paling pas / dipecah, kelebihan
  = pakai laptop), siswa per kelas tanpa mapel. Daftar Hadir & Berita Acara juga PER LAB per sesi jika tempat kelas
  diisi (`LabAttendanceSheet`/`LabMinutesSheet`, pengawas lab = gabungan pengawas asesmen di lab itu, pilihan di localStorage
  `lab|tanggal|jam|tempat|lab`, simpan = DITAMBAHKAN ke pengawas tiap asesmen di lab itu); tempat kosong = per kelas-mapel; >24 siswa = 2 kolom, username opsional). Pengawas = `Assessment.proctors`; di lembar bisa diganti guru lain / dikosongkan
  (tulis tangan) / ditambah kolom, pilihan diingat di localStorage per asesmen, dan bisa "Simpan sebagai pengawas di
  sistem" (bulk-settings `proctors`, agar pengganti bisa membuka panel pengawas). Nama ruang/lab per kelas diketik di
  lembar (localStorage). "Isi kehadiran dari data ujian" (sesi yang sudah dimulai): punya pengerjaan = hadir.
  **Susulan & remedial** (`exam_followups.py`, `?type=makeup|remedial`, halaman `?ujian=susulan|remedial`, tombol "Dokumen
  Susulan/Remedial" di Rekap Peserta Ujian; `FollowupPicker.jsx`): hanya siswa yang wajib ikut, satu baris per siswa (kolom
  mapel), lembar per kelas (bawaan, `classSheets`) / digabung / per lab, peserta bisa dicentang. Peserta dihitung dari
  TANGGAL pengerjaan, bukan status sekarang, agar lembar tetap benar bila dicetak ulang. Remedial = pengerjaan utama < KKM pada
  jadwal `remedial_opens_at`..`last_due_at` (tanpa jadwal = peringatan). Susulan = tidak ikut ujian utama yang sudah selesai; jam
  & ruang diketik (localStorage), TIDAK membuka akses ujian (tenggat diperpanjang di Jadwal Ujian, ada peringatan).
- **KKM & remedial** (`apps/assessments/results.py`, fungsi murni `final_result`): `passing_score` (KKM skala
  100, kosong = tanpa status), `remedial_attempts` (0-3), `remedial_due_at` (kosong = tenggat utama), `remedial_opens_at` (hari remedial: kosong = langsung setelah nilai
  keluar; diisi = `start` remedial ditolak sebelum waktu itu, tombol remedial siswa nonaktif lewat
  `utils/assessments.js::remedialWaiting`; ada di form, Pengaturan sekaligus, dan Excel Jadwal Ujian).
  `Attempt.number` 1 = utama, 2 dst. = remedial (unik per asesmen-siswa-nomor; selalu pakai percobaan
  TERBARU). Status: pending (esai belum dinilai) / passed / remedial / failed / graded (tanpa KKM).
  Lulus remedial = nilai akhir KKM (nilai asli tetap terlihat). Remedial dimulai lewat `start` dengan
  `remedial: true` (token kartu diminta lagi jika ada `exam_event`). Kunci jawaban baru dibuka setelah
  `last_due_at` (tenggat remedial). Siswa melihat popup hasil (`pages/siswa/AssessmentResult.jsx`)
  langsung setelah mengumpulkan; tampilan status di `utils/assessments.js::resultDisplay`.
- **Kuis per capaian** (`apps/materials/objective_quiz.py`, `components/ObjectiveQuiz.jsx`): `Material.objective_quizzes`
  = {teks capaian: {spec, content, key}} (dikunci teks capaian agar tidak tertukar saat urutan diubah); soal = sub-soal
  checkpoint video (choice/fill_blank/drag_drop/matching, 1-5 per capaian) sehingga build/clean/grade memakai
  `interactive.py` (`checkpoint_part`). Capaian berkuis TIDAK bisa dicentang sendiri: tercentang di
  `checked_objectives` saat semua soal benar (boleh mengulang; pembahasan hanya setelah lulus). Serializer materi
  mengirim `objective_quiz` (jumlah soal per capaian). Guru pengampu mengatur lewat PUT atau
  `python manage.py load_objective_quiz <id_materi> <file.json> [--dry-run]` (contoh: kuis Flowgorithm, simpan lokal).
  Panel siswa: tombol "Uji (N soal)" / "Lulus"; guru: "Kuis N soal · Coba" (pratinjau, tidak disimpan).
  Guru mengimpor/mengubah lewat Excel (tombol "Kuis Capaian" di `MaterialsManager`, `ObjectiveQuizImportModal`,
  `objective_quiz_excel.py`): template SUDAH berisi kuis yang ada + kunci; kolom No Capaian, Jenis (pg/isian/seret/
  jodohkan), Pertanyaan, Kalimat [[...]], Pilihan A-E, Kunci, Pembahasan; capaian di file diganti, lainnya tetap.
- **Asesmen otomatis** (tombol "Asesmen Otomatis" di `MaterialsManager`, `pages/guru/GenerateAssessmentModal.jsx`):
  sumber utama GRATIS = `Material.concepts` ("istilah = penjelasan" per baris, min. 4, maks. 12, TIDAK dikirim
  ke siswa) -> `apps/assessments/auto_assessment.py::build_questions` (fungsi murni, seed = id materi): jodohkan,
  PG dua arah per konsep, 2 isian, 1 benar/salah; kunci pasti benar. Opsional berbayar: AI dari capaian
  (`ai_generate.py`, Claude API; aktif hanya jika `ANTHROPIC_API_KEY` diisi di `.env`, `AI_MODEL`; hanya judul,
  deskripsi, capaian yang dikirim). Keduanya lewat `create_check_assessment`: setiap soal diperiksa jalur impor
  (`normalize_item` + `QuestionSerializer`, yang gagal dibuang, min. 3 lolos), asesmen DRAF (KKM 75, remedial 2,
  20 menit) langsung jadi `required_assessment` materi; guru memeriksa lalu menerbitkan. Test AI memalsukan
  `ask_claude` / `anthropic.Anthropic` (tanpa biaya & internet).
- **Soal interaktif** (`apps/assessments/interactive.py`, frontend `utils/interactive.js` +
  `components/interactive/`): `fill_blank` (isian, `[[jawaban|alternatif]]`), `drag_drop` (tarik & lepas,
  `[[jawaban]]` + pengecoh teks/gambar), `matching` (pasangan kiri-kanan + pengecoh kanan),
  `interactive_video` (YouTube/file + checkpoint berisi sub-soal PG/isian/tarik/jodoh). Guru mengirim
  `spec`; server membuat `Question.content` (boleh dilihat siswa, id pilihan acak) dan `answer_key`
  (kunci + spec; HANYA di `QuestionSerializer`, siswa tidak pernah menerimanya). Urutan pilihan diacak
  per pengerjaan (seed = id Attempt). Jawaban siswa di `Answer.response` / draft `response`; penilaian
  murni di `grade_*` dengan `Question.scoring_mode` partial/all_or_nothing (soal lama tidak terpengaruh).
  Soal terjawab (`isAnswered`) hanya jika semua celah/pasangan/checkpoint terisi. Hasil: `answer.result`
  (benar/salah per bagian, terlihat setelah dikumpulkan) + `key` (hanya jika kunci dibuka). Video: poin
  soal = jumlah poin checkpoint; mode latihan memeriksa checkpoint di server (`.../checkpoint/`) lalu
  menguncinya di `Attempt.checkpoint_answers` (tidak bisa ditimpa draft/submit). File video = slot
  `video` di `QuestionImage` (MP4/WEBM, `MAX_VIDEO_UPLOAD_MB`), diputar lewat alamat bertanda tangan
  `/api/assessment-videos/{id}/?t=` (pengecualian dari pola blob agar bisa streaming + Range); iframe
  YouTube diberi `data-exam-frame` agar fokus di dalamnya tidak dihitung pelanggaran. Pratinjau form
  guru memakai komponen yang sama dengan siswa. Impor: jenis `isian`/`seret`/`jodohkan` (video tidak).
- **Jenis soal** (`QuestionKind`): `choice` (PG, `correct_choice`), `multiple` (PG kompleks/MCMA,
  `correct_choices` minimal 2), `category` (pilihan = pernyataan, `category_labels` 2 label mis.
  Benar/Salah, `correct_choices` = indeks label per pernyataan), `essay`. Jawaban PG kompleks &
  kategori disimpan di `Answer.choices`. Penilaian otomatis (`services.auto_points`): poin penuh
  hanya jika jawaban tepat sama dengan kunci, selain itu 0 (tidak ada nilai sebagian).
  **Soal grup:** `Question.group` sama = stimulus bersama dari soal pertama grup yang punya
  stimulus (`utils/exam.js::sharedStimuli`, grup minimal 2 soal).
- **Tampilan mengerjakan soal** (`pages/siswa/TakeAssessment.jsx`, gaya simulasi TKA): header tipis
  (judul, nama siswa, ukuran huruf A-/A/A+, timer — merah < 5 menit), sidebar "Nomor Soal" (grid 5
  kolom; abu = belum, putih+oranye = aktif, hijau = terjawab, kuning+ikon bendera = ragu-ragu), satu
  soal per layar, kotak "Petunjuk Pengerjaan" otomatis per jenis soal (`instructionFor`), navigasi
  bawah Sebelumnya / Ragu-ragu / Berikutnya (soal terakhir: Selesai). Soal grup: stimulus di panel
  kiri yang bisa digulir (layar lebar). Di HP sidebar diganti tombol melayang "Nomor Soal".
  Pintasan: panah kiri/kanan pindah soal, A-E memilih opsi PG sederhana. Tanda ragu-ragu ikut
  disimpan di `draft_answers` (`flagged`), tidak memengaruhi nilai. Logika murni ada di
  `utils/exam.js` (ada test-nya); tampilan kunci/jawaban memakai `components/AnswerReview.jsx`.
- **Pengawasan ujian (asesmen):** website tidak bisa melarang pindah tab/aplikasi; yang dilakukan:
  mode ujian menutupi aplikasi, `useBlocker` menahan navigasi (butuh *data router* — itulah
  sebabnya `App.jsx` memakai `createBrowserRouter`), `beforeunload` meminta konfirmasi, dan
  `utils/examMonitor.js` mendeteksi pindah tab (`hidden`), jendela lain > 2 detik (`blur`), dan keluar
  layar penuh. Kejadian dalam 3 detik digabung. Setiap kejadian dikirim ke
  `/api/assessments/{id}/violation/` dan dicatat (`AttemptEvent`); jika `max_violations` tercapai,
  server mengumpulkan otomatis memakai `draft_answers` (disimpan tiap 1,5 detik lewat `.../draft/`,
  dan selalu disimpan dulu sebelum melapor pelanggaran).
- Hitungan per objek yang melibatkan lebih dari satu relasi memakai subquery (lihat
  `apps/assessments/views.py::_subquery`) agar angka tidak berlipat karena join ganda.

## Endpoint API yang Sudah Ada

| Method | Endpoint                          | Akses            |
|--------|-----------------------------------|------------------|
| POST   | `/api/auth/login/`                | Publik (dibatasi 10/menit per akun + 300/menit per IP, `accounts/throttles.py`) |
| POST   | `/api/auth/refresh/`              | Publik           |
| POST   | `/api/auth/logout/`               | Login            |
| GET    | `/api/auth/me/`                   | Login (berisi `schools`) |
| PATCH  | `/api/auth/me/` (`username`, `full_name`, `email`, `current_password` wajib) | Admin & Super Admin: data akun sendiri (Profil -> Ubah); ditolak saat "masuk sebagai" |
| CRUD   | `/api/schools/` (multipart `logo`, `remove_logo`; tambah: + `admin_username`, `admin_full_name`, `admin_password` opsional) | Baca: sekolah yang boleh dibuka (yayasan: semua, termasuk nonaktif; di subdomain: hanya sekolah itu). Tambah/hapus: yayasan. Ubah: yayasan, atau admin sekolah (nama/slogan/logo sekolahnya) |
| GET    | `/api/schools/public/?code=<kode>` | Publik: identitas sekolah untuk halaman login subdomain (404 jika kode tidak dikenal) |
| GET    | `/api/schools/summary/`           | Admin Yayasan: jumlah siswa/guru/kelas/materi/tugas per sekolah |
| GET    | `/api/schools/{id}/logo/`         | Publik           |
| POST   | `/api/auth/change-password/`      | Login (ditolak 403 saat "masuk sebagai") |
| GET/POST | `/api/auth/impersonate/` (GET `search`, `role`, `schools`; POST `user`) | Admin Yayasan: daftar akun aktif non-yayasan semua sekolah / token akun itu |
| CRUD   | `/api/users/` (filter `role`, `is_active`, `classroom`, `classroom__isnull`, `search`) | Admin |
| POST   | `/api/users/{id}/reset-password/` (`new_password` kosong = otomatis; respons `password` sekali + `account`) | Admin |
| POST   | `/api/users/account-cards/` (`user_ids` / `classroom` / `role`, `reset_password`) | Admin: data kartu akun (password hanya jika dibuat ulang) |
| POST   | `/api/users/join/` (`username`)   | Admin: daftarkan akun guru/admin yang sudah ada ke sekolah aktif. Hapus pengguna yang terdaftar di >1 sekolah = hanya keluar dari sekolah aktif |
| GET    | `/api/users/import-template/`     | Admin: template Excel (.xlsx) dengan dropdown peran & kelas |
| GET/POST | `/api/users/update-template/?role=student\|teacher&kosong=1`, `/api/users/update-import/` (multipart `file`, `role`, `dry_run`) | Admin: lengkapi NIS / NIP / kode guru akun yang SUDAH ADA (`user_update.py`; dicocokkan lewat username, sel kosong = tidak diubah) |
| POST   | `/api/users/import/` (multipart `file`, `dry_run`) | Admin: `dry_run=true` hanya memeriksa; `false` menyimpan jika SEMUA baris benar (semua atau tidak sama sekali) |
| CRUD   | `/api/classrooms/` (filter `grade`, `major`, `academic_year`, `homeroom_teacher`) | Tulis: admin. Baca: admin semua, guru kelas yang diajar/diwalikan, siswa kelasnya |
| GET    | `/api/classrooms/academic-years/` | Login            |
| GET/POST | `/api/classrooms/{id}/students/` | GET: admin & guru kelas itu. POST (`student_ids`): admin |
| POST   | `/api/classrooms/{id}/remove-students/` | Admin      |
| CRUD   | `/api/subjects/`                  | Tulis: admin. Baca: semua login |
| CRUD   | `/api/teaching-assignments/` (filter `teacher`, `subject`, `classroom`) | Tulis: admin. Baca: admin semua, guru miliknya, siswa di kelasnya |
| CRUD   | `/api/materials/` (multipart; filter `teaching_assignment`, `material_type`, `is_published`) | Tambah/ubah: guru pengampu. Hapus: guru pengampu/admin. Baca: admin semua, guru miliknya, siswa hanya yang terbit di kelasnya |
| GET    | `/api/materials/{id}/download/`   | Sama dengan hak baca materi |
| POST   | `/api/materials/{id}/open/`, `.../objectives/` (`checked`), `.../reflection/` (`reflection`) | Siswa (materi tidak terkunci) |
| GET/PUT | `/api/materials/{id}/progress/` (PUT `records: [{student, teacher_approved, unlocked, note}]`) | GET guru pengampu/admin, PUT guru pengampu |
| GET/POST | `/api/materials/{id}/generate-assessment/` (POST `source`, `question_count` 5-20 untuk AI) | Guru pengampu: buat asesmen "Cek Pemahaman" (`source` = `concepts` gratis / `ai`); GET = jumlah konsep, `ai_enabled` |
| GET/POST | `/api/materials/{id}/objective-quiz-template/`, `.../objective-quiz-import/` (multipart `file`, `dry_run`) | Guru pengampu: template berisi kuis yang ada / impor kuis capaian |
| GET/POST/PUT | `/api/materials/{id}/objective-quiz/` (GET `?index=`; POST `index`, `answers`; PUT `quizzes: {indeks: [soal]}`) | Siswa (materi terbuka): kerjakan; guru pengampu/admin: pratinjau; PUT guru pengampu |
| GET/POST/PUT | `/api/materials/{id}/practice/` (POST `answers`; PUT `items: [rancangan soal]`, `[]` = hapus), `.../practice-template/`, `.../practice-import/` (multipart `file`, `dry_run`) | Siswa (semua konten sudah dibuka): kerjakan; guru pengampu/admin: pratinjau; PUT/template/impor: guru pengampu |
| POST   | `/api/materials/reorder/` (`teaching_assignment`, `materials: [id urut]`) | Guru pengampu (tim) |
| GET/POST | `/api/materials/copy-targets/?teaching_assignment=`, `/api/materials/copy/` (`teaching_assignment`, `materials`, `target`) | Guru tim: salin materi ke kelas lain (mapel sama) sebagai draf |
| POST   | `/api/materials/{id}/merge/` (`duplicate`) | Guru tim: gabungkan materi kembar ke materi ini |
| CRUD   | `/api/code-exercises/` (`?material=`), `POST .../{id}/attempt/` (`code`, `checked`, `passed`), `POST .../{id}/check/` (Matematika: `answers`), `GET .../{id}/attempts/` | Tulis: guru tim. Baca: guru tim/admin; siswa soal di materi terbuka (+ `my_attempt`). attempt: siswa (konten dibuka & Latihan lulus). attempts: guru tim/admin |
| GET/POST | `/api/materials/{id}/code-template/`, `.../code-import/` (multipart `file`, `dry_run`) | Guru tim: template/impor soal Praktik materi (judul sama = diganti) |
| GET/POST | `/api/materials/plan-template/?teaching_assignment=`, `/api/materials/plan-import/` (multipart `teaching_assignment`, `file`, `dry_run`) | Guru tim: template/impor Bab, Materi & Tugas (judul sama = diperbarui) |
| CRUD   | `/api/chapters/` (filter `teaching_assignment`), `.../reorder/` (`teaching_assignment`, `chapters: [id urut]`) | Tulis: guru pengampu. Hapus: + admin. Baca: admin semua, guru miliknya, siswa bab berisi materi terbit di kelasnya (+ `progress`) |
| CRUD   | `/api/material-items/` (multipart; filter `material`), `.../{id}/download/`, `.../reorder/` (`material`, `items: [id urut]`) | Tulis: guru pengampu materinya. Hapus: + admin. Baca/download: sama dengan materinya (siswa: materi tidak terkunci) |
| POST   | `/api/material-items/{id}/open/` | Siswa (materi tidak terkunci); mengembalikan materi + progres |
| CRUD   | `/api/tasks/` (multipart; filter `teaching_assignment`, `is_published`, `due_at__gte`, `due_at__lte`) | Sama dengan materi. Untuk siswa ada `my_submission`; untuk guru `ungraded_count` |
| GET    | `/api/tasks/{id}/attachment/`     | Sama dengan hak baca tugas |
| GET/PUT/DELETE | `/api/tasks/{id}/my-submission/` | Siswa: lihat, kumpulkan/ganti (multipart `text_answer`, `file`), batalkan |
| GET    | `/api/tasks/{id}/submissions/`    | Guru pengampu/admin: rekap semua siswa + pengumpulannya |
| GET    | `/api/submissions/`, `/api/submissions/{id}/download/` | Admin semua, guru untuk tugasnya, siswa miliknya |
| PATCH  | `/api/submissions/{id}/grade/` (`score`, `feedback`) | Guru pengampu tugas |
| GET    | `/api/gradebook/{teaching_assignment_id}/` dan `.../export/` (CSV) | Guru pengampu/admin |
| CRUD   | `/api/announcements/` (`?teaching_assignment=<id>` atau `school`) | Baca: semua (sekolah + kelas-mapelnya). Buat: admin & guru. Ubah/hapus: penulis/admin |
| GET/POST | `/api/announcements/popups/`, POST `/api/announcements/{id}/acknowledge/` | Siswa: pop-up yang belum dikonfirmasi / "Saya mengerti" |
| GET    | `/api/reports/classrooms/{id}/` dan `.../export/` (CSV) | Admin & wali kelas |
| GET    | `/api/reports/classrooms/{id}/assessments/` dan `.../export/` (Excel) | Admin & wali kelas: rekap asesmen satu kelas |
| GET    | `/api/reports/assessments/`, `/api/reports/assessments/{id}/` dan `.../export/` (Excel) | Admin: grup asesmen (mapel + judul + tahun ajaran) / rekap satu asesmen di semua kelasnya |
| CRUD   | `/api/sessions/` (filter `teaching_assignment`, `starts_at__gte/lte`) | Seperti materi; ada `attendance_count` |
| GET/PUT | `/api/sessions/{id}/attendance/` (PUT `records: [{student, status, note}]`) | Guru pengampu/admin |
| GET    | `/api/attendance/summary/` (`classroom` ATAU `teaching_assignment`, `date_from`, `date_to`) | Lihat aturan presensi |
| GET    | `/api/attendance/me/`             | Siswa            |
| GET/PUT | `/api/payments/` (GET `?classroom=`; PUT `academic_year`, `records: [{student, paid_months, note}]`) | Admin |
| GET/POST | `/api/payments/import-template/`, `/api/payments/import/` | Admin |
| CRUD   | `/api/exam-events/` | Baca: admin & guru. Tulis: admin |
| GET    | `/api/exam-events/{id}/classrooms/` | Admin & petugas syarat tambahan (semua kelas acara), wali kelas (kelasnya) |
| GET/POST | `/api/exam-events/{id}/import-template/`, `.../import/` (multipart `file`, `dry_run`) | Admin, wali kelas, petugas: template/impor Excel kelengkapan syarat (kolom sesuai hak isi) |
| CRUD   | `/api/exam-requirements/?event=` (`label`, `kind` check/number, `minimum`, `unit`, `allow_not_applicable`, `checker` admin/homeroom/users, `checkers`), `.../reorder/` (`event`, `requirements`) | Admin: syarat tambahan kartu ujian |
| GET/PUT | `/api/exam-events/{id}/eligibility/` (GET `?classroom=`; PUT `classroom`, `records: [{student, homeroom_checked, exempted, exemption_reason, room, requirements}]`) | Admin; wali kelas `homeroom_checked` + syarat wali; petugas hanya syaratnya |
| GET    | `/api/exam-events/{id}/cards/?classroom=` | Admin & wali kelas: data kartu siswa yang layak (+ token) |
| POST   | `/api/exam-events/{id}/reset-token/` (`classroom`, `student`) | Admin: token kartu baru |
| GET/POST | `/api/chat/conversations/` (`{user}` untuk memulai) | Login; hanya percakapan milik sendiri |
| GET/POST | `/api/chat/conversations/{id}/messages/` (`?after=<id>`, `?before=<id>`; POST `body`, `reply_to`, atau multipart + `file`, `kind`, `duration`) | Anggota percakapan; kirim dibatasi 30/menit |
| GET/POST/DELETE | `/api/chat/conversations/{id}/sync/` (`?after=<id>`), POST `.../typing/`, DELETE `.../messages/{id}/`, GET `.../messages/{id}/file/`, `.../members/` (grup), `.../messages/{id}/readers/` (grup, guru) | Anggota percakapan; hapus: pengirim, maks. 24 jam |
| GET    | `/api/chat/conversations/contacts/`, `.../unread-count/` | Login |
| CRUD   | `/api/assessments/` | Seperti tugas; untuk siswa ada `my_attempt` |
| GET    | `/api/assessments/{id}/questions/`, `.../results/` | Guru pengampu/admin |
| GET/POST | `/api/assessments/{id}/copy-targets/`, `.../copy/` (`targets: [id pengampu]`, `due_at` opsional) | Guru tim: salin asesmen ke kelas lain (mapel sama) sebagai draf |
| GET    | `/api/assessments/{id}/results-export/?file=xlsx\|csv` | Guru pengampu/admin: unduh rekap nilai (`export.py`; data sama dengan `results`, + nilai per soal) |
| GET    | `/api/assessments/question-collection/`, `/api/assessments/participation/` (`q`, `year`) | Admin (panitia): rekap soal guru per kelas-mapel / siswa ikut & belum ikut asesmen terbit |
| GET    | `/api/assessments/question-bank/` (`q`, `year`), `.../question-bank/{id}/`, `.../question-bank/{id}/export/` (Excel), `.../question-bank/{id}/word/` (`kunci=0` = tanpa kunci) | Panitia ujian: Bank Soal (paket soal, rincian + analisis butir, unduhan) |
| GET    | `/api/assessments/readiness/` (`date` YYYY-MM-DD, bawaan hari ini; `q`, `year`) | Panitia ujian: Kesiapan Ujian per kelas-mapel (baca saja) |
| GET    | `/api/assessments/exam-documents/` (`date`, `q`, `year`, `type` main/makeup/remedial) | Panitia ujian: ruang per sesi + siswa (status hadir), pengawas, daftar guru (Daftar Hadir, Berita Acara, Daftar Lab) |
| POST   | `/api/assessments/publish/` (`assessments: [id]`, `publish`) | Admin (panitia): terbitkan / jadikan draf sekaligus |
| GET/POST | `/api/assessments/schedule/import-template/`, `/api/assessments/schedule/import/` (multipart `file`, `dry_run`) | Admin (panitia): jadwal & terbit lewat Excel |
| POST   | `/api/assessments/bulk-settings/` (`assessments: [id]`, `settings: {field: nilai}`) | Admin (panitia): pengaturan ujian banyak asesmen sekaligus |
| POST   | `/api/assessments/schedule/` (`assessments: [id]`, `opens_at`?, `due_at`?, `duration_minutes`?) | Admin (panitia): jadwal banyak asesmen sekaligus |
| GET    | `/api/assessments/proctoring/`, `/api/assessments/proctor-options/` | Guru & admin: asesmen yang boleh diawasi / pilihan guru pengawas |
| GET/POST | `/api/assessments/{id}/monitor/`, `.../proctor/` (`action` add_time/reopen/reset/unlock, `students`, `minutes`) | Guru tim & admin: panel pengawas |
| POST/GET | `/api/assessments/{id}/start/` (`token` jika ada `exam_event`, `remedial`), `.../submit/`, `.../my-attempt/`, `.../draft/`, `.../violation/` | Siswa |
| CRUD   | `/api/assessment-questions/` (soal interaktif: `spec`, `scoring_mode`; baca `content`, `key`) | Guru pengampu (terkunci setelah ada pengerjaan) |
| POST/DELETE | `/api/assessment-questions/{id}/images/` (`slot` stimulus/question/choice/video, `index`, `file`) | Guru pengampu |
| POST   | `/api/assessments/{id}/checkpoint/` (`question`, `checkpoint`, `response`) | Siswa; hanya video mode latihan |
| GET    | `/api/assessment-videos/{id}/?t=<tanda tangan>` | Pemilik tanda tangan (berlaku 6 jam, hak akses dicek ulang); mendukung Range |
| GET    | `/api/assessment-images/{id}/` | Guru pengampu/admin; siswa setelah mulai mengerjakan |
| GET    | `/api/assessments/question-template/`, `/api/assessments/question-template-word/` | Guru/admin: template Excel / Word soal |
| POST   | `/api/assessments/{id}/import-questions/` (`mode` excel/word/text, `file`/`text`, `images` ZIP, `dry_run`) | Guru pengampu |
| GET/POST | `/api/{subjects,classrooms,teaching-assignments}/import-template/` dan `.../import/` | Admin |
| GET    | `/api/timetable/` (`?classroom=`, `?teacher=` untuk admin), `/api/timetable/teacher-loads/` | Login (isi sesuai peran); beban mengajar: admin |
| GET/POST | `/api/timetable/import-template/`, `/api/timetable/import/` (multipart `file`, `dry_run`) | Admin: impor jadwal dari Excel (semua atau tidak sama sekali) |
| POST   | `/api/sessions/from-timetable/` (`date_from`, `date_to`, `dry_run`) | Guru: buat sesi dari jadwal mengajarnya |
| GET/POST | `/api/academic-years/promotion/` (GET: pratinjau `from_year`, `to_year`; POST: jalankan, + `hold_back`, `graduate`, `copy_homeroom`, `copy_assignments`, `recreate_first_grade`) | Admin |
| GET/PUT | `/api/access/` (PUT `position` ATAU `user`, `modules`, `is_full`; kosong = dicabut), GET `/api/access/me/` | Super Admin (sekolah aktif): ceklis Hak Akses + riwayat; `me`: login, fitur admin milik sendiri |
| GET/PATCH | `/api/branding/` (multipart `school_name`, `slogan`, `app_name`, `logo`, `remove_logo`) | GET publik (halaman login), PATCH admin yayasan. Isinya identitas yayasan/aplikasi |
| GET    | `/api/branding/logo/` | Publik; alamat diberi `?v=` (cache lama aman) |
| GET/PATCH | `/api/assessment-attempts/{id}/`, `.../grade/` | Guru pengampu (grade), admin (lihat) |
| CRUD   | `/api/learning-media/` (`?library=1`, `?subject=`), `.../{id}/publish/` (`note`), `.../versions/`, `.../restore/` (`number`), `.../preview/` (`draft` opsional), `.../preview-answer/`, `.../preview-reveal/`, `.../copy/`, `.../export/`, `.../shares/` (GET/PUT `schools`), `.../attach/` (GET kelas-mapel guru; POST `title`, `teaching_assignments`; khusus guru), `/api/learning-media/school-media/?school=`, `/api/learning-media/from-school/` (`school`, `media`, `schools`) | Guru & admin sekolah (ubah: pembuat/admin); Super Admin di mode Super Admin = Pustaka; shares, school-media, from-school: Super Admin |
| GET/POST | `/api/learning-media/{id}/assets/` (multipart `file`), GET/DELETE `/api/media-assets/{id}/` | Unggah/hapus: pembuat media/admin. Lihat: yang boleh membuka media, siswa lewat materinya |
| GET/POST | `/api/learning-media/{id}/import-template/` (Excel), `.../json-template/` (JSON format Ekspor), `.../import/` (`source` excel/json/word/pptx/pdf/links/bank, `mode` append/replace, `file` / `text` / `assessment` + `questions`, `dry_run`) | Pembuat media/admin: template Excel/JSON berisi draf (contoh jika kosong) / periksa & terapkan impor ke draf |
| POST   | `/api/learning-media/fprg/` (multipart `file`) | Guru & admin: file Flowgorithm .fprg -> program MPI (`program`, `warnings`) |
| GET/POST | `/api/materials/{id}/media/report/`, `.../report/export/` (Excel), `.../remind/` (`students`, `message`) | Guru tim & admin: laporan media kelas; pengingat lewat Ruang Obrolan |
| GET    | `/api/materials/{id}/media/leaderboard/` | Siswa/guru kelas itu; 403 jika dimatikan guru |
| GET/POST | `/api/materials/{id}/media/`, `.../answer/` (`version`, `station`, `step`, `response`, `hint_level`, `client_uid`), `.../reveal/`, `.../station/` (`action` visit/restart/finish/complete, `step`, `seconds`), `.../reflection/` (`station`, `text`) | Siswa kelas itu (disimpan, 120/menit); guru/admin & "masuk sebagai" = tidak disimpan |
| GET    | `/api/school-settings/?scope=&scope_id=`, `/api/school-settings/history/` (`key`) | Admin (sekolah aktif): pengaturan per cakupan (bawaan, `stored`, `effective`, `source`) / riwayat |
| PUT/DELETE | `/api/school-settings/{key}/` (PUT `scope`, `scope_id`, `value`; DELETE `?scope=&scope_id=` = kembalikan ke bawaan) | Admin; tercatat di riwayat |
| GET    | `/api/school-settings/effective/` (`?classroom=`, `?subject=`) | Login: `{values, features}` sekolah aktif (tanpa sekolah = bawaan, fitur mati) |
| GET/PUT | `/api/school-features/`, `/api/school-features/{code}/` (`is_active`) | Baca: admin. Ubah: Super Admin |
| GET/PUT | `/api/schools/{id}/features/` (PUT `features: {kode: true/false}`), GET `/api/schools/feature-catalog/` | Super Admin: fitur satu sekolah dari Daftar Sekolah; saat menambah sekolah kirim `features: "kode,kode"` |
| CRUD   | `/api/grade-types/` (+ `starter/`, `reorder/` `grade_types`) | Baca: admin & guru. Tulis: admin |
| CRUD   | `/api/grade-activities/?teaching_assignment=` (`grade_type`, `title`, `date`) | Baca: admin & guru tim. Tulis: guru tim, fitur `penilaian_langsung` menyala |
| GET/PUT | `/api/grade-activities/{id}/scores/` (PUT `records: [{student, value, status, note}]`, semua atau tidak sama sekali) | GET admin & guru tim; PUT guru tim |
| GET/PUT | `/api/qr-quiz/cards/` (GET `?classroom=`; PUT `classroom`, `records: [{student, number}]` = ganti seluruh peta), POST `/api/qr-quiz/cards/auto/` (`classroom`) | Admin & guru yang mengajar/mewalikan kelas; tulis: fitur `kuis_qr` menyala |
| CRUD   | `/api/qr-quiz/sessions/?teaching_assignment=` (`title`, `questions`), `.../{id}/control/` (`question`, `revealed`), `.../{id}/scans/` (`question`, `scans: [{card, option}]`), `.../{id}/finish/`, `/api/qr-quiz/sessions/bank/?teaching_assignment=` | Baca: admin & guru tim (detail berisi `roster`, `answers`, `options`). Tulis: guru tim, fitur `kuis_qr` menyala |
| CRU    | `/api/class-modes/` (tanpa hapus; `code` tetap) | Baca: login. Tambah/ubah: Super Admin |
| CRUD   | `/api/subject-categories/` (`name`, `is_active`, `mode` = mode bawaan kategori), `.../reorder/` (`categories`) | Admin (sekolah aktif) |
| GET/PUT/POST | `/api/subject-profiles/`, `/api/subject-profiles/{subject_id}/` (`category`, `mode`; null = kosongkan), `/api/subject-profiles/bulk/` (`subjects`, `category`?, `mode`?) | Admin |
| GET    | `/api/monitoring/access/` | Login: `{allowed, feature, position}` (untuk menu) |
| POST   | `/api/monitoring/log/` (`action: "presentasi"`, `material`) | Guru/admin: catat mode presentasi (tanpa fitur = diabaikan, 204) |
| GET    | `/api/monitoring/{options,summary,teachers,alerts,export}/`, `/api/monitoring/teachers/{id}/`, `.../classrooms/{id}/`, `.../students/{id}/` (`period`, `date_from`, `date_to`, `major`, `category`, `classroom`, `teacher`) | Fitur `monitoring` menyala + jabatan di `monitoring.jabatan_akses` |
| CRUD   | `/api/monitoring/leaders/` (`user`, `position`, `note`, `is_active`) | Admin (sekolah aktif): jabatan pimpinan |
| GET/POST | `/api/monitoring/letters/` (GET `?teacher=`, `?mine=1`; POST `teacher`, `level`, `subject`, `body`, `period_from`, `period_to`, `snapshot`), `.../{id}/`, `.../draft/?teacher=&period=`, `.../unread-count/`, POST `.../{id}/read/`, `.../{id}/cancel/` (`reason`), `.../{id}/whatsapp/` | Terbit/draf/batal/WA: Kepala Sekolah. Baca: pimpinan Monitoring semua, guru miliknya (read). Fitur `monitoring` |
| GET/PUT | `/api/monitoring/letterhead/` | GET login (sekolah aktif), PUT admin: kop surat |
| GET/PUT | `/api/monitoring/contacts/{user_id}/` (`whatsapp`) | Pemilik akun, admin, Kepala Sekolah |
| GET    | `/api/dashboard/statistics/`      | Admin (sekolah aktif): data grafik Statistik Sekolah — siswa per kelas, pengumpulan & kehadiran 8 minggu, rata-rata nilai per kelas (`apps/dashboard/statistics.py`) |
| GET    | `/api/dashboard/live/`            | Login: data Beranda Interaktif (siswa: agenda 7 hari, progres mapel, asesmen terbuka; guru: agenda + presensi terisi, pengumpulan per kelas; admin: pelajaran hari ini tiap kelas, presensi hari ini) |
| GET    | `/api/dashboard/`                 | Login; isi sesuai peran (admin: statistik & hal yang perlu ditindaklanjuti; guru: perlu dinilai & tenggat 7 hari; siswa: tugas tertunda, nilai & materi terbaru) |

## Progres

- [x] Fase 0: Fondasi proyek
- [x] Fase 1: Autentikasi & manajemen pengguna
- [x] Fase 2: Kelas, mapel & pengampu
- [x] Fase 3: Materi
- [x] Fase 4: Tugas & pengumpulan
- [x] Fase 5: Penilaian
- [x] Fase 6: Dashboard per peran
- [x] Fase 7: Pemantapan
- [x] Fase 9: Ujian & kartu ujian
  - [x] 9a: presensi per pertemuan (sesi mengajar) + rekap
  - [x] 9b: status pembayaran (lunas sampai periode ke-N, diisi admin, impor Excel)
  - [x] 9c: acara ujian, syarat (presensi, tugas, rata-rata nilai, pembayaran, centang manual),
        pengecualian, cetak kartu (admin & wali kelas)
    - [x] 9c-1: backend (`apps/exams`: model, aturan syarat, API, test, contoh di seed_demo)
    - [x] 9c-2: frontend (`/admin/ujian`, `/guru/ujian`, halaman cetak kartu)
- [x] Fase 8: Multi-sekolah (yayasan: SD/MI, SMP/MTs, SMA/MA/SMK)
  - [x] 8a: model School + keanggotaan, migrasi data lama ke sekolah `smknj`, sekolah aktif (X-School),
        tingkat kelas per jenjang, kenaikan kelas per sekolah
  - [x] 8b: semua endpoint disaring per sekolah (selector, admin, impor/template, laporan, dashboard, obrolan),
        NIS unik per sekolah, pengampu: kelas & mapel & guru harus satu sekolah
  - [x] 8c: peran Admin Yayasan (kelola sekolah & admin sekolah, ringkasan lintas sekolah)
  - [x] 8d: frontend (pilihan sekolah, identitas per sekolah, halaman yayasan, pilihan tingkat per jenjang)
  - [x] 8e: seed_demo beberapa sekolah, README/DEPLOY
- [x] Fase 10: Subdomain per sekolah untuk dijual ke banyak sekolah (`<kode>.sigmateknologi.my.id`,
      Super Admin di `admin.`), peran "Admin Yayasan" berganti nama tampilan menjadi "Super Admin",
      Tambah Sekolah sekaligus akun admin pertama
- [x] Tambahan: impor pengguna dari Excel, tampilan baru, pengumuman, laporan nilai, sesi mengajar,
      ruang obrolan, lembar asesmen
- [x] Soal interaktif (lihat `docs/REQUIREMENTS.md` QA-INT-00..04): isian singkat, tarik & lepas,
      menjodohkan, video interaktif
- [x] Media Pembelajaran Interaktif (MPI, `docs/REQUIREMENTS.md`; panduan `docs/PANDUAN-GURU-MPI.md`, `docs/PANDUAN-SISWA-MPI.md`)
  - [x] Tahap 1: skema data dinamis & API (backend)
  - [x] Tahap 2: pemutar langkah siswa (mobile-first) + papan peringkat + Lembar Ringkas
  - [x] Tahap 3: Studio Penyusun + gambar unggahan + pilihan media di form Materi
  - [x] Tahap 4: impor (Excel/CSV, JSON, Word, PPTX, PDF, tautan, bank soal) + langkah Tautan
  - [x] Tahap 5: plugin Flowgorithm (interpreter kembar JS/Python, susun/isi program, lab, .fprg) + plugin exposure DKV
  - [x] Tahap 6: isi "Petualangan Flowgorithm" (`docs/mpi/`, impor JSON) + Tes Awal/Akhir + langkah tebak output
  - [x] Tahap 7: laporan media (progres, kesulitan, N-Gain, tidak aktif + pengingat obrolan, refleksi, Excel)
  - [x] Tahap 8: konten HTML5/H5P (embed, embed_task) + bridge postMessage (`docs/mpi-bridge.md`); unggah ZIP ke subdomain konten = rencana
- [ ] Fitur Mapel Umum (`docs/spesifikasi-mapel-umum.md`, 8 tahap, satu branch per tahap)
  - [x] Tahap 1: Pengaturan Pembelajaran & feature flag (`apps/school_settings`)
  - [x] Tahap 2: Kategori mapel & mode kelas (fitur `mode_kelas`)
  - [x] Tahap 3: Penilaian langsung (`apps/grading`, fitur `penilaian_langsung`)
  - [x] Tahap 4: Mode presentasi kelas
  - [x] Tahap 5: Kuis kartu QR (`apps/qr_quiz`, fitur `kuis_qr`; uji jarak baca di kelas asli menyusul)
  - [x] Tahap 8: Monitoring progres guru (`apps/monitoring`, fitur `monitoring`, indikator & bobot dinamis)
  - [x] Tahap 8b: JP terlaksana + surat teguran Kepala Sekolah (kop resmi, kirim via aplikasi & WA)
- [x] Tim pengampu & berbagi materi (MAT-TEAM-A..C): satu jalur belajar per kelas-mapel untuk beberapa
      guru, salin materi ke kelas lain, gabungkan materi kembar
