# Panduan Guru

Untuk guru yang mengajar dan wali kelas: dari masuk pertama kali, membagikan materi dan tugas, sampai ujian dan rapor.

> Sebagian menu hanya tampil jika fiturnya menyala di sekolah Anda. Bagian yang bertanda **(fitur tambahan)** bisa dilewati jika menunya tidak ada.

Panduan ini juga bisa dibuka di aplikasi lewat menu **Panduan** di kiri bawah.

## 1. Masuk pertama kali

1. Buka alamat LMS sekolah Anda di browser (Chrome atau Edge), dari laptop maupun HP.
2. Masukkan username dan password dari kartu akun yang dibagikan admin.
3. Tekan nama Anda di kanan atas, pilih **Ganti Password**, lalu buat password sendiri.

![Beranda guru](../../frontend/public/panduan/gambar/guru-beranda.jpg)

Beranda menampilkan pelajaran hari ini dan jawaban siswa yang menunggu dinilai. Di HP, menu dibuka lewat tombol garis tiga di atas.

Bingung mencari menu? Ketik namanya di kotak **Cari menu...** di kiri atas.

## 2. Mengenal Ruang Kelas

Menu: **Mengajar**, lalu **Ruang Kelas**. Setiap kartu adalah satu mapel di satu kelas. Klik kartunya untuk membuka isinya.

| Tab | Isinya |
|---|---|
| Ringkasan | Materi dan tugas terbaru, tombol tambah cepat |
| Materi | Bahan belajar siswa |
| Tugas | Tugas dan jumlah yang sudah mengumpulkan |
| Nilai | Rekap nilai tugas satu kelas |
| Presensi | Kehadiran setiap pertemuan |
| Anggota | Daftar siswa |

![Ruang kelas](../../frontend/public/panduan/gambar/guru-ringkasan.jpg)

> Kelas Anda belum muncul? Minta admin mendaftarkan Anda sebagai pengampu mapel di kelas itu.

## 3. Membagikan materi

1. Buka kelasnya, pilih tab **Materi**, lalu tekan **+ Tambah Materi**.
2. Pilih jenisnya: **PDF**, **Video**, **Link**, atau **Media Interaktif**.
3. Isi judul, lalu unggah file atau tempel alamat videonya. File PDF maksimal 10 MB.
4. Centang **Terbitkan sekarang** jika siswa sudah boleh melihatnya, lalu tekan **Simpan**.

![Tambah materi](../../frontend/public/panduan/gambar/guru-tambah-materi.jpg)

### Memasang media interaktif ke kelas

Menekan **Terbitkan** di Studio belum membuat media terlihat siswa. Media harus dipasang ke kelas dulu.

1. Buka menu **Media Interaktif**, lalu tekan **Pasang ke Kelas** di kartu medianya.
2. Periksa judulnya, lalu centang kelas yang akan memakainya.
3. Tekan **Pasang**. Siswa menemukannya di menu **Media Interaktif** dan di mapelnya.

### Materi terbuka berurutan

Siswa membuka materi dari atas ke bawah. Materi berikutnya terbuka setelah syarat materi sebelumnya terpenuhi, misalnya capaian sudah dicentang dan cerita reflektif sudah ditulis. Syarat ini diatur di formulir materi.

### Tombol yang berguna

- **Bab**: mengelompokkan materi menjadi beberapa bab.
- **Konten**: menambah video, PDF, atau tautan lain ke satu materi.
- **Latihan**: soal singkat yang dikerjakan siswa setelah membuka materi.
- **Progres**: melihat siapa yang sudah selesai. Dari sini Anda juga bisa membuka materi berikutnya untuk siswa tertentu.
- **Salin ke Kelas Lain**: memakai materi yang sama di kelas lain untuk mapel yang sama. Hasilnya berupa draf, jadi terbitkan dulu di kelas tujuan.
- **Impor Excel**: mengisi bab, materi, dan tugas sekaligus.

## 4. Memberi tugas

Menu: **Mengajar**, lalu **Tugas & Nilai**.

1. Tekan **Bagikan Tugas**.
2. Pilih kelas dan mapel, lalu isi judul dan instruksinya.
3. Tentukan **Tenggat** dan **Nilai maksimal**. Lampirkan file soal jika ada.
4. Tentukan apakah pengumpulan setelah tenggat masih diterima. Jika ya, jawabannya ditandai terlambat.
5. Centang **Terbitkan sekarang** agar siswa langsung melihatnya, lalu tekan **Simpan**. Tanpa centang, tugas tersimpan sebagai draf.

