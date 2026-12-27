## PRD Modul Rapor & Buku Induk LMSNJ

Dec 17, 2026 · @abdul hadi

### Ringkasan dan latar belakang

Modul Rapor & Buku Induk memindahkan seluruh administrasi rapor SMKS Nurul Jadid dari file Excel di folder Google Drive “RAPOR SMKNJ” ke dalam LMSNJ. Bentuk dan isinya dibuat persis sama dengan file Excel saat ini, tetapi semua komponennya dinamis dan bisa diatur dari panel admin.

Kondisi sekarang. Setiap angkatan per jurusan punya satu file .xlsx yang dipakai dari semester 1 sampai lulus. File disimpan di folder per tahun masuk (RAPOR TP 2023-2024, 2024-2025, 2025-2026). Ada 7 jurusan/rombel: APHPI, DKV 1, DKV 2, DPB, RPL, TKJ, TPTL. Saat ini ada 295 siswa dalam 20 rombel (X: 103, XI: 90, XII: 102).

Masalah yang ditemukan di file Excel:

- Rumus salah: baris “Nomor Induk / NISN” di RAPOR SMT menampilkan NISN dua kali.
- Data ganda: NISN kembar antar-siswa dan nomor induk 9925 dipakai tiga siswa (file X-RPL 2025-2026).
- Tahun ajaran hardcode keliru: TRANSKRIP RAPOR angkatan 2024 tertulis 2025/2026–2027/2028; LEGER NILAI angkatan 2023 tertulis 2027/2028.
- Penanda tangan tidak konsisten: NIUP Kepala Sekolah di SKL (41900000058) berbeda dengan dokumen lain (50700000099).
- Banyak versi file (“UPDATE ...”) berdampingan dengan file asli, sehingga tidak jelas mana yang resmi.
- Struktur sheet berbeda antar-angkatan (2023: DATA UMUM + SKL; 2024: CAPAIAN SMT, HASIL BELAJAR, BUKU INDUK).
- Nilai SAS di LMSNJ harus disalin manual ke leger Excel.
### Tujuan, non-tujuan, dan prinsip

Tujuan

- Semua dokumen di file Excel (leger, rapor semester, rapor PKL, transkrip, hasil belajar, SKL, buku induk) bisa dibuat dan dicetak dari LMSNJ dengan tampilan yang sama.
- Satu sumber data: identitas siswa, mapel, nilai, dan penanda tangan diisi sekali, lalu dipakai di semua dokumen.
- Nilai asesmen/SAS di LMSNJ otomatis masuk leger, tanpa salin manual.
- Semua komponen dinamis: jurusan, rombel, mapel, kelompok mapel, rentang predikat, template deskripsi, ekskul, penanda tangan, nomor surat, dan layout cetak bisa diatur tanpa mengubah kode. Dengan begitu sekolah lain juga bisa memakainya.
- Riwayat nilai 6 semester tersimpan per siswa, sehingga transkrip dan SKL terisi sendiri.
Non-tujuan (di luar cakupan versi ini)

- Penilaian muatan pesantren yang dikelola sistem pesantren. Mulok sekolah (Furudhul ‘Ainiyah, Ke-NU-an, Al-Qur’an) tetap masuk rapor sebagai mapel biasa.
- Sinkronisasi otomatis ke e-Rapor Kemendikdasmen/Dapodik. Cukup ekspor xlsx.
- Pembayaran/keuangan.
Prinsip integrasi dengan LMSNJ

- LMSNJ sedang dipakai untuk SAS. Modul ini dikerjakan di branch feature/rapor dan baru di-deploy setelah SAS selesai.
- Hanya menambah tabel, endpoint, dan menu. Tabel, API, dan halaman yang sudah ada tidak diubah. Data lama (user, kelas, mapel, asesmen) dibaca secara read-only.
- Menjadi modul ke-13 dalam struktur requirement LMSNJ: Rapor & Buku Induk, dengan format requirement yang sama (ID, Priority, Requirement, Acceptance Criteria, Frontend, Database, Backend/API, Testing, Status).
### Pengguna dan peran

| Peran | Tugas di modul rapor | Akses data |
|---|---|---|
| Super Admin / Operator | Mengatur data sekolah, tahun ajaran, jurusan, rombel, mapel, template cetak, import data | Semua |
| Kepala Sekolah | Melihat leger, menyetujui finalisasi, tanda tangan digital (opsional) | Semua, baca saja |
| Waka Kurikulum | Mengatur struktur mapel dan template deskripsi, memantau kelengkapan nilai, mengunci semester | Semua |
| Guru Mapel | Mengisi/mengoreksi nilai akhir dan deskripsi capaian mapel yang diampu | Rombel dan mapel yang diampu |
| Wali Kelas | Mengisi kokurikuler, ekskul, ketidakhadiran, catatan wali kelas, status naik/lulus; cetak rapor kelasnya | Rombel perwaliannya |
| Guru Pembimbing PKL | Mengisi nilai TP PKL, deskripsi, ketidakhadiran, catatan PKL | Siswa bimbingannya |
| Siswa / Orang tua | Melihat rapor yang sudah dirilis (opsional, fase lanjutan) | Data sendiri |

