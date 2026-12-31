# Progres Modul Rapor & Buku Induk

Sumber kebutuhan: `docs/PRD-rapor.md`. Branch: `feature/rapor`. Fitur dibungkus feature flag `rapor`
(Pengaturan Pembelajaran > Fitur, diubah Super Admin; bawaan mati). Semua tabel baru berawalan `rpt_`
(migrasi `apps/rapor/migrations/0001_initial.py`, aditif, bisa di-rollback dengan `migrate rapor zero`),
semua endpoint di bawah `/api/rapor/`, halaman `/rapor` (menu "Rapor & Buku Induk"). Tabel lama (user, kelas,
mapel, asesmen) hanya dibaca.

Status: **Selesai** = jalan + ada test; **Sebagian** = jalan dengan catatan; **Belum** = tahap berikutnya.

## Tahap 1

| ID | Priority | Requirement | Acceptance Criteria | Frontend | Database | Backend/API | Testing | Status |
|----|----------|-------------|---------------------|----------|----------|-------------|---------|--------|
| RPT-A01 | P1 | Data sekolah: nama, NPSN, alamat, desa, kecamatan, kab/kota, provinsi, website, email, logo, kota tanda tangan | Perubahan langsung tampil di semua dokumen cetak | Pengaturan > Data Sekolah (`settings/ProfilePanel.jsx`) | `rpt_school_profile` (satu per sekolah) | `GET/PATCH /api/rapor/profile/`, `GET .../profile/logo/` | `test_settings.py` (profil terisi nama sekolah, logo, hak ubah) | Selesai (dokumen cetak = Tahap 2) |
| RPT-A02 | P1 | Penanda tangan berperiode: Kepala Sekolah + NIUP dengan tanggal mulai–selesai | Dokumen memakai pejabat yang aktif pada tanggal dokumen | Pengaturan > Penanda Tangan | `rpt_signatory` (jabatan, nama, label & nomor identitas, mulai, selesai) | CRUD `/api/rapor/signatories/`, `.../active/?position=&date=` | periode tumpang tindih ditolak; pejabat aktif per tanggal | Selesai |
| RPT-A03 | P1 | Tahun ajaran & semester, satu aktif; tanggal rapor per semester | Label TA dihitung dari tahun masuk | Pengaturan > Tahun Ajaran & Semester | `rpt_academic_year` | CRUD `/api/rapor/terms/`, `.../activate/`; `services.semester_number_from_entry` | satu aktif per sekolah; semester ke-n dari tingkat & dari tahun masuk | Selesai |
| RPT-A04 | P1 | Program & konsentrasi keahlian, singkatan jurusan | Bisa tambah jurusan baru tanpa kode | Pengaturan > Program Keahlian | `rpt_program` | CRUD `/api/rapor/programs/` | singkatan unik per sekolah (huruf besar) | Selesai |
| RPT-A05 | P1 | Rombel per TA: nama, tingkat, fase, jurusan, wali kelas | Siswa bisa dipindah rombel; riwayat tersimpan | Pengaturan > Rombel + modal Anggota | `rpt_class_group` (+ tautan opsional ke kelas LMS), `rpt_class_member` | CRUD `/api/rapor/class-groups/`, `members`, `add-members`, `remove-members`, `move-member`, `renumber` | pindah rombel menyimpan riwayat; tingkat sesuai jenjang | Selesai |
| RPT-A06 | P1 | Kelompok mapel dinamis dengan urutan | Urutan kelompok & mapel di rapor mengikuti pengaturan | Pengaturan > Kelompok Mapel | `rpt_subject_group` | CRUD `/api/rapor/subject-groups/`; isian awal | urutan dipakai layar Nilai & Leger | Selesai |
| RPT-A07 | P1 | Struktur kurikulum per jurusan × semester: mapel, kelompok, singkatan leger, guru, bobot | Mapel yang tidak diajarkan tidak tampil | Pengaturan > Struktur Kurikulum (editor bobot) | `rpt_curriculum` (bobot JSON) | CRUD `/api/rapor/curricula/`, `copy-semester` | bobot total 100; salin semester | Selesai (transkrip = Tahap 2) |
| RPT-A08 | P1 | Rentang predikat dinamis (bawaan 80–100 / 50–79 / 0–49) | Deskripsi otomatis berubah bila rentang diubah | Pengaturan > Predikat | `rpt_predicate` | CRUD `/api/rapor/predicates/`, `starter` | rentang tumpang tindih ditolak; `test_grades.test_description_edit_and_predicate_change` | Selesai |
| RPT-B01 | P1 | CRUD 24 kolom DATA PESERTA DIDIK, terhubung ke akun siswa | Satu siswa = satu record lintas semester | Tab Buku Induk (`students/StudentsTab.jsx`, `StudentFormModal.jsx`), penyaring tahun ajaran, rombel, status | `rpt_student` (OneToOne opsional ke akun) | CRUD `/api/rapor/students/` (`?academic_year=`, `?class_group=`, `?status=`, `?search=`), `summary`; data pribadi hanya admin & wali kelas | `test_students.StudentApiTests` | Selesai |
| RPT-B02 | P1 | Impor dari DATA PESERTA DIDIK (per sheet rombel) dan sheet DATA PESERTA DIDIK tiap file rapor | Laporan hasil impor: berhasil, dilewati, error per baris | `StudentImportModal.jsx` (pilih sheet, Periksa, Simpan) | — | `import-template`, `import-sheets`, `import` (`dry_run`), `student_import.py` | `ImportTests`, `FlatHeaderTests`, `RealSampleTests` (file asli, lihat bawah) | Selesai |
| RPT-B03 | P1 | Validasi unik NISN & Nomor Induk, format tanggal, nomor HP | Data kembar ditolak dan ditampilkan | Kotak "Data kembar" + baris error di modal impor, pesan di form | unik bersyarat NISN & nomor induk per sekolah | `students.py` (`clean_*`, `nis_key`, `duplicates_in_db`) | X-RPL: NISN 0100000132 ×2, 0100000536 ×2 (nomor induk dicek teks lengkap) | Selesai |
| RPT-C01 | P1 | Nilai akhir ditarik dari asesmen LMS dengan bobot per mapel | Tombol "Tarik nilai dari LMS"; nilai bisa ditimpa guru dan terlihat tandanya | Tab Nilai (`grades/GradesTab.jsx`), sel kuning = diubah manual | `rpt_grade` (`lms_score`, `is_overridden`, `source`) | `POST /api/rapor/grades/pull/`; `grades.pull_lms` memakai `assessments.results.final_result` | bobot & pembagian ulang; ubahan guru tidak ditimpa; kembalikan ke LMS | Selesai |
| RPT-C02 | P1 | Input manual nilai & impor xlsx per mapel | Nilai 0–100, bilangan bulat | Isian di grid + `GradeImportModal.jsx` | `rpt_grade` | `PUT /api/rapor/grades/`, `GET .../template/`, `POST .../import/` | nilai 101 ditolak; impor dicocokkan NISN/nomor induk/nama | Selesai |
| RPT-C03 | P1 | Deskripsi capaian otomatis dari Bank Deskripsi; guru bisa mengedit per siswa | Deskripsi tersimpan per siswa per mapel | `GradeCellModal.jsx` | `rpt_grade.description`, `description_edited` | otomatis dibaca saat tampil (ikut rentang predikat), teks guru disimpan | deskripsi otomatis vs diedit | Selesai |
| RPT-C04 | P1 | Bank Deskripsi per mapel per semester per jurusan + Kokurikuler | Bisa salin dari semester/TA sebelumnya | Pengaturan > Bank Deskripsi | `rpt_description_bank` (kurikulum kosong = Kokurikuler) | CRUD `/api/rapor/descriptions/`, `copy-semester` | salin semester; unik per predikat | Selesai |
| RPT-C05 | P1 | Rata-rata nilai otomatis per siswa | Sama dengan kolom NILAI RATA-RATA di leger Excel | Kolom Rata-rata (Nilai & Leger) | — (dihitung) | `grades.average` (2 desimal, layar), `leger.exact_average` (ekspor) | sama dengan NILAI RATA-RATA 26 siswa X-RPL di LEGER SMT 2 asli | Selesai |
| RPT-F01 | P1 | Leger semester per rombel di layar + ekspor xlsx format LEGER SMT | Ekspor bisa dibandingkan dengan leger lama | Tab Leger (`leger/LegerTab.jsx`) | — (membaca `rpt_grade`, `rpt_semester_record`, `rpt_student_extra`) | `GET /api/rapor/leger/`, `GET .../leger/export/` (`leger.py`) | `test_leger.py`: judul baris 8–9 & sel gabungan identik dengan LEGER SMT 2 asli; `test_homeroom.py`: kolom ekskul, S/I/A, catatan terisi | Selesai (kolom data wali kelas terisi sejak Tahap 2 langkah 2a) |

## Tahap 2

Migrasi `0002_tahap2` (aditif; rollback `migrate rapor 0001`): `rpt_semester_record`, `rpt_extracurricular`,
`rpt_student_extra`, `rpt_report_status`, `rpt_audit_log`, `rpt_print_template`, `rpt_grade_history` + kolom
`rpt_school_profile.remedial_max_score`. Keputusan: cetak = halaman cetak browser (pola `/cetak/...`), remedial
hanya membaca asesmen LMS, S/I/A ditarik per tanggal.