![Buat tugas](../../frontend/public/panduan/gambar/guru-buat-tugas.jpg)

Perlu ide? Tekan **Gunakan contoh** di atas formulir.

## 5. Menilai tugas

1. Buka tugasnya. Semua siswa tampil, termasuk yang belum mengumpulkan.
2. Tekan **Periksa & Nilai** pada nama siswa.
3. Baca jawabannya, isi nilai, dan tulis umpan balik jika perlu.
4. Tekan **Simpan & Berikutnya** untuk lanjut ke siswa berikutnya.

![Memeriksa tugas](../../frontend/public/panduan/gambar/guru-periksa.jpg)

Setelah dinilai, siswa tidak bisa mengganti jawabannya. Jika siswa perlu memperbaiki, buka nilainya lalu tekan **Hapus Nilai**.

### Rekap nilai

Tab **Nilai** di kelas menampilkan nilai semua tugas dan rata-ratanya. Tekan **Unduh CSV (Excel)** untuk menyimpannya.

![Rekap nilai](../../frontend/public/panduan/gambar/guru-nilai.jpg)

## 6. Presensi dan sesi mengajar

### Mengisi presensi

1. Buka kelasnya, pilih tab **Presensi**, lalu tekan **Pertemuan Hari Ini**.
2. Tekan **Semua Hadir**, lalu ubah siswa yang sakit, izin, atau alpa.
3. Tekan **Simpan Presensi**.

![Presensi](../../frontend/public/panduan/gambar/guru-presensi.jpg)

### Membuat sesi sekaligus

Menu **Sesi Mengajar** berisi semua pertemuan Anda. Tekan **Buat dari Jadwal** dan pilih rentang tanggalnya, maka sesi dibuat otomatis dari jadwal pelajaran. Untuk kelas online, buat lewat **+ Buat Sesi** dan isi tautan pertemuannya.

## 7. Membuat soal ujian

Menu: **Ujian**, lalu **Sumatif Akhir Semester (SAS)**. Lembar asesmen di menu ini bisa dipakai untuk kuis, ulangan, maupun ujian.

1. Tekan **Buat Lembar Asesmen**.
2. Isi kelas, judul, durasi, tenggat, dan KKM, lalu tekan **Simpan & Tambah Soal**.
3. Tambahkan soal satu per satu, atau tekan **Impor Soal (Word / Excel)**.
4. Periksa semua soal dan kuncinya, lalu tekan **Terbitkan**.

![Daftar soal](../../frontend/public/panduan/gambar/guru-soal.jpg)

### Mengimpor soal dari Word

1. Tekan **Unduh Template Word**. Ikuti contoh penulisan di dalamnya.
2. Tulis soal, pilihan, dan kuncinya. Rumus dan gambar ikut terbaca.
3. Unggah filenya, lalu tekan **Periksa**. Perbaiki jika ada baris yang salah, lalu impor.

![Impor soal](../../frontend/public/panduan/gambar/guru-impor-soal.jpg)

> Soal terkunci setelah ada siswa yang mulai mengerjakan. Periksa soal dan kunci sebelum menerbitkan.

Mengajar beberapa kelas? Buat sekali, lalu tekan **Salin ke Kelas Lain**. Jika jadwal ujian diatur panitia, info ujian terkunci, tetapi soalnya tetap bisa Anda ubah. Langkah khusus ujian akhir semester ada di menu **Panduan SAS**.

## 8. Saat ujian dan sesudahnya

### Mengawasi

Buka menu **Pengawasan Ujian**, atau tab **Pengawasan** di lembar asesmen. Halaman ini diperbarui sendiri.

![Pengawasan ujian](../../frontend/public/panduan/gambar/guru-pengawasan.jpg)

Tekan titik tiga pada kartu siswa untuk membantunya:

| Tindakan | Kapan dipakai |
|---|---|
| Tambah waktu | Internet atau listrik sempat mati |
| Pindah perangkat | HP atau komputer siswa rusak |
| Buka kembali | Siswa tidak sengaja mengumpulkan |
| Ulang dari awal | Jawaban dihapus dan siswa mengulang |