Satu akun guru bisa memegang beberapa peran sekaligus, misalnya guru mapel RPL yang juga wali kelas dan pembimbing PKL.

### Pemetaan sheet Excel ke fitur LMSNJ

Setiap sheet di file rapor menjadi satu fitur. Sheet input menjadi form, dan sheet cetak (yang punya sel nomor urut + “> CETAK”) menjadi halaman pratinjau dan cetak PDF.

| Sheet Excel | Jenis | Fitur di LMSNJ | Isi utama |
|---|---|---|---|
| DATA UMUM | Pengaturan | Pengaturan Sekolah & Rombel | Nama sekolah, NPSN, alamat lengkap, website, email, Kepsek + NIUP, program & konsentrasi keahlian, wali kelas + NIUP |
| DATA PESERTA DIDIK | Master | Buku Induk Siswa | 24 kolom: identitas, NIS, NISN, TTL, JK, agama, status keluarga, anak ke, alamat, telepon, sekolah asal, diterima di kelas & tanggal, ayah, ibu, alamat & telepon ortu, pekerjaan ayah & ibu, data wali |
| CAPAIAN SMT n | Master | Bank Deskripsi Capaian | Per mapel per semester: deskripsi Sangat Baik (80–100), Baik (50–79), Perlu Bimbingan (0–49); juga untuk Kokurikuler |
| LEGER SMT 1–6 | Input + rekap | Leger Semester | Header kelas, fase, semester, TA, tanggal rapor; per siswa: nilai + capaian tiap mapel (Umum, Kejuruan, Pilihan, Mulok), rata-rata, kokurikuler, ekskul (nama, nilai, keterangan), S/I/A, catatan wali kelas |
| RAPOR SMT 1–6 | Cetak | Cetak Rapor Semester | Identitas, Laporan Hasil Belajar per kelompok mapel, kokurikuler, ekskul, ketidakhadiran, catatan wali, tanggapan ortu, tanda tangan ortu/wali kelas/Kepsek |
| LEGER PKL | Input | Nilai PKL | Tempat PKL, tanggal mulai/selesai, instruktur DUDI, guru pembimbing, nilai + capaian TP1–TP4, rata-rata, S/I/A, catatan |
| CAPAIAN PKL | Master | Bank Deskripsi PKL | Rumusan TP1–TP4 + deskripsi 3 predikat |
| RAPOR PKL | Cetak | Cetak Rapor PKL | Identitas PKL, tabel TP/skor/deskripsi, catatan, ketidakhadiran, tanda tangan pembimbing & Kepsek |
| LEGER NILAI | Rekap | Leger Tabulasi Nilai | Semua mapel × SMT 1–6 + rata-rata, ekskul per semester, ketidakhadiran per semester, nomor ijazah, nomor surat, tanggal lulus & cetak |
| HASIL BELAJAR | Cetak | Cetak Hasil Belajar | Nilai 6 semester (Ganjil/Genap per TA), ekskul, ketidakhadiran, Naik/Tidak Naik/Lulus |
| TRANSKRIP RAPOR | Cetak | Cetak Transkrip Rapor | Nilai per semester per TA + rata-rata per mapel |
| TRANSKRIP NILAI | Cetak | Cetak Transkrip Nilai | Nomor transkrip, NPSN, identitas, nomor ijazah, tanggal lulus, nilai akhir per mapel, rata-rata |
| SKL | Cetak | Cetak SKL | Nomor surat, narasi kelulusan, identitas, LULUS/TIDAK LULUS, nilai akhir per mapel, rata-rata |
| COVER BUKU INDUK | Cetak | Cetak Cover Buku Induk | Judul, nama sekolah, kelas, kementerian |
| BUKU INDUK | Cetak | Cetak Buku Induk | A. Keterangan siswa, B. Orang tua/wali, C. Perkembangan siswa |

Sheet yang hanya ada di sebagian angkatan (CAPAIAN SMT, HASIL BELAJAR, BUKU INDUK, SKL) menjadi standar untuk semua angkatan.

### Kebutuhan fungsional

Prioritas: P1 wajib untuk rilis pertama, P2 wajib sebelum kenaikan kelas/kelulusan, P3 pengembangan lanjutan. Kode modul: RPT (Rapor).

A. Pengaturan (dinamis)