| ID | Priority | Requirement | Acceptance Criteria | Frontend | Database | Backend/API | Testing | Status |
|----|----------|-------------|---------------------|----------|----------|-------------|---------|--------|
| RPT-D01 | P1 | Kokurikuler per siswa (otomatis dari predikat + bisa diedit) | Tampil di rapor bagian Kokurikuler | Tab Wali Kelas (`homeroom/HomeroomTab.jsx`, `HomeroomStudentModal.jsx`) | `rpt_semester_record.co_curricular` + `co_curricular_edited` | `GET/PUT /api/rapor/homeroom/` (`homeroom.py`: predikat rata-rata + Bank Deskripsi Kokurikuler) | otomatis → diedit → kembali otomatis | Selesai (cetak di 2c) |
| RPT-D02 | P1 | Ekskul per siswa: nama, nilai, keterangan (lebih dari satu) | Leger menampung lebih dari satu ekskul | Modal Wali Kelas; Pengaturan > Ekstrakurikuler | `rpt_extracurricular`, `rpt_student_extra` | CRUD `/api/rapor/extracurriculars/`; `extras` di PUT homeroom | 2 ekskul tampil satu baris per ekskul di sel leger; ekskul ganda ditolak | Selesai |
| RPT-D03 | P1 | Ketidakhadiran S/I/A dalam hari; bisa ditarik dari presensi | Tampil "0 Hari" bila kosong | Tombol "Tarik S/I/A dari presensi" | `rpt_semester_record.sick/permit/absent`, `attendance_source` | `POST /api/rapor/homeroom/attendance/` (`days_absent`: hari tanpa Hadir, status terbanyak) | hitungan per hari, semester lain tidak dihitung, isian manual dipertahankan / reset | Selesai ("0 Hari" di cetak 2c) |
| RPT-D04 | P1 | Catatan wali kelas; tanggapan orang tua kosong | Panjang catatan dibatasi agar muat satu halaman | Modal Wali Kelas (penghitung karakter) | `rpt_semester_record.homeroom_note`; batas di `rpt_print_template.options.note_max_length` (bawaan 500) | validasi di `homeroom.save_records` | catatan melebihi batas ditolak | Selesai (tanggapan orang tua = ruang kosong di cetak 2c) |

| RPT-G01 | P1 | Status rapor per rombel: Draft → Diajukan wali kelas → Divalidasi kurikulum → Final (terkunci) | Nilai terkunci tidak bisa diubah kecuali dibuka admin, tercatat di log | Tab Status & Validasi (`status/StatusTab.jsx`): daftar rombel + status, tombol Ajukan / Kembalikan / Validasi & kunci / Buka kunci, riwayat | `rpt_report_status` (tanpa baris = Draf), `rpt_audit_log` | `GET/POST /api/rapor/report-status/` (`report_status.py`), `GET .../report-status/all/`; `locks.ensure_editable` di semua penyimpanan nilai & data wali kelas | alur lengkap, hak tiap peran, kunci nilai & data wali kelas, log berurutan (`test_status.py`) | Selesai (Divalidasi & Final = satu langkah "Validasi & kunci") |
| RPT-H01 | P1 | Validasi otomatis sebelum kunci: nilai lengkap, deskripsi, data wali kelas, buku induk, penanda tangan & tanggal rapor | Lolos / Peringatan / Harus diperbaiki; dicek ulang setiap ada perubahan | Kotak merah/kuning + label hasil per rombel | — (dihitung saat dibuka) | `validation.py` (`check`, `summarize`) | daftar pemblokir & tautannya; jabatan penanda tangan dari template cetak | Selesai |
| RPT-H02 | P1 | "Harus diperbaiki" (mis. NISN/nomor induk kembar) memblokir Validasi & kunci | Tombol aktif hanya tanpa pemblokir; tiap masalah punya tautan perbaikan | Tombol nonaktif + tautan "Perbaiki" ke tab/bagian terkait | — | `submit` & `validate` menolak jika ada pemblokir | nomor induk kembar (teks lengkap, spasi diabaikan) memblokir | Selesai |
| RPT-H03 | P2 | Peringatan (nilai < 50, nilai diubah manual) dikonfirmasi Waka Kurikulum; tombol Kembalikan dengan catatan | Konfirmasi & catatan tersimpan di audit log | Centang "Saya sudah memeriksa N peringatan", dialog catatan Kembalikan / alasan Buka kunci | `rpt_report_status.confirmed_warnings`, `return_note`; `rpt_audit_log` | `validate` mewajibkan semua kode peringatan dikonfirmasi; `return`/`unlock` wajib catatan | konfirmasi sebagian ditolak; catatan wajib | Selesai |

| RPT-G02 | P1 | Cetak rapor semester per siswa & per rombel (satu file), ukuran F4/A4 sesuai pengaturan, layout sama dengan Excel | Halaman cetak browser (keputusan user), "Simpan sebagai PDF" | `/cetak/rapor/:id?term=&siswa=` (`print/ReportPrintPage.jsx`, `ReportDocument.jsx`); tombol Cetak/Pratinjau Rapor di Status & Validasi; Pengaturan > Template Cetak (`PrintTemplatePanel`) | `rpt_print_template` (kertas, margin, opsi teks) | `GET /api/rapor/report-print/` (`report_print.py`), `GET/PUT /api/rapor/print-template/` (`printing.py`) | isi dokumen, akses, template & label nomor pegawai (`test_print.py`); PDF headless: 1 halaman/siswa data pendek, deskripsi panjang 3 halaman dengan header tabel berulang | Selesai (belum Final = bertanda DRAF) |
| RPT-G03 | P2 | Pratinjau sebelum cetak, pilih siswa dengan dropdown | Satu klik ke siswa berikutnya | Dropdown siswa + tombol sebelumnya/berikutnya di halaman cetak | — | — | — | Selesai |

Kunci: semua penyimpanan nilai & data wali kelas memanggil `locks.ensure_editable` (status Diajukan/Final ditolak).
Jabatan penanda tangan rapor = `rpt_print_template.options.headmaster_position` (bawaan "Kepala Sekolah", `printing.py`).

### Impor Rapor Lama / nilai historis (2d)

Tanpa tabel atau migrasi baru: data masuk ke `rpt_grade` (sumber `import`), `rpt_description_bank`, `rpt_semester_record`,
`rpt_student_extra`, `rpt_academic_year`, `rpt_class_group`/`rpt_class_member`, `rpt_curriculum`; setiap sheet yang disimpan
dicatat di `rpt_audit_log` (aksi `history_import`).

| ID | Priority | Requirement | Acceptance Criteria | Frontend | Database | Backend/API | Testing | Status |
|----|----------|-------------|---------------------|----------|----------|-------------|---------|--------|
| RPT-M01 | P1 | Nilai historis dari LEGER SMT 1–6 + bank deskripsi dari CAPAIAN SMT n, per file jurusan × angkatan | Mode Periksa lalu Simpan; baris bermasalah masuk daftar perbaikan; selisih rata-rata dengan leger = 0 | Pengaturan > Impor Rapor Lama (`settings/HistoryImportModal.jsx`): file, program (otomatis/pilih), semester, konfirmasi file UPDATE, tabel hasil per sheet | tabel yang sudah ada (lihat atas) | `POST /api/rapor/history-import/` (`history_import.py`, `sync_views.HistoryImportView`, khusus operator) | `test_history.py` (10 test data buatan) + `RealHistoryTests` (file asli) | Selesai |

Aturan:
- Mapel LEGER dipasangkan dengan nama lengkap di CAPAIAN menurut **urutan** (kolom NO di CAPAIAN asli tidak rapi: 12, 13, 15
  ganda). Mapel dicari di Struktur Kurikulum (singkatan leger / nama), lalu di Mata Pelajaran LMS (nama / kode) dan dibuat di
  Struktur Kurikulum semester itu; mapel yang tidak ada di LMS = error (tabel mapel LMS tidak diubah). Kolom mapel yang kosong
  untuk semua siswa (mis. KK, KIK, PKL di semester 1) = tidak diajarkan, dilewati.
- Leger hanya berisi nama, jadi siswa dicocokkan lewat NISN dari sheet DATA PESERTA DIDIK di file yang sama (NISN kembar di
  file tidak dipakai), lalu nomor induk + nama, lalu nama persis (nama dipakai >1 siswa = error, kecuali hanya satu yang
  ada di rombel tahun itu). Siswa tidak ada di Buku Induk = error.
- Semester & rombel: semester (TA + Ganjil/Genap) dibuat bila belum ada, tanggal rapor diisi bila kosong. Rombel = rombel
  siswa-siswa itu di TA tersebut, lalu nama rombel (tanda baca diabaikan: X-RPL = X RPL), lalu dibuat baru; siswa yang belum
  punya rombel di TA itu dimasukkan. Semester ke-n rombel harus sama dengan nomor sheet; rombel Diajukan/Final ditolak.
- Sheet template dilewati dengan keterangan: TA di atas semester aktif (belum berjalan) atau hanya satu siswa bernilai.
- Tidak menimpa: nilai dari LMS/manual yang berbeda (dilaporkan "nilai lama dipertahankan"), bank deskripsi yang berbeda,
  kokurikuler/S-I-A/catatan yang sudah diisi, ekskul siswa yang sudah ada. Capaian siswa yang beda dari bank disimpan sebagai
  deskripsi editan agar teks rapor lama tetap persis; kokurikuler beda dari bank juga disimpan sebagai editan.
- Semua atau tidak sama sekali per file (ada error = tidak ada yang disimpan). File bernama "UPDATE ..." wajib dicentang
  konfirmasi Waka Kurikulum sebelum disimpan; file lain diberi catatan agar memakai file UPDATE jika ada.
- Pembanding: rata-rata nilai tersimpan (semua mapel Struktur Kurikulum semester itu) vs NILAI RATA-RATA leger per siswa,
  toleransi 10⁻⁶; yang berbeda ditampilkan per siswa.
