# Panduan Admin Sekolah

Untuk admin yang mengelola LMS di sekolah: dari masuk pertama kali sampai dipakai guru dan siswa.

> Sebagian menu hanya tampil jika fiturnya menyala di sekolah Anda. Bagian yang bertanda **(fitur tambahan)** bisa dilewati jika menunya tidak ada.

Panduan ini juga bisa dibuka di aplikasi lewat menu **Panduan** di kiri bawah.

## 1. Masuk pertama kali

1. Buka alamat sekolah Anda di browser (Chrome atau Edge), misalnya `namasekolah.sigmateknologi.my.id`.
2. Masukkan username dan password dari penyedia aplikasi.
3. Tekan nama Anda di kanan atas, pilih **Ganti Password**, lalu buat password sendiri.
4. Periksa nama, slogan, logo, dan warna di menu **Identitas Sekolah** (kelompok Pengaturan). Ubah jika perlu, lalu tekan **Simpan Perubahan**.

![Identitas Sekolah](../../frontend/public/panduan/gambar/admin-identitas.jpg)

Bingung mencari menu? Ketik namanya di kotak **Cari menu...** di kiri atas.

## 2. Urutan menyiapkan sekolah

Ikuti urutan ini, karena setiap langkah memakai data langkah sebelumnya.

| Urutan | Yang diisi | Menu |
|---|---|---|
| 1 | Guru | Pengguna |
| 2 | Kelas dan wali kelas | Ruang Kelas |
| 3 | Siswa | Pengguna |
| 4 | Mata pelajaran | Mata Pelajaran |
| 5 | Guru mengajar apa di kelas mana | Pengampu |
| 6 | Jadwal pelajaran | Jadwal Pelajaran |

Jika Beranda sekolah memakai tampilan Interaktif, kartu "Siapkan sekolah" menunjukkan langkah yang sudah dan belum selesai.

![Kartu Siapkan sekolah](../../frontend/public/panduan/gambar/admin-siapkan.jpg)

### Cara impor Excel (sama di semua menu)

1. Tekan **Impor Excel**, lalu unduh template-nya.
2. Isi template di Excel. Baca lembar Petunjuk; jangan mengubah judul kolom.
3. Pilih file, lalu tekan **Periksa File**. Pada tahap ini belum ada yang disimpan.
4. Jika ada baris yang salah, perbaiki di Excel lalu unggah lagi. Jika semua benar, tekan tombol impor.

Data disimpan hanya jika semua baris benar, jadi tidak akan ada data setengah masuk.

## 3. Guru dan siswa

Menu: **Data Sekolah**, lalu **Pengguna**.

1. Impor guru lebih dulu, karena wali kelas dipilih dari akun guru.
2. Buat kelas (bagian 4).
3. Impor siswa. Isi kolom **Kelas** dengan memilih dari daftar di template.

![Impor pengguna](../../frontend/public/panduan/gambar/admin-impor-pengguna.jpg)

Yang perlu diketahui saat mengisi template:

- Kolom **Peran** diisi Siswa, Guru, atau Admin.
- Username siswa boleh dikosongkan; NIS akan dipakai sebagai username.
- Password boleh dikosongkan agar dibuat otomatis.
- Maksimal 1000 baris sekali impor. Jika lebih, bagi menjadi beberapa file.

> **Penting:** password otomatis hanya tampil sekali setelah impor. Unduh daftarnya atau cetak kartunya sebelum jendela ditutup.

### Membagikan akun

Tekan **Cetak Kartu Akun**, pilih kelas atau peran, lalu **Buat Kartu**. Kartu bisa dicetak atau dikirim satu per satu lewat WhatsApp.

> Jika "Buat password baru" dicentang, password lama langsung tidak berlaku. Hilangkan centangnya jika akun sudah dipakai siswa.

![Cetak kartu akun](../../frontend/public/panduan/gambar/admin-kartu.jpg)

### Pekerjaan sehari-hari

- **Lupa password:** cari namanya di Pengguna, lalu tekan **Reset Password**.
- **Guru atau siswa keluar:** tekan **Ubah**, lalu nonaktifkan akunnya. Nilai dan riwayatnya tetap tersimpan.
- **Melengkapi NIS atau NIP** akun yang sudah ada: tekan **Lengkapi NIS/NIP**.

## 4. Kelas

Menu: **Data Sekolah**, lalu **Ruang Kelas**. Tekan **Tambah Kelas** atau **Impor Excel**.