| ID | Prioritas | Kebutuhan | Kriteria penerimaan |
|---|---|---|---|
| RPT-A01 | P1 | Data sekolah: nama, NPSN, alamat, desa, kecamatan, kab/kota, provinsi, website, email, logo, kota tanda tangan (Paiton) | Perubahan langsung tampil di semua dokumen cetak |
| RPT-A02 | P1 | Penanda tangan berperiode: Kepala Sekolah + NIUP dengan tanggal mulai–selesai menjabat | Dokumen memakai pejabat yang aktif pada tanggal dokumen; tidak ada NIUP berbeda di dokumen sejenis |
| RPT-A03 | P1 | Tahun ajaran & semester (Ganjil/Genap), satu yang aktif; tanggal rapor per semester | Label TA di transkrip dihitung dari tahun masuk angkatan, bukan diketik |
| RPT-A04 | P1 | Program keahlian, konsentrasi keahlian, singkatan jurusan (RPL, TKJ, DKV, DPB, TPTL, APHPI) | Bisa tambah jurusan baru tanpa kode |
| RPT-A05 | P1 | Rombel per TA: nama (X-RPL, XII- DKV 1), tingkat, fase (E/F), jurusan, wali kelas | Siswa bisa dipindah rombel; riwayat rombel tersimpan |
| RPT-A06 | P1 | Kelompok mapel dinamis (Umum, Kejuruan, Pilihan, Muatan Lokal) dengan urutan | Urutan kelompok dan mapel di rapor mengikuti pengaturan |
| RPT-A07 | P1 | Struktur kurikulum per jurusan × semester: mapel apa saja, kelompoknya, singkatan leger (PAI, PKN, B. IND, KK, KIK, MP, MLK), guru pengampu | Mapel yang tidak diajarkan di semester itu tidak tampil di rapor, tetap tampil kosong di transkrip |
| RPT-A08 | P1 | Rentang predikat dinamis (default Sangat Baik 80–100, Baik 50–79, Perlu Bimbingan 0–49) | Deskripsi otomatis berubah bila rentang diubah |
| RPT-A09 | P2 | Master ekskul dan master tempat PKL/DUDI | Dipilih dari daftar, bisa tambah baru |
| RPT-A10 | P2 | Format nomor surat (transkrip, SKL) dengan placeholder {urut}, {bulan_romawi}, {tahun} | Contoh hasil: NJ-H/18/054/A.IX/05.2026 |

B. Buku induk siswa

| ID | Prioritas | Kebutuhan | Kriteria penerimaan |
|---|---|---|---|
| RPT-B01 | P1 | CRUD 24 kolom DATA PESERTA DIDIK, terhubung ke akun siswa LMSNJ | Satu siswa = satu record, dipakai lintas semester |
| RPT-B02 | P1 | Import dari DATA PESERTA DIDIK SMKNJ.xlsx (per sheet rombel) dan dari sheet DATA PESERTA DIDIK tiap file rapor | Laporan hasil import: berhasil, dilewati, error per baris |
| RPT-B03 | P1 | Validasi unik NISN dan Nomor Induk, format tanggal, nomor HP | Data kembar ditolak dan ditampilkan untuk diperbaiki |
| RPT-B04 | P2 | Status siswa: aktif, mutasi masuk/keluar, lulus, keluar | Siswa nonaktif tidak muncul di leger semester berjalan |
| RPT-B05 | P2 | Pas foto 3×4 per siswa: unggah satu per satu atau massal lewat ZIP (nama file = NISN); tercetak otomatis di kotak FOTO 3X4 pada Buku Induk | Foto dipotong rasio 3:4; siswa tanpa foto tetap tercetak dengan kotak kosong untuk ditempel manual; jumlah foto terunggah tampil per rombel |

C. Nilai semester

| ID | Prioritas | Kebutuhan | Kriteria penerimaan |
|---|---|---|---|
| RPT-C01 | P1 | Nilai akhir otomatis ditarik dari asesmen LMSNJ dengan rumus bobot yang bisa diatur per mapel (mis. formatif 40% + SAS 60%, atau SAS saja) | Tombol “Tarik nilai dari LMS”; nilai bisa ditimpa guru dan tandanya terlihat |
| RPT-C02 | P1 | Input manual nilai akhir (untuk mapel yang tidak memakai asesmen LMS) dan import xlsx per mapel | Nilai 0–100, bilangan bulat |
| RPT-C03 | P1 | Deskripsi capaian otomatis dari Bank Deskripsi sesuai predikat; guru bisa mengedit per siswa | Deskripsi tersimpan per siswa per mapel |
| RPT-C04 | P1 | Bank Deskripsi Capaian per mapel per semester per jurusan (3 predikat) + Kokurikuler | Bisa salin dari semester/TA sebelumnya |
| RPT-C05 | P1 | Rata-rata nilai otomatis per siswa | Sama dengan kolom NILAI RATA-RATA di leger Excel |
| RPT-C06 | P2 | Monitor kelengkapan: mapel mana yang belum diisi per rombel | Waka Kurikulum melihat persentase per guru |

D. Data wali kelas

| ID | Prioritas | Kebutuhan | Kriteria penerimaan |
|---|---|---|---|
| RPT-D01 | P1 | Kokurikuler per siswa (otomatis dari predikat + bisa diedit) | Tampil di rapor bagian Kokurikuler |
| RPT-D02 | P1 | Ekskul per siswa: nama, nilai, keterangan (lebih dari satu ekskul) | Leger NILAI menampung EKSTRA 1 dan EKSTRA 2 |
| RPT-D03 | P1 | Ketidakhadiran S/I/A dalam hari; bisa ditarik dari aplikasi presensi bila tersedia | Tampil “0 Hari” bila kosong |
| RPT-D04 | P1 | Catatan wali kelas, tanggapan orang tua (kosong untuk diisi tangan) | Panjang catatan dibatasi agar muat satu halaman |
| RPT-D05 | P2 | Status kenaikan/kelulusan: Naik/Tidak Naik, Lulus/Tidak Lulus | Tampil di HASIL BELAJAR dan SKL |