- File asli `UPDATE [2025-2026] RAPOR RPL.xlsx`: LEGER SMT 1 & 2 (2025/2026, 26 siswa) masuk tanpa error dengan selisih
  rata-rata 0; LEGER SMT 3–6 dilewati (template: TA 2026/2027–2027/2028, satu baris contoh, tanggal rapor 19 Desember 2025).
- LEGER PKL diimpor lewat tab PKL (3a); nomor ijazah & nomor surat LEGER NILAI lewat tab Kelulusan > Impor Nomor (3b).

### Analisis & Remedial (2e)

Tanpa migrasi baru: memakai `rpt_grade_history` dan `rpt_school_profile.remedial_max_score` (sudah ada sejak `0002_tahap2`).
Keputusan user: remedial hanya MEMBACA asesmen LMS — tombol "Buat asesmen remedial di LMS" (PRD H05) tidak dibuat; guru
mengatur remedial di asesmen LMS (KKM + jumlah remedial), rapor menarik hasilnya.

| ID | Priority | Requirement | Acceptance Criteria | Frontend | Database | Backend/API | Testing | Status |
|----|----------|-------------|---------------------|----------|----------|-------------|---------|--------|
| RPT-H04 | P2 | Analisis nilai per rombel: rata-rata kelas per mapel, sebaran predikat, nilai tertinggi | Angka sama dengan leger; bisa diunduh | Tab Analisis & Remedial (`analysis/AnalysisTab.jsx`): kartu angka, tabel per mapel (rata-rata, tertinggi + siapa, terendah, jumlah per predikat, belum bernilai), peringkat (nilai sama = peringkat sama), Unduh Analisis | — (dihitung dari `grades.sheet`, sama dengan leger) | `GET /api/rapor/analysis/`, `.../analysis/export/` (`analysis.py`; akses = leger) | `test_analysis.test_analysis_matches_leger_and_export` (rata-rata siswa = leger), `test_rank_ties` | Selesai |
| RPT-H05 | P2 | Daftar siswa perlu remedial (predikat terendah) | Hanya siswa terkait | Panel Remedial: per mapel siswa berpredikat terendah + status tiap asesmen LMS yang dihitung (Tuntas / Bisa remedial / Belum tuntas, nilai awal → akhir, KKM, remedial ke-, sisa), riwayat penggantian | — | `GET /api/rapor/remedial/` (guru mapel: mapelnya saja; `analysis.remedial_list`, `grades.lms_details`) | `test_remedial_list` | Selesai (tanpa membuat asesmen di LMS, keputusan user) |
| RPT-H06 | P2 | Nilai remedial dari LMS menggantikan nilai lama dengan batas maksimal sekolah | Nilai lama tetap tersimpan di riwayat | Tombol "Tarik nilai remedial" per mapel (= tarik nilai mapel itu); isian "Batas nilai remedial" di Pengaturan > Data Sekolah | `rpt_grade_history` (alasan `remedial`), `rpt_audit_log` (aksi `remedial`) | `grades.pull_lms`: nilai = `remedial_score(nilai sebelum remedial, nilai akhir LMS, batas)` | `test_remedial_replaces_score_and_keeps_history`, `test_remedial_cap_and_failed_remedial`, `test_override_not_replaced`, `PureTests.test_remedial_score` | Selesai |

Aturan nilai remedial (`grades.remedial_score`):
- Nilai sebelum remedial = rumus bobot mapel dari nilai pengerjaan PERTAMA tiap asesmen (`final_result.first_score`); nilai
  akhir LMS = rumus bobot dari `final_score` (lulus remedial = KKM, gagal = nilai terbaik).
- Nilai rapor = max(nilai sebelum remedial, min(nilai akhir, batas)); batas kosong = nilai akhir apa adanya. Siswa tanpa
  remedial tidak terkena batas. Nilai tidak pernah turun karena remedial.
- Berlaku di setiap "Tarik nilai dari LMS" (tab Nilai maupun tombol remedial), jadi tarik ulang tidak melepas batas. Riwayat
  dicatat hanya saat nilai berubah karena remedial (tarik ulang tidak menggandakan). Nilai yang diubah manual guru tidak ditimpa.
- Mapel tanpa rumus bobot (diisi manual) tidak ditarik; nilainya diubah guru di tab Nilai.

## Tahap 3

Dikerjakan per langkah: **3a PKL** (selesai) → **3b Kelulusan & transkrip/SKL** (selesai) → **3c Kenaikan kelas & alumni** (selesai) →
**3d Cetak Buku Induk + pas foto** (selesai). Migrasi `0003_tahap3_pkl` (hanya menambah tabel `rpt_pkl_*` + pilihan sumber nilai
"pkl" di `rpt_report_grade.source`, bisa di-rollback).

### PKL (3a)

| ID | Priority | Requirement | Acceptance Criteria | Frontend | Database | Backend/API | Testing | Status |
|----|----------|-------------|---------------------|----------|----------|-------------|---------|--------|
| RPT-E01 | P1 | Data PKL per siswa: tempat, tanggal mulai-selesai, instruktur DUDI, guru pembimbing | Tersimpan per siswa per semester; pembimbing boleh guru tanpa akun | Tab PKL (`pkl/PklTab.jsx`, `PklStudentModal.jsx`) | `rpt_pkl_placement` (unik siswa+semester; `mentor` akun guru atau `mentor_name`) | `GET/PUT /api/rapor/pkl/`, `.../pkl/class-groups/` (`pkl.py`) | `test_pkl.test_save_and_sheet`, `test_validation_and_lock` | Selesai |
| RPT-E02 | P1 | Nilai per tujuan pembelajaran PKL + deskripsi otomatis per predikat, rata-rata | Jumlah TP dinamis per program; rata-rata = rata-rata TP terisi; deskripsi bisa diedit per siswa | Pengaturan > TP PKL (`settings/PklObjectivesPanel.jsx`); kolom TP di tab PKL | `rpt_pkl_objective`, `rpt_pkl_description`, `rpt_pkl_grade` | `GET/POST/PUT/DELETE /api/rapor/pkl-objectives/`; `POST .../pkl/copy/` (rata-rata -> nilai mapel PKL, sumber `pkl`) | `test_objectives_settings`, `test_copy_average_to_subject` | Selesai |
| RPT-E03 | P1 | Ketidakhadiran & catatan PKL, cetak Rapor PKL, impor/ekspor Leger PKL | Tata letak sama dengan sheet RAPOR PKL / LEGER PKL lama | Cetak `/cetak/rapor-pkl/:id` (`print/PklPrintPage.jsx` + `PklDocument.jsx`, kerangka bersama `PrintShell.jsx`); Impor/Unduh Leger PKL (`PklImportModal.jsx`); template cetak jenis "Rapor PKL" | — | `.../pkl/print/` (`pkl_print.py`), `.../pkl/export/`, `.../pkl/import/` (`pkl_excel.py`); template `rapor_pkl` di `printing.DEFAULTS` | `test_export_import_round_trip`, `test_import_creates_objectives_and_rejects_template`, `test_print_and_template`, `RealPklTests` | Selesai |

Aturan PKL:
- Akses: pengelola rapor & pimpinan melihat semua; wali kelas & admin mengisi semua; guru pembimbing (akun di penempatan)
  hanya melihat & menilai siswa bimbingannya (nilai, S/I/A, catatan), tidak bisa mengubah penempatan/pembimbing, tidak
  mengunduh leger. Kunci rapor rombel-semester (Diajukan/Final) berlaku.
- Impor: kolom dikenali dari judul, siswa lewat nama anggota rombel, TP lewat urutan; jika program belum punya TP, TP dan
  deskripsinya dibuat dari sheet CAPAIAN PKL. Deskripsi yang sama dengan teks otomatis tidak disimpan sebagai editan. Sheet
  yang baru berisi satu baris contoh (template) ditolak. Semua atau tidak sama sekali.
- Salin ke nilai rapor: rata-rata dibulatkan (87,5 -> 88), nilai mapel dari sumber lain tidak ditimpa.
- File contoh: LEGER PKL masih template (hanya baris contoh) sehingga ditolak dengan pesan (`RealPklTests`).

### Kelulusan, Transkrip & SKL (3b)

Migrasi `0004_tahap3_graduation` (hanya menambah tabel `rpt_graduation`, bisa di-rollback ke `0003_tahap3_pkl`).
Format nomor & narasi SKL = isian Template Cetak (jenis `transkrip_rapor`, `transkrip_nilai`, `skl`), tanpa kolom baru.

| ID | Priority | Requirement | Acceptance Criteria | Frontend | Database | Backend/API | Testing | Status |
|----|----------|-------------|---------------------|----------|----------|-------------|---------|--------|
| RPT-D05 | P2 | Status kelulusan Lulus / Tidak Lulus | Tampil di SKL (yang tidak berlaku dicoret) | Tab Kelulusan (`graduation/GraduationTab.jsx`): status per siswa, Isi sekaligus | `rpt_graduation.status` | `GET/PUT /api/rapor/graduation/` (`graduation.py`) | `test_save_and_permissions`, `test_print_documents` | Selesai (Naik/Tidak Naik = 3c) |
| RPT-F02 | P2 | Leger Tabulasi Nilai (SMT 1–n + RATA2 per mapel) | Rata-rata hanya dari semester yang ada nilainya | Tombol Unduh Leger Tabulasi; rincian per siswa (`GraduationDetailModal.jsx`) | — (dihitung dari `rpt_grade`) | `GET .../graduation/export/` (`graduation_excel.py`, sheet LEGER NILAI: nomor, nilai, RATA-RATA, ekskul, S/I/A per semester) | `test_export_and_import_numbers`, `test_final_scores_and_averages` | Selesai |
| RPT-F03 | P2 | Nomor ijazah, transkrip, SKL, tanggal lulus per siswa | Digenerate berurutan atau diisi manual | Kolom isian di tabel; Buat nomor berurutan; Impor Nomor (`GraduationImportModal.jsx`) | `rpt_graduation` (nomor unik per sekolah) | `POST .../graduation/numbers/`, `POST .../graduation/import/` | `test_generate_numbers`, `PureTests.test_format_number`, `RealGraduationTests` | Selesai |
| RPT-F04 | P2 | Nilai akhir per mapel = rata-rata semester (2 desimal, koma) | 85,83 | Transkrip Nilai, SKL, rincian | — | `graduation.transcript` | `test_final_scores_and_averages` (85,83) | Selesai |
| RPT-G02 | P1 | Cetak Transkrip Rapor, Transkrip Nilai, SKL per siswa / rombel | Tata letak sheet TRANSKRIP RAPOR / TRANSKRIP NILAI | `/cetak/transkrip-rapor|transkrip-nilai|skl/:id` (`print/GraduationPrintPage.jsx`, `GraduationDocuments.jsx`) | — | `GET .../graduation/print/?kind=` (`graduation_print.py`) | `test_print_documents` | Selesai (uji tampilan di browser dengan DB demo) |