### Melihat hasil

Buka tab **Hasil**. Pilihan ganda dinilai otomatis, sedangkan esai Anda nilai sendiri. Tekan **Unduh Excel** untuk menyimpan nilainya. Siswa di bawah KKM bisa mengikuti remedial jika kesempatannya Anda sediakan.

## 9. Pengumuman dan obrolan

Menu: kelompok **Komunikasi**.

- **Pengumuman**: tulis info untuk kelas yang Anda ajar. Centang **Munculkan sebagai pop-up saat siswa login** agar pasti terbaca.
- **Ruang Obrolan**: tekan **Pesan Baru** untuk menghubungi siswa, sesama guru, atau admin.
  - Tekan ikon klip untuk mengirim foto atau dokumen (maksimal 10 MB), atau ikon mikrofon untuk pesan suara (maksimal 3 menit).
  - Foto, dokumen, dan pesan suara tersimpan 180 hari. Unduh yang penting.
  - Setiap kelas punya **grup kelas** yang dibuat otomatis. Guru yang mengajar di kelas itu dan wali kelasnya bisa mengirim, siswa hanya membaca.
  - Di grup, tekan panah kecil di pesan lalu **Dibaca oleh** untuk melihat siswa yang belum membaca.
  - Satu centang berarti terkirim, dua centang biru berarti sudah dibaca.
  - Tekan panah kecil di pojok pesan untuk **Balas**, **Salin teks**, atau **Hapus pesan** (pesan sendiri, paling lama 24 jam).
  - Pesan yang dihapus hilang dari layar kedua pihak, tetapi salinannya tersimpan untuk pemeriksaan sekolah.

## 10. Mengisi nilai rapor (fitur tambahan)

Menu: **Rapor & Wali Kelas**, lalu **Rapor**, tab **Nilai**.

1. Tekan **Form Nilai Guru**, lalu **Unduh Excel**.
2. Isi kotak kuning saja. Jangan mengubah kolom lain.
3. Unggah lagi filenya dan tekan **Periksa**.
4. Jika sudah benar, simpan. Nilai akhir dihitung otomatis.

Siswa yang nilainya belum lengkap dilewati dan tidak dihitung nol. File boleh diunggah berkali-kali.

> Tidak ada rombel yang tampil? Admin belum menyiapkan data rapor untuk kelas Anda.

## 11. Tugas wali kelas

Bagian ini hanya untuk guru yang menjadi wali kelas.

| Menu | Kegunaan |
|---|---|
| Laporan Kelas Wali | Nilai semua mapel di kelas Anda |
| Presensi Kelas Wali | Kehadiran siswa di semua mapel |
| Syarat & Kartu Ujian | Menyetujui syarat ujian dan mencetak kartu |

### Melengkapi rapor (fitur tambahan)

1. Buka **Rapor**, lalu tab **Wali Kelas**.
2. Tekan **Tarik S/I/A dari presensi** untuk mengisi ketidakhadiran.
3. Isi ekstrakurikuler, catatan, dan isian lain. Centang beberapa siswa untuk mengisinya sekaligus.
4. Pakai **Hanya yang belum lengkap** untuk melihat siswa yang masih kurang.

## 12. Masalah yang sering muncul

| Masalah | Penyebab dan solusi |
|---|---|
| Kelas atau mapel tidak muncul | Anda belum didaftarkan sebagai pengampu. Hubungi admin. |
| Siswa tidak melihat materi atau tugas | Statusnya masih draf. Tekan **Terbitkan**. |
| Materi siswa terkunci | Syarat materi sebelumnya belum selesai. Cek di **Progres**. |
| Soal tidak bisa diubah | Sudah ada siswa yang mulai mengerjakan. |
| Tidak bisa menerbitkan ujian | Jadwal belum diisi, atau penerbitan dilakukan panitia. |
| Tidak bisa mengisi presensi | Sesinya belum dimulai. |
| File ditolak | Ukurannya lebih dari 10 MB. Perkecil dulu filenya. |
| Lupa password | Minta admin sekolah membuatkan password baru. |

## 13. Menjaga keamanan

- Jangan memberikan password kepada siapa pun, termasuk siswa yang membantu mengisi nilai.
- Jangan menampilkan halaman kunci jawaban di proyektor.
- Selalu tekan **Keluar** jika memakai komputer bersama.