E. PKL

| ID | Prioritas | Kebutuhan | Kriteria penerimaan |
|---|---|---|---|
| RPT-E01 | P2 | Penempatan PKL: tempat, tanggal mulai/selesai, instruktur DUDI, guru pembimbing | Data dipakai Leger dan Rapor PKL |
| RPT-E02 | P2 | Rumusan TP PKL (default 4 TP) + bank deskripsi 3 predikat | Jumlah TP dinamis |
| RPT-E03 | P2 | Nilai TP per siswa, rata-rata otomatis, S/I/A, catatan | Nilai PKL masuk sebagai mapel PKL di transkrip |

F. Rekap dan kelulusan

| ID | Prioritas | Kebutuhan | Kriteria penerimaan |
|---|---|---|---|
| RPT-F01 | P1 | Leger semester per rombel di layar + ekspor xlsx dengan format sama seperti LEGER SMT | File hasil ekspor bisa dibuka dan dibandingkan dengan leger lama |
| RPT-F02 | P2 | Leger Tabulasi Nilai (SMT 1–6 + RATA2 per mapel) | Rata-rata hanya dari semester yang ada nilainya |
| RPT-F03 | P2 | Nomor ijazah, nomor transkrip, nomor SKL, tanggal lulus per siswa | Nomor bisa digenerate berurutan atau diisi manual |
| RPT-F04 | P2 | Nilai akhir kelulusan per mapel = rata-rata semester (2 desimal, koma desimal) | Contoh: 85,83 |

G. Finalisasi dan cetak

| ID | Prioritas | Kebutuhan | Kriteria penerimaan |
|---|---|---|---|
| RPT-G01 | P1 | Status rapor per rombel: Draft → Diajukan wali kelas → Divalidasi kurikulum → Final (terkunci) | Nilai terkunci tidak bisa diubah kecuali dibuka admin, tercatat di log |
| RPT-G02 | P1 | Cetak PDF per siswa dan per rombel (gabung satu file) untuk semua dokumen di bagian Format cetak | Ukuran F4/A4 sesuai pengaturan; layout sama dengan Excel |
| RPT-G03 | P2 | Pratinjau sebelum cetak, pilih siswa dengan dropdown (pengganti sel nomor urut + “> CETAK”) | Satu klik pindah ke siswa berikutnya |
| RPT-G04 | P3 | Rilis rapor ke akun siswa/orang tua + QR verifikasi keaslian di dokumen | QR membuka halaman verifikasi di LMSNJ |
| RPT-G05 | P3 | Audit log semua perubahan nilai setelah diajukan | Tampil siapa, kapan, nilai lama → baru |

H. Fitur tambahan

Empat fitur ini tidak ada di file Excel. Fitur ini ditambahkan karena memanfaatkan data LMSNJ dan mengurangi kerja manual saat finalisasi dan kenaikan kelas.

| ID | Prioritas | Kebutuhan | Kriteria penerimaan |
|---|---|---|---|
| RPT-H01 | P1 | Validasi otomatis sebelum kunci: nilai lengkap, deskripsi terisi, data wali kelas lengkap, buku induk valid, penanda tangan dan tanggal rapor | Hasil dibagi tiga: Lolos, Peringatan, Harus diperbaiki; dicek ulang setiap ada perubahan |
| RPT-H02 | P1 | Masalah “Harus diperbaiki” (mis. NISN atau nomor induk kembar) memblokir tombol Validasi & kunci | Tombol aktif hanya jika tidak ada pemblokir; tiap masalah punya tautan ke layar perbaikan |
| RPT-H03 | P2 | Peringatan (nilai di bawah 50, nilai diubah manual) tidak memblokir, tetapi harus dikonfirmasi Waka Kurikulum; tombol Kembalikan dengan catatan untuk wali kelas | Konfirmasi dan catatan tersimpan di audit log |
| RPT-H04 | P2 | Analisis nilai per rombel: rata-rata kelas per mapel, sebaran predikat, nilai tertinggi | Angka sama dengan leger; bisa diunduh |
| RPT-H05 | P2 | Daftar siswa perlu remedial (predikat Perlu Bimbingan) + tombol “Buat asesmen remedial di LMS” | Asesmen remedial dibuat di modul Quiz & Assessment LMSNJ untuk siswa terkait saja |
| RPT-H06 | P2 | Nilai remedial dari LMS menggantikan nilai lama di leger dengan batas maksimal yang diatur sekolah | Nilai lama tetap tersimpan di riwayat |
| RPT-H07 | P2 | Kriteria kenaikan dapat diatur (maks. mapel Perlu Bimbingan, maks. tanpa keterangan) | Siswa yang tidak memenuhi kriteria berstatus “Ditinjau rapat”, keputusan akhir diinput manual |
| RPT-H08 | P2 | Proses kenaikan massal: status masuk Hasil Belajar, siswa naik dipindah ke rombel tujuan di TA baru, akun LMS ikut pindah kelas | Ada pratinjau perubahan sebelum diproses; proses tercatat di log |
| RPT-H09 | P2 | Kelas XII yang lulus menjadi alumni; transkrip dan SKL terbuka untuk dicetak | Alumni tetap bisa dicari di buku induk |
| RPT-H10 | P3 | QR verifikasi + kode verifikasi pada SKL dan Transkrip Nilai | Setiap dokumen terbit punya kode unik |
| RPT-H11 | P3 | Halaman verifikasi publik (ramah HP): jenis dokumen, nomor, nama, NISN disamarkan sebagian, tanggal terbit, penanda tangan | Tanpa login; tidak menampilkan nilai atau alamat |
| RPT-H12 | P3 | Dokumen yang dicabut atau diterbitkan ulang ditandai tidak berlaku di halaman verifikasi | Pemindaian dokumen lama menampilkan status “Tidak berlaku” |