Aturan kelulusan:
- Nilai per semester = nilai rapor lewat semester ke-n kurikulum; semester ulangan memakai tahun ajaran terbaru. Mapel =
  seluruh Struktur Kurikulum jurusan semester 1..akhir (yang tidak diajarkan tetap tampil kosong).
- Nilai akhir tanpa pembulatan, dicetak 2 desimal berkoma; Rata Rata Transkrip Rapor dibulatkan (format "0" file lama);
  rata-rata keseluruhan = rata-rata nilai akhir mapel (rumus LEGER NILAI).
- Label tahun ajaran transkrip dihitung dari tahun masuk (buku induk, atau tahun rombel dikurangi tingkat).
- Akses: lihat = pengelola, pimpinan, wali kelas rombel; status = wali kelas, admin, Waka Kurikulum; tanggal, nomor,
  impor, buat nomor = admin & Waka Kurikulum. Data kelulusan, Transkrip Nilai & SKL hanya rombel tingkat akhir;
  Transkrip Rapor semua rombel.
- Format nomor: `{urut}` (3 digit, wajib), `{bulan}`, `{bulan_romawi}`, `{tahun}` dari tanggal dokumen; nomor ijazah manual / impor.
  Narasi SKL boleh memakai `{sekolah}`, `{npsn}`, `{tahun_ajaran}`, `{tanggal_lulus}`.
- Impor LEGER NILAI: hanya NOMOR IJAZAH & NOMOR SURAT (+ tanggal di judul untuk yang kosong); nomor surat juga mengisi
  nomor transkrip yang kosong. File contoh = template (satu baris 999 / NJ/SMK) sehingga ditolak.
- Dokumen bertanda DRAF jika status kelulusan belum ditetapkan (Transkrip Rapor tidak).

### Kenaikan kelas & alumni (3c)

Migrasi `0005_tahap3_promotion` (tabel baru `rpt_promotion` + dua kolom kriteria di `rpt_school_profile`; rollback ke
`0004_tahap3_graduation`). Keputusan user 18 Des 2026: modul Rapor TIDAK mengubah akun/kelas LMS.

| ID | Priority | Requirement | Acceptance Criteria | Frontend | Database | Backend/API | Testing | Status |
|----|----------|-------------|---------------------|----------|----------|-------------|---------|--------|
| RPT-D05 | P2 | Status kenaikan Naik / Tidak Naik | Diisi wali kelas, tampil di Hasil Belajar (yang tidak berlaku dicoret) | Tab Kenaikan Kelas (`promotion/PromotionTab.jsx`) | `rpt_promotion` (siswa + rombel unik, keputusan, rombel tujuan, catatan rapat) | `GET/PUT /api/rapor/promotion/` (`promotions.py`) | `test_decisions_suggest_and_process`, `test_permissions` | Selesai |
| RPT-H07 | P2 | Kriteria kenaikan dapat diatur | Siswa tidak memenuhi ditandai "Ditinjau rapat" | Pengaturan > Data Sekolah (2 isian); kolom Saran + alasan | `rpt_school_profile.promotion_max_low_subjects`, `.promotion_max_absent` | `promotions.suggestion`; `POST .../promotion/suggest/` (yang memenuhi -> Naik) | `test_suggestions_from_criteria` | Selesai |
| RPT-H08 | P2 | Proses kenaikan ke rombel tahun berikutnya | Riwayat rombel lama tetap | Tombol Proses ke {tahun} (`PromotionProcessModal.jsx`, pratinjau dulu) | `rpt_class_member` (baris baru, lama tidak diubah) | `POST .../promotion/process/` (`dry_run`) | `test_decisions_suggest_and_process` | Selesai (akun LMS lewat Tahun Ajaran Baru + "Ambil dari Rapor") |
| RPT-H09 | P2 | Siswa lulus menjadi alumni | Data tetap di buku induk, bisa dicari | Tombol Jadikan Alumni di tab Kelulusan | `rpt_student.status = lulus` | `POST .../graduation/alumni/` | `test_hold_back_list_and_alumni` | Selesai |
| RPT-G02 | P1 | Cetak Hasil Belajar (sheet HASIL BELAJAR) | Nilai per semester, ekskul, ketidakhadiran, kenaikan/kelulusan | `/cetak/hasil-belajar/:id` (`HasilBelajarDocument`); tombol di Kenaikan & Kelulusan | — | `GET .../graduation/print/?kind=hasil-belajar` | `test_hasil_belajar_print` | Selesai (uji tampilan di browser dengan DB demo) |

Aturan kenaikan:
- Predikat terendah = predikat skala nilai paling rendah (Pengaturan > Predikat), dihitung dari rapor semester Genap;
  alpa = Ganjil + Genap. Kriteria kosong = tidak dipakai. Saran tidak disimpan; keputusan tetap diisi manusia.
- Rombel tujuan bawaan: Naik = tingkat berikutnya, Tidak Naik = tingkat sama, jurusan sama di tahun berikutnya; nama
  yang tingkatnya diganti diutamakan ("X-RPL" -> "XI-RPL"), selain itu satu-satunya kandidat.
- Keputusan: wali kelas rombel, admin, Waka Kurikulum. Terapkan saran, proses, alumni: admin & Waka Kurikulum.
  Rombel tingkat akhir memakai tab Kelulusan.
- Proses melewati siswa yang sudah punya rombel di tahun berikutnya (aman diulang).
- Menu LMS Tahun Ajaran Baru: tombol "Ambil dari Rapor" (fitur `rapor` menyala) mencentang tinggal kelas untuk siswa
  Tidak Naik / Tidak Lulus yang terhubung ke akun LMS (`GET .../promotion/hold-back/?year=`, hanya dibaca).

### Buku Induk & pas foto (3d)

Migrasi `0006_tahap3_photo` (hanya menambah kolom `rpt_student.photo`; rollback ke `0005_tahap3_promotion`).

| ID | Priority | Requirement | Acceptance Criteria | Frontend | Database | Backend/API | Testing | Status |
|----|----------|-------------|---------------------|----------|----------|-------------|---------|--------|
| RPT-B05 | P2 | Pas foto 3×4 per siswa: satu per satu atau ZIP (nama file = NISN) | Dipotong 3:4; tanpa foto = kotak kosong; jumlah foto per rombel | Form siswa (`StudentPhotoCard.jsx`), tombol Unggah Foto (ZIP) (`PhotoImportModal.jsx`, Periksa -> Simpan), kolom Foto, jumlah foto saat rombel dipilih | `rpt_student.photo` (JPEG 450×600, nama acak) | `GET/POST/DELETE /api/rapor/students/{id}/photo/`, `POST .../students/photo-import/`, `GET .../students/photo-summary/?year=` (`photos.py`) | `test_buku_induk.PhotoTests` | Selesai |
| RPT-B06 | P2 | Tombol "Rapor" per siswa di Buku Induk: semua rapor semesternya, sekali klik ke halaman cetak | Hanya semester bernilai; `can_open` = aturan halaman cetak | `StudentReportsModal` -> `/cetak/rapor/:id?term=&siswa=` | — | `GET /api/rapor/students/{id}/reports/` (`student_reports.py`) | `test_trend` (`test_report_list`, `test_report_list_access_matches_print`) | Selesai |
| RPT-B04 | P2 | Status siswa: aktif, mutasi masuk/keluar, lulus, keluar | Siswa nonaktif tidak muncul di leger semester berjalan | Pilihan Status di form siswa; Mutasi keluar / Keluar memunculkan Tanggal keluar + Keterangan (alasan / sekolah tujuan); kolom Status menampilkan "sejak {tanggal}" | `rpt_student.left_date`, `left_note` (migrasi `0007_tahap3_student_status`) | `grades.members_of(group, term)` / `whole_year=True` (`enrolled_until`, `present_in`) dipakai nilai, leger, tarik LMS, data wali kelas, PKL, validasi, analisis, kenaikan, kelulusan | `test_student_status.py` | Selesai |
| RPT-G02 | P1 | Cetak Buku Induk (sheet BUKU INDUK) | A. Keterangan Siswa, B. Orang Tua/Wali, C. Perkembangan Siswa, pas foto, tanda tangan Kepala Sekolah | `/cetak/buku-induk/:id` (`BukuIndukDocument`), tombol saat rombel dipilih di tab Buku Induk | — | `GET /api/rapor/buku-induk/print/?kind=buku-induk` (`buku_induk_print.py`) | `test_buku_induk.BukuIndukPrintTests` | Selesai (diuji tampilan di browser dengan DB demo; PDF 1 halaman per siswa) |
| RPT-G02 | P1 | Cetak Cover Buku Induk (sheet COVER BUKU INDUK) | Judul, jenjang, nama sekolah, kelas, kementerian | `/cetak/cover-buku-induk/:id` (`CoverDocument`) | — | `GET .../buku-induk/print/?kind=cover` | `test_cover_uses_school_level_and_template` | Selesai (diuji tampilan di browser dengan DB demo; PDF 1 halaman per siswa) |