- Tulis nama kelas lengkap, misalnya `X RPL 1`.
- Tahun ajaran ditulis `2026/2027`.
- **Wali kelas** diambil dari akun guru. Wali kelas nantinya bisa melihat laporan nilai dan presensi kelasnya.

Tekan nama kelas untuk melihat isinya, menambah, atau mengeluarkan siswa.

![Menambah kelas](../../frontend/public/panduan/gambar/admin-tambah-kelas.jpg)

## 5. Mata pelajaran dan pengampu

1. **Mata Pelajaran**: isi kode singkat dan nama, misalnya `MTK` dan Matematika.
2. **Pengampu**: tentukan guru, mapel, dan kelas. Satu baris berarti satu guru mengajar satu mapel di satu kelas.

Guru baru melihat kelasnya, dan siswa baru melihat mapelnya, setelah pengampu diisi. Untuk sekolah dengan banyak kelas, pakai **Impor Excel**.

![Daftar pengampu](../../frontend/public/panduan/gambar/admin-pengampu.jpg)

## 6. Jadwal pelajaran

Menu: **Pembelajaran**, lalu **Jadwal Pelajaran**. Tekan **Impor Excel**, isi template (tersedia contohnya), periksa, lalu impor.

Setelah jadwal masuk, guru bisa membuat sesi mengajar dari jadwalnya dan mengisi presensi. Siswa melihat jadwal hari ini di Beranda.

![Jadwal pelajaran](../../frontend/public/panduan/gambar/admin-jadwal.jpg)

## 7. Aturan sekolah

Menu: **Pengaturan**, lalu **Pengaturan Pembelajaran**. Setiap pengaturan sudah punya nilai bawaan, jadi cukup ubah yang berbeda di sekolah Anda. Yang biasanya perlu dicek:

- Tab **Umum**: tampilan Beranda, huruf, **Periode pembayaran**, dan **Grup kelas di Ruang Obrolan** (bisa dimatikan).
- Tab **Penilaian**: KKM, skala nilai, dan predikat.
- Tab **Jadwal Ujian**: siapa yang menerbitkan ujian (guru atau panitia).

Tekan **Simpan** pada setiap pengaturan yang diubah. Salah mengubah? Tekan **Kembalikan ke default**, atau lihat tab **Riwayat**.

![Pengaturan Pembelajaran](../../frontend/public/panduan/gambar/admin-pengaturan.jpg)

Tab **Fitur** memperlihatkan fitur mana yang aktif dan mati. Hanya penyedia aplikasi yang bisa menyalakannya.

## 8. Menyelenggarakan ujian

### Jadwal dan pelaksanaan

1. Guru membuat asesmen beserta soalnya di kelas masing-masing.
2. Cek guru yang belum membuat soal di **Rekap Soal Guru**.
3. Di **Jadwal Ujian**, seret kartu dari **ujian belum dijadwalkan** ke harinya di kalender. Di HP, tekan kartunya. Pilih jam, lalu tekan **Simpan jadwal** atau **Simpan & terbitkan**. Salah hari? Tekan **Urungkan**.
4. Untuk mengatur banyak ujian sekaligus, buka tab **Daftar**, centang ujiannya, lalu pakai tombol di bilah bawah.
5. Buka tab **Kesiapan** sebelum hari H. Tab ini menandai kelas yang belum punya soal atau jamnya berbeda. Tombol **Cetak Dokumen Ujian** untuk daftar hadir dan berita acara juga ada di sini.
6. Saat ujian berlangsung, pantau lewat **Pengawasan Ujian**: menambah waktu, membuka kembali jawaban, dan sebagainya.
7. Setelah selesai, lihat siswa yang perlu susulan atau remedial di **Rekap Peserta Ujian**.

Guru bisa ditunjuk sebagai panitia di Jadwal Ujian, tab **Aturan & Panitia**.

> Asesmen yang terbit tanpa jam dibuka bisa langsung dikerjakan siswa. Perhatikan kotak merah **Terbuka tanpa jadwal** di halaman Jadwal Ujian.

![Jadwal Ujian](../../frontend/public/panduan/gambar/admin-jadwal-ujian.jpg)

### Kartu ujian

Di **Syarat & Kartu Ujian**, tekan **Tambah Acara**, lalu isi tanggal dan syaratnya, misalnya kehadiran minimal atau pembayaran lunas. Buka acaranya untuk melihat siswa yang layak, memberi pengecualian, dan mencetak kartu per kelas.

## 9. Status pembayaran