I. Dua versi nilai

Hasil koordinasi dengan panitia (20 Des 2026): sekolah memakai dua versi rapor, yaitu **Nilai Murni** (nilai asli, untuk internal) dan **Nilai Rapor Resmi** (untuk dinas). Saat mencetak, pengguna tinggal memilih versinya.

| ID | Prioritas | Kebutuhan | Kriteria penerimaan |
|---|---|---|---|
| RPT-I01 | P1 | Nilai rapor menyimpan dua nilai: nilai murni (dari asesmen LMS / input guru, tidak pernah diubah aturan konversi) dan nilai resmi, plus sumber nilai resmi (aturan / manual) dan alasan manual. Aturan konversi per cakupan (sekolah / jenjang / jurusan / mapel) dengan jenis: sama, batas minimal, skala linear, pembulatan; boleh dirangkai berurutan; punya tanggal berlaku mulai dan pembuat. Bawaan sekolah baru: "sama". Nilai resmi manual hanya oleh Waka Kurikulum/admin dengan alasan wajib. | Batas minimal ambang 75 pengganti 75: murni 46 → resmi 75, murni 83 → resmi 83. Skala [0,100] → [70,100]: murni 50 → resmi 85. Setiap perubahan aturan atau nilai manual tercatat di log rapor (siapa, kapan, nilai lama → baru, alasan) |
| RPT-I02 | P1 | Nilai resmi dihitung ulang otomatis saat nilai murni berubah atau aturan berubah, kecuali yang diubah manual (tetap, ditandai bila nilai murninya berubah). Predikat & deskripsi capaian dihitung terpisah per versi. Rata-rata, leger tabulasi, transkrip, dan SKL tersedia untuk kedua versi | Nilai manual tetap setelah aturan diubah; rombel yang sudah Diajukan/Final tidak berubah sampai dibuka kembali |
| RPT-I03 | P1 | Pengaturan > "Aturan Konversi Nilai" (CRUD per cakupan + pratinjau sebelum disimpan). Leger: tampilan Murni / Resmi / Berdampingan (selisih + sel berbeda ditandai) | Pratinjau menampilkan contoh murni → resmi sebelum disimpan |
| RPT-I04 | P1 | Cetak dokumen: pilihan "Versi nilai: Resmi (dinas) / Murni (internal)" untuk rapor semester, rapor PKL, hasil belajar, transkrip rapor, transkrip nilai, SKL, leger PDF. Versi murni bertanda air diagonal "DOKUMEN INTERNAL – BUKAN RAPOR RESMI" tanpa QR verifikasi; versi resmi normal (dengan QR). Ekspor xlsx untuk e-Rapor/Dapodik selalu versi resmi | Cetak versi murni selalu memuat tanda air; versi resmi tidak |
| RPT-I05 | P1 | Hak akses: guru mapel, wali kelas, Waka Kurikulum, admin melihat kedua versi; siswa/orang tua (rilis rapor) hanya versi resmi; Analisis & Remedial memakai nilai murni | Akun siswa menerima versi resmi walau meminta versi murni |

J. Dasbor progres rapor

Untuk pimpinan dan admin menjelang pembagian rapor: melihat seberapa jauh pengisian rapor tanpa membuka rombel satu per satu.