Aturan status siswa (RPT-B04, migrasi `0007_tahap3_student_status`: hanya menambah kolom `left_date` & `left_note`,
rollback ke `0006_tahap3_photo`):
- Siswa berstatus Mutasi keluar / Keluar tidak dimuat di semester yang belum berakhir saat ia keluar (Ganjil berakhir
  31 Desember, Genap 30 Juni; sama dengan rentang tarik nilai). Semester sebelumnya tetap memuatnya, jadi leger & rapor
  lama tidak berubah. Tanggal keluar kosong = hari ini (hilang dari semester berjalan saja).
- Kenaikan kelas & kelulusan memakai akhir tahun ajaran (30 Juni): siswa yang keluar di tahun itu tidak dinaikkan /
  diluluskan. Lulus & Mutasi masuk tetap dimuat. Buku Induk, Cover, dan daftar anggota rombel tetap memuat semua.
- Tanggal & keterangan keluar dikosongkan otomatis bila status diganti ke selain Mutasi keluar / Keluar. Akun LMS
  tidak diubah (keputusan 18 Des 2026).

Aturan:
- Foto diperiksa isinya (Pillow), diputar sesuai EXIF, dipotong tengah ke 3:4, disimpan JPEG; maks. 10 MB per foto,
  ZIP maks. 100 MB / 1000 file. File lama dihapus saat diganti, dihapus, atau siswanya dihapus. Path file tidak dikirim.
- ZIP: folder & file bawaan macOS diabaikan; nol di depan NISN yang hilang tetap cocok; NISN dipakai dua siswa, siswa
  yang sama dua kali, atau bukan gambar = dilewati dan dilaporkan; yang cocok disimpan (bukan semua-atau-tidak).
- Melihat foto & mencetak buku induk = admin dan wali kelas (data pribadi); unggah/hapus = admin.
- Kota & tanggal tanda tangan = kota tanda tangan + tanggal diterima (rumus sheet lama); Kepala Sekolah = yang menjabat
  pada tanggal itu, cadangan yang menjabat hari ini. Isian kosong dicetak "-". Kotak foto (tidak ada di sheet lama)
  diletakkan di kiri tanda tangan.
- Kepala Sekolah tidak perlu diketik di Rapor: bila Penanda Tangan berperiode tidak mencakup tanggal dokumen, dipakai
  pimpinan aktif LMS berjabatan sama (Pengaturan Pembelajaran > Monitoring > Akses Pimpinan; nama & NIP akun guru,
  label nomor = label nomor pegawai Template Cetak rapor semester). Berlaku untuk semua dokumen rapor
  (`services.signatory_on` / `lms_signatory`, `GET /api/rapor/signatories/from-lms/`, `test_buku_induk.LmsSignatoryTests`).
  Wali kelas & guru pembimbing sejak awal memakai nama & NIP akun LMS.
- Cover: {jenjang}/{singkatan_jenjang} dari jenjang sekolah; logo = logo Data Sekolah rapor. Semua teks (judul, judul
  bagian A-C, tulisan kotak foto, kementerian) = Template Cetak "Buku Induk" / "Cover Buku Induk". Batas ukuran huruf
  template dinaikkan ke 8-20 pt (cover memakai 12 pt, judul 18 pt di sheet lama).

## Catatan uji dengan file asli