Menu: **Pemantauan**, lalu **Status Pembayaran**. Pilih kelas, tentukan setiap siswa lunas sampai kapan, lalu **Simpan**. Bisa juga lewat **Impor Excel** (dicocokkan dengan NIS). Catatan ini dipakai sebagai syarat kartu ujian, bukan pembukuan keuangan.

![Status Pembayaran](../../frontend/public/panduan/gambar/admin-pembayaran.jpg)

## 10. Monitoring guru (fitur tambahan)

Sebelum dipakai pimpinan, siapkan di **Pengaturan Pembelajaran**, tab **Monitoring**:

1. Tambahkan akun guru yang menjabat Kepala Sekolah atau Waka di daftar **Akses Pimpinan**.
2. Isi **Kop Surat** sekolah. Kop ini juga dipakai di berita acara ujian.
3. Periksa jabatan yang boleh membuka Monitoring. Bawaannya, admin sekolah tidak termasuk.

Setelah itu pimpinan membuka menu **Monitoring Guru** dari akunnya sendiri. Surat teguran hanya bisa diterbitkan Kepala Sekolah.

![Pengaturan Monitoring](../../frontend/public/panduan/gambar/admin-monitoring.jpg)

## 11. Rapor (fitur tambahan)

Menu: **Nilai & Rapor**, lalu **Rapor**. Siapkan sekali di awal lewat tab **Pengaturan** di halaman itu:

1. **Data Sekolah**: alamat, NPSN, dan kota yang tercetak di rapor.
2. **Penanda Tangan**: Kepala Sekolah beserta NIP-nya.
3. **Tahun Ajaran & Semester**: termasuk tanggal rapor.
4. **Program Keahlian**, **Rombel**, **Kelompok Mapel**, dan **Struktur Kurikulum**. Kelas, siswa, dan pengampu bisa diambil dari LMS.

Setiap akhir semester:

1. Guru mengisi nilai di tab **Nilai**. Pantau di **Pengumpulan Nilai**.
2. Wali kelas melengkapi kehadiran, catatan, dan lainnya di tab **Wali Kelas**. Pantau di **Progres Wali Kelas**.
3. Periksa hasilnya di **Leger**.
4. Sahkan di **Status & Validasi**, lalu cetak dari **Rapor Siswa**.

Aspek softskill yang tertulis di form nilai guru bisa diganti di Pengaturan Pembelajaran, tab Penilaian.

![Pengaturan Rapor](../../frontend/public/panduan/gambar/admin-rapor.jpg)

## 12. Tahun ajaran baru

Menu: **Data Sekolah**, lalu **Tahun Ajaran Baru**. Lakukan setelah nilai dan rapor tahun lama selesai.

1. Pilih tahun ajaran asal dan tahun ajaran baru.
2. Buka daftar siswa setiap kelas, lalu hapus centang siswa yang tinggal kelas.
3. Periksa ringkasannya, lalu tekan **Proses Kenaikan Kelas**.

Kelas baru dibuat, siswa dipindahkan, dan siswa tingkat akhir dinyatakan lulus. Data tahun lama tidak dihapus.

![Tahun Ajaran Baru](../../frontend/public/panduan/gambar/admin-tahun-ajaran.jpg)

## 13. Masalah yang sering muncul

| Masalah | Penyebab dan solusi |
|---|---|
| Guru tidak melihat kelasnya | Pengampunya belum diisi. Buka menu Pengampu. |
| Siswa tidak melihat mapel | Siswa belum dimasukkan ke kelas, atau kelas itu belum punya pengampu. |
| Siswa tidak melihat materi atau tugas | Guru masih menyimpannya sebagai draf. Minta guru menerbitkannya. |
| Siswa tidak bisa mulai ujian | Jam dibuka belum tiba, tenggat sudah lewat, atau token kartu ujian salah. |
| Impor ditolak | Lihat keterangan di baris yang salah, perbaiki di Excel, lalu unggah lagi. |
| Kelas tidak ada di template siswa | Buat kelasnya dulu, lalu unduh ulang template. |
| Ada menu yang tidak tampil | Fiturnya belum menyala. Hubungi penyedia aplikasi. |
| Lupa password admin | Hubungi penyedia aplikasi untuk dibuatkan password baru. |

## 14. Menjaga keamanan

- Jangan memakai satu akun admin bersama-sama. Buat akun admin sendiri untuk setiap petugas.
- Jangan membagikan daftar password di grup. Bagikan kartu akun kepada pemiliknya.
- Selalu tekan **Keluar** jika memakai komputer bersama.