| ID | Prioritas | Kebutuhan | Kriteria penerimaan |
|---|---|---|---|
| RPT-J01 | P2 | Ringkasan satu semester: persentase nilai terisi, persentase data wali kelas (kokurikuler, ketidakhadiran, catatan), jumlah rombel per status (Draf / Diajukan / Final), jumlah dirilis ke siswa | Angka sama dengan pemeriksaan "belum dinilai" di Status & Validasi; hanya admin sekolah, Kepala Sekolah, Waka Kurikulum |
| RPT-J02 | P2 | Rincian per rombel (bilah nilai & data wali kelas, mapel yang belum lengkap, status) dan per guru mapel (paling tertinggal di atas, rincian per mapel-rombel); mapel tanpa guru ditandai "Belum ada guru" | Penanggung jawab = guru di struktur kurikulum atau guru pengampu mapel di kelas LMS rombel |
| RPT-J03 | P2 | Tombol "Ingatkan": pesan lewat Ruang Obrolan ke guru / wali kelas terpilih, berisi rincian kekurangan masing-masing ({nama}, {rincian}) | Penerima yang sudah lengkap dilewati dan dilaporkan; tidak bisa dikirim saat "masuk sebagai" |

K. Tanda tangan & stempel digital

Agar dokumen resmi tampak rapi tanpa tanda tangan basah satu per satu, sekolah boleh mengunggah gambar tanda tangan pejabat dan stempel sekolah.

| ID | Prioritas | Kebutuhan | Kriteria penerimaan |
|---|---|---|---|
| RPT-K01 | P2 | Admin mengunggah gambar tanda tangan per nama penanda tangan dan satu stempel sekolah (PNG/JPG maks. 2 MB, dicek isinya); latar putih hasil pindai bisa dibuat transparan, tepi kosong dipotong; unggah ulang nama sama = mengganti; bisa dinonaktifkan atau dihapus | File SVG / bukan gambar ditolak; file lama terhapus dari disk saat diganti atau dihapus |
| RPT-K02 | P2 | Gambar tanda tangan ditempel otomatis di blok tanda tangan yang namanya cocok (Kepala Sekolah, wali kelas, guru pembimbing) pada rapor semester, rapor PKL, transkrip rapor, transkrip nilai, SKL, hasil belajar, buku induk (termasuk Rapor Saya siswa); stempel di samping tanda tangan Kepala Sekolah | Tinggi blok tanda tangan tidak berubah (tata letak halaman sama dengan/tanpa gambar) |
| RPT-K03 | P2 | Tidak dicetak di dokumen versi murni (internal); kode/QR verifikasi tidak berubah karena tanda tangan | Cetak murni tanpa tanda tangan & stempel; kode verifikasi sama sebelum & sesudah unggah |

L. Grafik perkembangan nilai siswa

Menunjukkan naik-turunnya nilai siswa dari semester ke semester, untuk wali kelas, pimpinan, siswa, dan orang tua.

| ID | Prioritas | Kebutuhan | Kriteria penerimaan |
|---|---|---|---|
| RPT-L01 | P2 | Dari Buku Induk, tombol grafik per siswa: rata-rata per semester (garis), peringkat di rombel, perubahan dari semester sebelumnya, mapel terbaik, tabel nilai per mapel per semester + perubahan, pembanding satu mapel di grafik | Hanya admin, Kepala Sekolah, Waka Kurikulum, dan wali kelas siswa itu; rata-rata sama dengan leger |
| RPT-L02 | P2 | Staf memilih versi nilai resmi (bawaan) atau murni | Versi lain ditolak |
| RPT-L03 | P2 | Rapor Saya siswa menampilkan "Perkembangan Nilaiku" dari rapor yang sudah dirilis saja, selalu versi resmi | Semester yang belum dirilis tidak tampil; permintaan versi murni diabaikan |

### Model data

Semua tabel baru memakai awalan rpt_ agar terpisah dari tabel LMSNJ yang ada. Relasi ke tabel lama (users, kelas, mapel, asesmen) hanya berupa foreign key yang dibaca, tanpa mengubah struktur tabel lama. Setiap tabel punya school_id supaya bisa dipakai banyak sekolah.

| Tabel | Kolom penting | Keterangan |
|---|---|---|
| rpt_school_profile | nama, npsn, alamat, desa, kecamatan, kabupaten, provinsi, website, email, logo, kota_ttd | Isi sheet DATA UMUM |
| rpt_signatory | jabatan, nama, nip_niup, mulai, selesai | Kepsek berperiode |
| rpt_academic_year | tahun (2025/2026), semester, tanggal_rapor, is_active |  |
| rpt_program | program_keahlian, konsentrasi, singkatan |  |
| rpt_class_group | academic_year_id, nama, tingkat, fase, program_id, wali_kelas_id | Rombel per TA |
| rpt_student | user_id, nis, nisn, 24 kolom buku induk, angkatan, status | Buku induk |
| rpt_class_member | class_group_id, student_id, no_urut | Riwayat rombel |
| rpt_subject_group | nama, urutan | Umum, Kejuruan, Pilihan, Mulok |
| rpt_curriculum | program_id, semester_ke (1–6), subject_id, subject_group_id, singkatan_leger, urutan, teacher_id, bobot_json | Struktur mapel per jurusan per semester |
| rpt_predicate | nama, min, max | Rentang predikat |
| rpt_description_bank | curriculum_id, predicate_id, teks | Isi CAPAIAN SMT n |
| rpt_grade | student_id, curriculum_id, academic_year_id, nilai, sumber (lms/manual/import), deskripsi, is_overridden | Satu baris per siswa per mapel per semester |
| rpt_semester_record | student_id, academic_year_id, kokurikuler, sakit, izin, alpa, catatan_wali, status_naik | Data wali kelas |
| rpt_extracurricular / rpt_student_extra | nama / student_id, extra_id, nilai, keterangan |  |
| rpt_pkl_placement | student_id, tempat, mulai, selesai, instruktur, pembimbing_id |  |
| rpt_pkl_objective / rpt_pkl_grade | urutan, rumusan, deskripsi per predikat / placement_id, objective_id, nilai, deskripsi | TP PKL |
| rpt_graduation | student_id, no_ijazah, no_transkrip, no_skl, tanggal_lulus, status_lulus |  |
| rpt_report_status | class_group_id, academic_year_id, status, diajukan_oleh, divalidasi_oleh, waktu | Alur finalisasi |
| rpt_print_template | jenis_dokumen, ukuran_kertas, margin, opsi_json | Layout cetak dinamis |
| rpt_audit_log | user_id, tabel, record_id, nilai_lama, nilai_baru, waktu |  |