File contoh berisi data pribadi siswa sehingga **tidak di-commit**; disimpan di luar repo
(`Documents\rapor-sample\`). Test yang membacanya otomatis dilewati kecuali folder diberikan:

```
set RAPOR_SAMPLE_DIR=C:\Users\<nama>\Documents\rapor-sample
python manage.py test apps.rapor
```

- `test_students.RealSampleTests`: sheet X-RPL `DATA PESERTA DIDIK SMKNJ.xlsx` terbaca 24 kolom, kembar =
  NISN 0100000132 (2 siswa), NISN 0100000536 (2 siswa), nomor induk 9925 (3 siswa: `9925/025.102`,
  `9925/025.103`, `9925/025.104`). Sheet "DATA PESERTA DIDIK" di file rapor juga terbaca sama.
- `test_leger.RealLegerTests`: nilai X-RPL diambil dari LEGER SMT 2, kurikulum dibentuk dari judulnya, lalu
  ekspor dibandingkan: judul kolom baris 8–9 dan sel gabungan identik, nama & NILAI RATA-RATA tiap siswa sama
  (selisih < 10⁻⁷; Excel menyimpan 8 desimal), format tanggal rapor sama.

Aturan yang ditemukan dari file asli (dibuat umum, tanpa nama sekolah di kode):
- Nomor induk ditulis `nomor/kode.urut`, mis. `9924/024.085`. **Yang unik adalah teks LENGKAPNYA**: bagian sebelum
  garis miring dipakai banyak siswa (`9924/024.085`, `9924/024.088`, `9924/025.001` = tiga siswa). Kembar dicek dari
  teks lengkap (spasi & huruf besar/kecil diabaikan, `students.nis_key`). Anggapan lama "nomor utama = sebelum /" salah.
- Judul "NOMOR TELEPON" muncul tiga kali; kolom sesudah data orang tua / wali = telepon orang tua / wali.
- `-` = kosong; "Anak ke-" bernilai `0` = belum diisi; jenis kelamin "Laki" = L.
- Leger lama menentukan predikat rata-rata dengan `>79` / `>49`, jadi rata-rata 79,5 masuk predikat di atasnya
  (`leger.predicate_for_average`). Rata-rata diekspor tanpa pembulatan dengan format tampilan `0`, seperti aslinya.
- Baris nomor kolom (baris 10) di ekspor menomori semua kolom; di file lama penomoran berhenti di kolom AN.

## Batasan yang diketahui

- Asesmen yang ditarik = asesmen terbit dengan tenggat di dalam semester (Ganjil Juli–Desember, Genap
  Januari–Juni). Jika sekolah memakai tanggal semester lain, perlu kolom tanggal di `rpt_academic_year`
  (migrasi tambahan).
- Tarik nilai butuh rombel yang dihubungkan ke kelas LMS dan siswa yang terhubung ke akun LMS.

## Tahap 4: audit, verifikasi, rilis

Dikerjakan per langkah: **4a Audit perubahan nilai** (selesai) → **4b Kode & QR verifikasi + halaman verifikasi
publik** (H10–H12, selesai) → **4c Rilis rapor ke akun siswa** (G04, selesai). Tahap 4 lengkap.

| ID | Priority | Requirement | Acceptance Criteria | Frontend | Database | Backend/API | Testing | Status |
|----|----------|-------------|---------------------|----------|----------|-------------|---------|--------|
| RPT-G05 | P3 | Audit log semua perubahan nilai setelah diajukan | Tampil siapa, kapan, nilai lama → baru | Panel "Riwayat Perubahan Nilai" di tab Status & Validasi (`status/GradeChangesPanel.jsx`) | `rpt_grade_history` yang sudah ada (tanpa migrasi), alasan manual / reset / lms / import / pkl / remedial | `grades.was_submitted`, `grades.track_change` di `save_records`, `pull_lms`, `pkl.copy_to_report`; `grade_changes` di `GET /api/rapor/report-status/` (300 terbaru + total) | `test_audit.py`, `test_pkl.test_copy_after_submission_logged` | Selesai |
| RPT-H10 | P3 | QR verifikasi + kode verifikasi pada SKL dan Transkrip Nilai | Setiap dokumen terbit punya kode unik | QR + kode di kiri tanda tangan Kepala Sekolah (`print/VerificationMark.jsx`) di Rapor Semester, Rapor PKL, Hasil Belajar, Transkrip Nilai, SKL | `rpt_document_issue` (migrasi `0008_tahap4_documents`) | `documents.attach` di endpoint cetak (`report-print`, `pkl/print`, `graduation/print`) | `test_documents.py`, `test_graduation.test_print_documents` | Selesai |
| RPT-H11 | P3 | Halaman verifikasi publik (ramah HP) | Tanpa login; tidak menampilkan nilai atau alamat | `/verifikasi/:kode` & `/verifikasi` (ketik kode) (`VerifyDocumentPage.jsx`) | identitas DISALIN saat terbit | `GET /api/rapor/verify/{kode}/` (tanpa login, 30/menit per IP, `documents.public_data`) | `test_public_verify_shows_identity_without_scores`, `test_identity_is_snapshot` | Selesai |
| RPT-H12 | P3 | Dokumen dicabut / diterbitkan ulang ditandai tidak berlaku | Pemindaian dokumen lama = "Tidak berlaku" | Tab Dokumen Terbit (`documents/DocumentsTab.jsx`): cari, jenis, status, tombol Cabut + alasan | `revoked_at`, `revoked_reason`, `replaced_by` | `GET /api/rapor/documents/`, `POST .../documents/{id}/revoke/` | `test_revoke_and_reissue`, `test_final_report_code_stable_until_content_changes` | Selesai |
| RPT-G04 | P3 | Rilis rapor ke akun siswa/orang tua + QR verifikasi | QR membuka halaman verifikasi | Tombol Rilis ke siswa / Tarik rilis di Status & Validasi; menu siswa "Rapor Saya" (`siswa/MyReportsPage.jsx`) -> `/cetak/rapor-saya` (`MyReportPrintPage.jsx`, QR sama dengan cetakan sekolah) | `rpt_report_status.released_at`, `released_by` (migrasi `0009_tahap4_release`) | `action: release/withdraw` di `POST /api/rapor/report-status/` (`report_status.set_released`); `GET /api/rapor/my-reports/`, `.../my-reports/print/` (`my_report_views.py`) | `test_release.py` | Selesai |

Kop surat dokumen kelulusan (19 Des 2026): Template Cetak SKL, Transkrip Nilai, Transkrip Rapor, Hasil Belajar punya
`letterhead_mode` (print = kop dari Kop Surat Monitoring, paper = kertas sudah berkop dengan ruang kosong
`letterhead_space` mm, none) — bawaan SKL & Transkrip Nilai "print"; bisa diganti per cetak di bilah atas (?kop=).
Halaman cetak memperingatkan bila dokumen 1 halaman (selain Transkrip Rapor) melebihi kertas. Ukur di DB demo
20 mapel: A4 11 pt tanpa kop muat; dengan kop perlu F4 (muat) atau huruf/margin lebih kecil.

## Tahap 5: dua versi nilai (Nilai Murni & Nilai Rapor Resmi)

Kebutuhan: `docs/PRD-rapor.md` bagian I. Migrasi `apps/rapor/migrations/0010_dua_versi_nilai.py` (aditif: 4 kolom baru
di `rpt_grade` + tabel `rpt_conversion_rule`; data lama diisi nilai resmi = nilai murni; rollback `migrate rapor 0009`).
Logika di `apps/rapor/conversion.py` (fungsi murni `apply_steps`/`clean_steps` + `RuleBook`, `recompute`, `set_manual`).
Parameter `?versi=resmi|murni` dipakai endpoint cetak/ekspor (bawaan resmi; nilai lain = 400).

| ID | Priority | Requirement | Acceptance Criteria | Frontend | Database | Backend/API | Testing | Status |
|----|----------|-------------|---------------------|----------|----------|-------------|---------|--------|
| RPT-I01 | P1 | Nilai murni + nilai resmi (sumber aturan/manual, alasan); aturan konversi per cakupan (sekolah/jenjang/jurusan/mapel): sama, batas minimal, skala, pembulatan, berangkai, berlaku mulai; bawaan "sama"; manual hanya Waka Kurikulum/admin + alasan; semua tercatat di log | 46→75 & 83→83 (batas 75/75); 50→85 (skala [0,100]→[70,100]); log siapa/kapan/lama→baru/alasan | Pengaturan > Aturan Konversi Nilai (`settings/ConversionRulesPanel.jsx`); modal nilai resmi manual di Leger (`leger/OfficialGradeModal.jsx`) | `rpt_grade.official_score`, `official_source`, `official_reason`, `official_base_score`; `rpt_conversion_rule` (school, scope, grade, program, subject, effective_from, order, kind, params JSON, created_by); log di `rpt_audit_log` (aksi `aturan_konversi`, `nilai_resmi_manual`) | `GET/PUT /api/rapor/conversion-rules/`, `POST .../delete/`, `POST .../preview/`, `POST .../recompute/`, `POST /api/rapor/official-grades/` (`clear` = kembali ke aturan) | `test_conversion.StepTests` (46→75, 83→83, 50→85, rangkaian, parameter salah), `ConversionTests` (bawaan sama, hak akses, cakupan & tanggal berlaku, log) | Selesai |
| RPT-I02 | P1 | Hitung ulang otomatis (nilai murni / aturan berubah), manual tetap + ditandai bila murni berubah; predikat & deskripsi per versi; rata-rata, leger, transkrip, SKL kedua versi | Manual tetap setelah aturan diubah & tercatat di log; rombel Diajukan/Final tidak berubah sampai dibuka kembali | Tanda ⚠ di Leger Berdampingan; pesan hasil hitung ulang | — | `ReportGrade.save()` → `conversion.refresh_official`; `recompute` saat aturan disimpan/dihapus dan saat rombel kembali ke Draf; `grades.sheet`, `leger.build`, `graduation.tabulation/score_rows` menerima `version` | `test_pure_change_recomputes_official`, `test_manual_override_kept_after_rule_change_and_logged`, `test_locked_report_not_recomputed_until_unlocked`, `test_predicate_and_description_per_version`, `test_tabulation_transcript_both_versions` | Selesai |
| RPT-I03 | P1 | Tab Aturan Konversi (CRUD + pratinjau); Leger Murni / Resmi / Berdampingan | Pratinjau murni→resmi sebelum disimpan; sel berbeda ditandai + selisih | `ConversionRulesPanel` (editor langkah, pratinjau dari server, nilai uji sendiri); `LegerTab` (pilihan tampilan, sel kuning = beda, merah = manual perlu ditinjau) | — | `GET /api/rapor/leger/?versi=` (sel berisi kedua nilai) | `test_leger_both_versions_and_exports`; `utils/rapor.test.js` (`compareCell`, `formatDiff`) | Selesai |
| RPT-I04 | P1 | Pilihan versi di semua dokumen cetak; murni = tanda air "DOKUMEN INTERNAL – BUKAN RAPOR RESMI" tanpa QR; ekspor xlsx e-Rapor selalu resmi | Cetak murni selalu bertanda air, resmi tidak; murni tidak membuat dokumen terbit/QR | `PrintShell` (`versionable`, `InternalWatermark`) dipakai rapor semester, rapor PKL, hasil belajar, transkrip rapor, transkrip nilai, SKL; halaman baru `/cetak/leger/:id` (`LegerPrintPage`); ekspor "Resmi" & "Murni (internal)" di Leger | — (versi murni tidak membuat `rpt_document_issue`) | `?versi=` di `reports/print`, `pkl/print`, `graduation/print`, `graduation/sheet`, `graduation/export`, `leger/export` (bawaan resmi; murni = judul & nama file INTERNAL) | `test_print_versions_watermark_flag_and_qr` (QR & jumlah dokumen terbit), `test_identity_rule_keeps_existing_document_codes`, `test_learning_result_print_versions`, `test_pkl_print_official_version`; `utils/rapor.test.js` (`needsInternalWatermark`) | Selesai |
| RPT-I05 | P1 | Guru mapel, wali kelas, Waka Kurikulum, admin lihat kedua versi; siswa hanya resmi; Analisis & Remedial pakai murni | Siswa tetap menerima resmi walau meminta murni | Rapor Saya tanpa pilihan versi | — | `my_report_views` selalu resmi; `analysis` membaca `score` (murni) | `test_student_sees_only_official`, `test_analysis_uses_pure_scores` | Selesai |

## Tahap 6: dasbor progres rapor

Tanpa migrasi (hanya membaca tabel yang ada). Logika `apps/rapor/progress.py`, API `progress_views.py`, tab pertama
"Dasbor Progres" (`pages/rapor/progress/`) yang hanya tampil bagi admin sekolah, Kepala Sekolah, Waka Kurikulum.

| ID | Priority | Requirement | Acceptance Criteria | Frontend | Database | Backend/API | Testing | Status |
|----|----------|-------------|---------------------|----------|----------|-------------|---------|--------|
| RPT-J01 | P2 | Ringkasan semester: % nilai, % data wali kelas, rombel per status, dirilis | Angka sama dengan pemeriksaan Status & Validasi; hanya pimpinan & admin | `ProgressTab` (kartu angka + bilah status), pilihan semester | — (baca `rpt_grade`, `rpt_semester_record`, `rpt_report_status`) | `GET /api/rapor/progress/?term=` | `test_progress.test_only_leaders_and_admin`, `test_counts_per_class_and_teacher` | Selesai |
| RPT-J02 | P2 | Per rombel & per guru mapel (paling tertinggal di atas), "Belum ada guru" | Penanggung jawab = guru struktur kurikulum / guru pengampu LMS | Kartu rombel (saring Semua / Belum lengkap / Siap diajukan / Final), daftar guru + rincian | — | sama | `test_counts_per_class_and_teacher`, `test_subject_without_teacher_listed`; `utils/rapor.test.js` (`classGroupMatches`, `progressTone`) | Selesai |
| RPT-J03 | P2 | Pengingat lewat Ruang Obrolan berisi rincian kekurangan | Yang sudah lengkap dilewati; ditolak saat "masuk sebagai" | Centang guru / wali kelas, "Pilih yang belum lengkap", `RemindModal` | `chat_message` (pesan biasa) | `POST /api/rapor/progress/remind/` (`term`, `users`, `message`) | `test_remind_sends_details_and_skips_complete`, `test_remind_validation`; `incompleteRecipients`, `remindSummaryText` | Selesai |

## Tahap 7: tanda tangan & stempel digital

Migrasi `0011_tanda_tangan_digital` (aditif: tabel `rpt_signature_image`; rollback `migrate rapor 0010`). Logika
`apps/rapor/signatures.py` (olah gambar dengan Pillow + tempel ke data cetak), API `signature_views.py`, panel
Pengaturan > Tanda Tangan & Stempel (`settings/SignaturesPanel.jsx`), ruang tanda tangan bersama
`print/SignatureSpace.jsx`.

| ID | Priority | Requirement | Acceptance Criteria | Frontend | Database | Backend/API | Testing | Status |
|----|----------|-------------|---------------------|----------|----------|-------------|---------|--------|
| RPT-K01 | P2 | Unggah tanda tangan per nama + stempel sekolah; latar putih transparan, tepi dipotong; ganti/nonaktif/hapus | SVG/bukan gambar ditolak; file lama dihapus | `SignaturesPanel` (saran nama dari Kepala Sekolah LMS, Penanda Tangan, wali kelas; pratinjau berlatar kotak-kotak) | `rpt_signature_image` (school, kind, name, image, is_active, uploaded_by); file dihapus lewat `post_delete` | `GET/POST /api/rapor/signature-images/`, `PATCH/DELETE .../{id}/`, `GET .../{id}/image/` | `test_signatures` (`test_only_admin_uploads`, `test_background_removed_and_trimmed`, `test_rejects_non_image_and_requires_name`, `test_reupload_replaces_and_deletes_old_file`, `test_suggested_names`, `test_image_file_view`) | Selesai |
| RPT-K02 | P2 | Tempel otomatis di blok tanda tangan bernama sama + stempel di blok Kepala Sekolah, semua dokumen resmi | Tinggi blok tetap | `SignatureSpace` di `ReportDocument`, `PklDocument`, `GraduationDocuments`, `BukuIndukDocuments` | — | `signatures.attach` di cetak rapor, PKL, kelulusan, buku induk, Rapor Saya (gambar sebagai data URI) | `test_printed_on_official_only_and_codes_unchanged`, `test_inactive_not_printed` | Selesai |
| RPT-K03 | P2 | Tidak di versi murni; kode verifikasi tidak berubah | — | — | — | ditempel setelah `documents.attach` | `test_printed_on_official_only_and_codes_unchanged` | Selesai |

## Tahap 8: grafik perkembangan nilai siswa

Tanpa migrasi. Logika `apps/rapor/trend.py`; grafik garis tanpa pustaka `components/charts/LineChart.jsx` (warna
hijau brand + ungu, lolos uji buta warna; lebar mengikuti layar, tombol Tabel), isi bersama
`pages/rapor/trend/TrendView.jsx`, fungsi murni `utils/trend.js`.

| ID | Priority | Requirement | Acceptance Criteria | Frontend | Database | Backend/API | Testing | Status |
|----|----------|-------------|---------------------|----------|----------|-------------|---------|--------|
| RPT-L01 | P2 | Grafik per siswa dari Buku Induk: rata-rata & peringkat per semester, perubahan, mapel terbaik, nilai per mapel, pembanding mapel | Hanya pimpinan, admin, wali kelas siswa itu | Tombol grafik di daftar Buku Induk (`can_view_grades`) -> `TrendModal` | — (baca `rpt_grade`, termasuk Impor Rapor Lama) | `GET /api/rapor/students/{id}/trend/?versi=` | `test_trend.test_semesters_subjects_and_rank`, `test_access`; `utils/trend.test.js` | Selesai |
| RPT-L02 | P2 | Pilihan versi resmi / murni untuk staf | Versi tidak dikenal = 400 | Pilihan "Versi nilai" di modal | — | `conversion.clean_version` | `test_versions` | Selesai |
| RPT-L03 | P2 | "Perkembangan Nilaiku" di Rapor Saya: hanya rapor dirilis, selalu resmi | Murni diabaikan | `MyReportsPage` | — | `GET /api/rapor/my-reports/trend/` | `test_student_sees_released_official_only` | Selesai |

## Arsip rapor lama (22 Des 2026)

- Migrasi `0012_arsip_rapor_lama`: `Curriculum.academic_year` (sejak 0013 selalu terisi, lihat RPT-A09) dan
  tabel `rpt_report_archive` (tanggal rapor & wali kelas per rombel x semester). Baca struktur lewat `grades.curricula_for`,
  tanggal rapor lewat `services.report_date_of`. Rapor berarsip dicetak tanpa tanda DRAF.
- Wali kelas rombel lama terisi otomatis saat impor (`history_import.link_homeroom`): akun guru aktif dengan nomor pegawai & nama
  yang sama dengan arsip; yang sudah diisi tidak diganti.
- Tahun ajaran & kelas mengikuti angkatan di NAMA FILE (`[2024-2025] RAPOR DKV 2.xlsx`), karena judul sheet sering masih template.
- `python manage.py import_rapor_history <folder> --school <kode> [--save] [--create-subjects] [--round-scores] [--warnings]`:
  file UPDATE didahulukan; tanpa `--save` hanya memeriksa. API: `create_subjects`, `round_scores` (belum ada di form impor).
- Buku Induk: siswa dari akun LMS yang nomor induknya kosong / berisi NISN dicocokkan lewat nama, jadi tidak tercatat dua kali.
- Alamat di rapor kini memuat jalan (`SchoolProfile.address`).
- Rapor arsip tanpa baris status dianggap **Final (terkunci)** (`locks.status_of`, `locks.state_map`), termasuk bagi aturan
  konversi nilai. Admin bisa Buka kunci (alasan tercatat; cetakan jadi DRAF sampai divalidasi lagi); impor ulang tetap boleh.
- Cetak rapor satu siswa hanya meminta data siswa itu, jadi kode verifikasi teman sekelasnya tidak ikut terbit (`roster` =
  pilihan siswa, khusus staf). Catatan wali kelas berisi contoh template ("Catatan") dilewati saat impor.

## Struktur kurikulum & bank deskripsi per tahun ajaran (22 Des 2026)

Migrasi `0013_struktur_per_tahun`: `rpt_description_bank.academic_year` baru; struktur "berlaku" (tahun kosong) menjadi milik tahun
semester aktif; tahun lain yang sudah bernilai mendapat salinannya sendiri. Rollback `migrate rapor 0012`.

| ID | Priority | Requirement | Acceptance Criteria | Frontend | Database | Backend/API | Testing | Status |
|----|----------|-------------|---------------------|----------|----------|-------------|---------|--------|
| RPT-A09 | P1 | Struktur & kalimat capaian terpisah per tahun ajaran; salin dari tahun lain; terkunci selama ada rapor Final yang memakainya | Mengubah tahun baru tidak mengubah rapor tahun lama; salin aman diulang, tidak menimpa, melewati yang Final | `settings/StructureYearBar.jsx` di Struktur Kurikulum & Bank Deskripsi | `rpt_curriculum.academic_year`, `rpt_description_bank.academic_year` | `?academic_year=` di `/api/rapor/curricula/` & `/descriptions/` (bawaan tahun aktif), `GET curricula/years/`, `POST curricula/copy-year/` (`from_year`, `to_year`); `services.final_groups`, `ensure_structure_editable`, `copy_year` | `test_structure_year.py`; `utils/rapor.test.js` | Selesai |

- `grades.curricula_for` & `description_lookup` memakai tahun ajaran semesternya. Transkrip: semester yang strukturnya belum diisi
  memakai struktur terbaru. Predikat, nama mapel, dan Template Cetak TIDAK per tahun.

## Tampilan baru Rapor & Buku Induk (22 Des 2026)

| ID | Priority | Requirement | Acceptance Criteria | Frontend | Database | Backend/API | Testing | Status |
|----|----------|-------------|---------------------|----------|----------|-------------|---------|--------|
| RPT-B07 | P2 | Buku Induk = daftar siswa + profil (Ringkasan, Rapor digital, Perkembangan, Biodata); menu Rapor berkelompok | Pindah siswa dengan ↑ ↓ / tombol panah; di HP profil menutupi daftar; membaca rapor digital tidak menerbitkan kode verifikasi | `RaporNav`, `students/StudentProfile`, `DigitalReport`, `CompletenessRing`, `StudentAvatar`; `utils/studentProfile.js` | — | `GET /api/rapor/report-print/?pratinjau=1` | `test_history.test_single_student_print_issues_one_code`; `utils/studentProfile.test.js` | Selesai |

- Menggantikan `StudentReportsModal` & `TrendModal`. Kelengkapan biodata tidak menghitung data wali & telepon rumah.
| RPT-C06 | P1 | Isi nilai gaya lembar kerja: Enter/panah pindah sel, tempel dari Excel (urutan atau nama), simpan otomatis, Urungkan, Kosong berikutnya, hitungan terisi | Isian salah ditandai dan tidak disimpan; nama kembar/tidak dikenal dilaporkan; rapor terkunci tidak bisa diketik | `grades/GradeGrid`, `hooks/useGradeDrafts`, `utils/gradeGrid.js` | — | `GET /api/rapor/grades/` + `state`; simpan `PUT` yang sama | `utils/gradeGrid.test.js`, `test_grades.test_access` | Selesai |
| RPT-B08 | P2 | Rapor Saya: ringkasan rata-rata & mapel naik/turun, pilih semester, rapor digital per mapel, Perkembangan, Simpan PDF | Hanya rapor yang dirilis & versi resmi; membaca di layar tidak menerbitkan kode; nama teman sekelas tidak dikirim | `siswa/MyReportsPage`, `students/ReportTimeline`, `DigitalReport` | — | `GET /api/rapor/my-reports/print/?pratinjau=1`; `predicates` di data cetak | `test_release.test_student_sees_only_released_own_report` | Selesai |
| RPT-B09 | P1 | Cetakan dari Rapor Saya = salinan digital: bertulisan SALINAN DIGITAL, tanpa gambar tanda tangan & stempel | Gambar tidak pernah dikirim ke akun siswa; nama pejabat & kode QR tetap sama dengan cetakan sekolah (mengubah RPT-K02) | `PrintShell` (`data.copy`) | — | `my-reports/print/` mengirim `copy` | `test_signatures.test_student_copy_has_no_signature_or_stamp` | Selesai |
| RPT-D05 | P2 | Wali Kelas: S/I/A & catatan diisi langsung di daftar (simpan otomatis), isi ekskul/catatan/0 hari untuk banyak siswa, kelengkapan, saring yang belum lengkap | Simpanan diantrekan satu per satu; isian salah ditandai merah; catatan & ekskul lain tidak tertimpa kecuali diminta | `homeroom/HomeroomTab`, `InlineField`, `BulkFillModal`, `utils/homeroom.js` | — | `PUT /api/rapor/homeroom/` (sama) | `utils/homeroom.test.js`, `gradeGrid.test.js` | Selesai |
| RPT-H13 | P3 | Status: langkah Diisi - Diajukan - Dikunci - Dirilis; Leger: judul & nama tetap terlihat; peringatan mencetak dokumen ber-QR dari alamat lokal | — | `status/StatusSteps`, `LegerTab`, `PrintShell` | — | — | `rapor.test.js` (`isLocalHost`) | Selesai |
| RPT-B10 | P2 | Tampilan Buku Induk & rapor: menu dan bilah alat satu baris, grafik perjalanan nilai yang bisa diklik di kepala profil, lembar rapor & lembar buku induk asli di layar | Angka selalu tertulis di grafik; lembar di layar tidak menerbitkan kode; lembar siswa bertanda salinan | `JourneyChart`, `PaperView`, `BukuIndukSheet`, `DigitalReport`, `RaporNav`; `utils/journey.js` | — | `my-reports/print/?pratinjau=1` + `copy` | `utils/journey.test.js`, `test_release` | Selesai |
| RPT-B11 | P2 | Buku Induk dan Rapor jadi dua halaman & dua menu: `/buku-induk` = identitas (foto 3x4, biodata, riwayat kelas, lembar resmi, impor, cetak), `/rapor?tab=siswa` = nilai (rapor semua semester, perkembangan) | Alamat lama `/rapor?tab=buku-induk` dialihkan; tautan Perbaiki membuka formulir (`/buku-induk?ubah=<id>`); hak akses tidak berubah; kedua halaman saling tertaut | `pages/buku-induk/*`, `students/{StudentBrowser,StudentReportsTab,StudentReportProfile}`, `hooks/useStudentBrowser` | — | `GET /api/rapor/students/{id}/` + `can_view_grades` | `utils/studentProfile.test.js`, `rapor.test.js` | Selesai |
| RPT-J04 | P2 | Dasbor Progres: jumlah rombel per langkah, hal yang perlu ditindaklanjuti, peta rombel (satu kotak per mapel) + rincian guru; halaman hasil QR baru | Angka dari `/api/rapor/progress/` yang sama; status selalu tertulis, tidak hanya warna | `progress/ProgressHero`, `ClassGroupRow`, `VerifyDocumentPage`; `utils/progressBoard.js` | — | — | `utils/progressBoard.test.js` | Selesai |
| RPT-UI1 | P2 | Analisis, Kenaikan, Kelulusan, PKL memakai kepala tab seragam (angka penting + tombol); keputusan sekali klik & bilah simpan menempel; grafik rentang nilai per mapel | Aturan & endpoint tidak berubah; perubahan belum disimpan selalu terlihat | `components/rapor/TabHero`, `ChoiceButtons`, `SaveBar`, `analysis/SubjectRanges`; `utils/analysis.js` | — | — | `utils/analysis.test.js` | Selesai |
| RPT-C07 | P1 | Form Nilai Guru: guru mengunduh satu Excel (lembar per kelas-mapel, bentuk form sekolah), mengisi formatif/STS/SAS, lalu mengunggahnya; nilai akhir jadi nilai rapor | Nilai akhir dihitung server dan sama dengan rumus Excel; tidak pernah melewati nilai tertinggi; isian kurang = dilewati, bukan 0; satu isian salah = tidak ada yang disimpan; tidak ditimpa tarik ulang LMS | `grades/GradeFormModal` | `rpt_grade.source` + pilihan `form` (0014, tanpa perubahan kolom) | `GET /api/rapor/grade-form/`, `.../download/?subject=`, `POST .../import/`; `grade_form.py`; pengaturan `rapor.form_bobot`, `rapor.nilai_tertinggi`, `rapor.sas_terendah`, `rapor.sts_wajib`; peringatan `above_max` | `test_grade_form.py` | Selesai |
| RPT-C08 | P1 | Form Nilai Guru: SAS asli dibaca langsung dari ujian LMS saat diunduh + kolom SAS setelah remedial | Tidak bergantung pada Tarik nilai LMS; mengunduh tidak menyimpan nilai; hitungan tetap memakai nilai setelah remedial; form lama tetap bisa diunggah; tiap lembar menulis jumlah SAS yang ditemukan | `grades/GradeFormModal` | — | `grades.sas_scores`, `grade_form.py` (kolom T & V) | `test_grade_form.py` | Selesai |
| RPT-C09 | P1 | Mapel yang diajar beberapa guru: nilai akhir tiap guru dari Form Nilai Guru disimpan sendiri, nilai rapor = rata-rata guru yang mengisi | Hanya satu guru mengisi = nilainya yang dipakai; unggah ulang mengganti nilai guru itu saja; Periksa menampilkan rinciannya; unggahan admin / nilai yang diketik di tabel = nilai akhir langsung; mengosongkan nilai ikut menghapus nilai per guru | `grades/GradeFormModal`, `GradeCellModal` | `rpt_teacher_score` (0015, isi awal dari nilai form yang sudah ada) | `grades.combined_score`, `_form_score`; `teacher_scores` di sel nilai | `test_grade_form.TwoTeacherTests` | Selesai |
| RPT-C10 | P1 | Yang boleh mengisi nilai = guru pengampu di kelas LMS rombelnya; guru struktur kurikulum hanya jika kelas belum punya pengampu aktif | Guru yang tidak mengajar kelas paralel tidak bisa ikut mengisi / dirata-rata; mapel tanpa pengampu LMS (mis. Diniyah) tetap diisi guru struktur; form, tabel nilai, Dasbor Progres, dan Pengumpulan Nilai memakai aturan yang sama | — | — | `access.owners_of` | `test_grade_form.TwoTeacherTests` | Selesai |
| RPT-C11 | P1 | Softskill di Form Nilai Guru mengikuti Ketentuan Pengisian Nilai dari Waka Kurikulum | A = Karakter Moral, B = Karakter Kerja, C = Trilogi Santri, D = Panca Kesadaran Santri; kriteria skor 1-5 di Petunjuk; rerata menampilkan kategori, mis. 4 (Baik); tetap tidak dihitung dalam N.A; form lama tetap bisa diunggah | `grades/GradeFormModal` | — | `grade_form.SOFTSKILL_ASPECTS`, `SOFTSKILL_LEVELS` | `test_grade_form` | Selesai |
| RPT-G06 | P1 | Footer rapor: nama siswa, semester, tahun pelajaran, dan nomor halaman | Ada di setiap lembar; nomor halaman mulai dari 1 untuk tiap siswa walau dicetak satu rombel; margin bawah minimal 10 mm; perlu Chrome/Edge versi baru | `print/PrintShell.jsx` (`footerText`), `ReportPrintPage`, `MyReportPrintPage`; `utils/rapor.js::footerCss` | — | — | `rapor.test.js`, PDF Chrome | Selesai |
| RPT-J05 | P1 | Pengumpulan Nilai: daftar guru yang sudah / sebagian / belum mengumpulkan nilai rapor, per mapel-kelas, dengan pengingat Ruang Obrolan, teks grup WhatsApp, dan CSV; bilah status yang bisa diklik, kemajuan per guru, hitung mundur, pencarian, pembaruan otomatis tiap menit | Nilai SAS hasil tarik LMS tidak dihitung; mapel dengan beberapa guru dipantau per guru; yang wajib = pengampu kelas LMS, guru struktur hanya jika kelas tanpa pengampu; unggahan guru di luar pengampu ditampilkan; hanya pimpinan & admin | `collection/CollectionTab` (tab Pengumpulan Nilai) | — | `GET /api/rapor/collection/`, `POST .../remind/`; `collection.py` | `test_collection.py`, `utils/gradeCollection.test.js` | Selesai |
| RPT-J06 | P1 | Progres Wali Kelas: isian wajib wali kelas (ketidakhadiran, catatan) per rombel, nama siswa yang belum, langkah berikutnya, pengingat Ruang Obrolan, teks grup WhatsApp, CSV | Yang menunggu pihak lain (nilai guru, kokurikuler otomatis, NISN/nomor induk admin) ditampilkan terpisah dan tidak ditagihkan ke wali kelas; ekskul boleh kosong; rapor diajukan/final tidak ditagih; pimpinan & admin semua rombel, wali kelas hanya rombelnya dan tanpa tombol pengingat | `homeroom/HomeroomProgressTab` (tab Progres Wali Kelas), tautan `?tab=wali-kelas&semester=&rombel=` | — | `GET /api/rapor/homeroom-progress/`, `POST .../remind/`; `homeroom_progress.py` | `test_homeroom_progress.py`, `utils/homeroomBoard.test.js` | Selesai |
| RPT-A11 | P1 | Atur Mapel per rombel: mapel yang tidak diajarkan di satu kelas (mis. Digital Marketing di XI TKJ 1, Elektro di XI TKJ 2) dikeluarkan tanpa mengubah struktur jurusan | Hilang dari nilai, form nilai, leger, rapor, validasi, pemantauan, transkrip kelas itu saja; nilai yang ada disembunyikan (perlu konfirmasi), tidak dihapus, dan kembali saat dicentang lagi; semester lain di tahun ajaran sama ikut kecuali terkunci / sudah bernilai; rapor diajukan/final ditolak; tercatat di log | `leger/ClassSubjectsModal` (tombol Atur Mapel di Leger; admin & Waka Kurikulum) | `rpt_class_subject_exclusion` (0016, tabel baru) | `GET/PUT /api/rapor/class-groups/{id}/subjects/`; `class_subjects.py`, `ReportGrade.objects.followed()` | `test_class_subjects.py`, `utils/classSubjects.test.js` | Selesai |
| RPT-A10 | P2 | Guru per Mapel: satu guru untuk mapel yang sama di semua jurusan sekaligus | Hanya semester aktif; struktur yang rapornya Final ditolak; semua atau tidak sama sekali | `settings/SubjectTeachersModal` | — | `GET/POST /api/rapor/curricula/subject-teachers/` | `test_structure_year.SubjectTeacherTests` | Selesai |