Semester ke-n dihitung dari angkatan dan tahun ajaran, sehingga label “2024/2025 Ganjil = Smt. 1” tidak pernah diketik manual.

Tabel tambahan untuk fitur H: rpt_validation_issue (class_group_id, academic_year_id, jenis, tingkat, pesan, dikonfirmasi_oleh), rpt_remedial (grade_id, assessment_id LMS, nilai_lama, nilai_remedial, batas_maks), rpt_promotion (student_id, academic_year_id, status, rombel_tujuan_id, diproses_oleh), dan rpt_document_issue (student_id, jenis_dokumen, nomor, kode_verifikasi, tanggal_terbit, status_berlaku).

### Alur kerja per semester

alur rapor per semester · 4 peran, 1 validasi

Guru mapel dan wali kelas mengisi data paralel; rapor rombel hanya bisa dicetak setelah Waka Kurikulum memvalidasi dan status menjadi Final. Di akhir tahun ajaran, status naik/lulus membuka cetak Hasil Belajar, lalu Transkrip, SKL, dan Buku Induk untuk kelas XII.

### Format cetak dokumen

Layout mengikuti sheet cetak Excel yang ada. Semua teks tetap (judul, label, narasi SKL, nama kementerian) disimpan di template, bukan di kode. Angka desimal memakai koma (85,83) dan tanggal memakai format Indonesia (8 Juli 2026).

| Dokumen | Kop / identitas | Isi | Tanda tangan |
|---|---|---|---|
| Rapor Semester | Nama Murid, Nomor Induk / NISN, Sekolah, Alamat · Kelas, Fase, Semester, Tahun Ajaran | LAPORAN HASIL BELAJAR: No, Mata Pelajaran, Nilai Akhir, Capaian Kompetensi per kelompok mapel; Kokurikuler; Ekstrakurikuler (No, nama, keterangan); Ketidakhadiran (Sakit, Izin, Tanpa Keterangan) + Catatan Wali Kelas; Tanggapan Orangtua | Kota, tanggal · Orangtua Murid, Wali Kelas (nama + NIUP), Kepala Sekolah (nama + NIUP) |
| Rapor PKL | SMKS NURUL JADID, Tahun Ajaran; Nama, NISN, Kelas, Program & Konsentrasi Keahlian, Tempat PKL, Tanggal mulai–selesai, Instruktur, Pembimbing | No, Tujuan Pembelajaran, Skor, Deskripsi; Catatan; Ketidakhadiran | Guru Pembimbing, Kepala Sekolah |
| Hasil Belajar | Nama, NISN, Nomor Induk; kolom 3 TA × Ganjil/Genap | Nilai 6 semester per mapel; Ekstrakurikuler per semester; Ketidakhadiran per semester; Kenaikan/Kelulusan | Kepala Sekolah |
| Transkrip Rapor | Nama, NISN, Kelas, TA, Sekolah, Alamat | Nilai Smt. 1–6 dikelompokkan per TA + Rata Rata | Kepala Sekolah |
| Transkrip Nilai | Nomor; Satuan Pendidikan, NPSN, Nama, TTL lengkap, NISN, Nomor Ijazah, Tanggal Kelulusan | Nilai akhir per mapel per kelompok + Rata-Rata | Kepala Sekolah |
| SKL | Nomor surat; narasi pembuka; Nama, TTL, NISN, Kelas (XII Rekayasa Perangkat Lunak (RPL)) | Narasi kriteria kelulusan; LULUS/TIDAK LULUS (yang tidak berlaku dicoret otomatis); nilai akhir per mapel + Rata-Rata | Kepala Sekolah |
| Cover Buku Induk | BUKU INDUK SISWA, SMK, Nama Sekolah, Kelas, Kementerian | — | — |
| Buku Induk | No. Induk, NISN, Tgl. Masuk | A. Keterangan Siswa, B. Orang Tua/Wali, C. Perkembangan Siswa | Kepala Sekolah |
| Leger Semester (xlsx/PDF landscape) | LEGER RAPOR: Kelas, Fase, Semester, TA, Tanggal Rapor | Kolom sama persis dengan LEGER SMT n | — |
| Leger Tabulasi Nilai (xlsx) | Konsentrasi, Kelas, Program, TA, Tanggal Kelulusan, Tanggal Cetak | Kolom sama persis dengan LEGER NILAI | — |

Kebutuhan teknis cetak: PDF dibuat di server agar hasil sama di semua perangkat. Ukuran F4 atau A4 dipilih di pengaturan. Satu siswa satu halaman (rapor PKL dan buku induk), atau satu siswa dua halaman (rapor semester bila deskripsi panjang). Cetak massal per rombel menghasilkan satu PDF gabungan.

### Migrasi data dan validasi

Data lama di folder RAPOR SMKNJ dipindahkan sekali lewat fitur import, agar transkrip dan SKL angkatan berjalan bisa langsung keluar dari LMSNJ.

- Master siswa dari DATA PESERTA DIDIK SMKNJ.xlsx (20 sheet rombel, 295 siswa).
- Struktur mapel dan bank deskripsi dari sheet CAPAIAN SMT n dan CAPAIAN PKL file 2024-2025.
- Nilai historis dari sheet LEGER SMT 1–6 dan LEGER PKL ke rpt_grade, per file jurusan × angkatan.
- Kelulusan (nomor ijazah, nomor surat) dari LEGER NILAI angkatan 2023-2024.
Aturan import:

- Bila ada file “UPDATE ...”, file UPDATE dipakai sebagai versi resmi, dengan konfirmasi Waka Kurikulum per file.
- Siswa dicocokkan dengan NISN, cadangannya Nomor Induk + nama.
- Baris bermasalah tidak disimpan dan masuk daftar perbaikan: NISN kembar (mis. 0100000132, 0100000536 di X-RPL), Nomor Induk kembar (9925/025.102–.104), tanggal tidak valid, mapel tidak dikenali.
- Mode simulasi (dry run) menampilkan hasil tanpa menyimpan, lalu admin menekan “Simpan”.
- Setelah import, leger hasil LMSNJ dibandingkan dengan leger Excel. Selisih nilai rata-rata harus 0.
### Non-fungsional, tahapan rilis, dan pertanyaan terbuka

Kebutuhan non-fungsional

- Keamanan: guru hanya bisa mengubah nilai mapel dan rombel yang diampu; data pribadi siswa (alamat, telepon, data orang tua) hanya terlihat oleh admin dan wali kelas.
- Tidak mengganggu ujian: proses berat (tarik nilai massal, cetak PDF per rombel) berjalan di antrean latar belakang dan tidak bisa dijalankan saat sesi CBT aktif.
- Kinerja: leger satu rombel (35 siswa × 20 mapel) tampil di bawah 2 detik; PDF satu rombel selesai di bawah 1 menit.
- Perangkat: bisa dipakai di laptop lab dan di HP guru; input nilai nyaman di layar kecil.
- Cadangan: backup database harian dan sebelum setiap finalisasi semester.
- Multi-sekolah: tidak ada nama SMKNJ, NIUP, atau mapel yang ditulis di kode.
Tahapan rilis

- Selama SAS (sekarang): tidak ada deploy. Pengembangan di branch feature/rapor; rapor Ganjil 2026/2027 tetap memakai Excel.
- Tahap 1, setelah SAS: Pengaturan (A01–A08), Buku Induk + import (B01–B03), tarik nilai dan leger + ekspor xlsx (C01–C05, F01). Hasilnya guru tidak lagi menyalin nilai SAS ke Excel.
- Tahap 2, sebelum rapor Genap 2026/2027: data wali kelas (D01–D04), finalisasi dan cetak rapor semester PDF (G01–G02), migrasi nilai historis, validasi otomatis (H01–H03), analisis dan remedial (H04–H06).
- Tahap 3, sebelum kelulusan XII: PKL (E01–E03), Leger Tabulasi, Transkrip, Hasil Belajar, SKL, Buku Induk (F02–F04, D05, G03), kenaikan kelas dan alumni (H07–H09).
- Tahap 4: rilis ke siswa/orang tua, audit log (G04–G05), QR dan halaman verifikasi keaslian (H10–H12).
Pertanyaan terbuka

- Nilai akhir rapor diambil dari SAS saja atau gabungan beberapa asesmen? Berapa bobotnya per mapel?
- Apakah pembulatan nilai rapor ke bilangan bulat, dan nilai akhir kelulusan dua desimal?
- Ukuran kertas cetak: F4 atau A4?
- Siapa yang berwenang membuka kunci rapor yang sudah final?
- NIUP Kepala Sekolah mana yang benar untuk SKL (41900000058 atau 50700000099)?
- Apakah rapor juga perlu ditampilkan ke siswa di LMSNJ, mengingat santri tidak memegang HP?