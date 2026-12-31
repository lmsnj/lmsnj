# Panduan Super Admin

Untuk pengelola aplikasi yang menangani banyak sekolah. Alamat masuk: `admin.sigmateknologi.my.id`.

> Panduan ini untuk pengelola saja. Yang diberikan ke sekolah adalah **Panduan Admin Sekolah**.

Kedua panduan juga bisa dibuka di aplikasi lewat menu **Panduan** di kiri bawah.

## 1. Dua mode kerja

- **Mode Super Admin**: keadaan setelah masuk. Di sini Anda mengurus daftar sekolah dan aplikasinya.
- **Mode sekolah**: tekan **Pilih Sekolah** di kiri atas, lalu pilih sekolahnya. Menu berubah menjadi menu admin sekolah itu, dan semua yang Anda ubah berlaku untuk sekolah itu.

Untuk pindah atau kembali ke mode Super Admin, tekan tombol yang sama (namanya menjadi **Ganti Sekolah**).

![Beranda Super Admin](../../frontend/public/panduan/gambar/super-beranda.jpg)

## 2. Menambah sekolah baru

Siapkan dulu: nama resmi, logo (PNG/JPG, maks. 2 MB), kode alamat, serta nama admin sekolah.

1. Buka menu **Daftar Sekolah**, tekan **Tambah Sekolah**.
2. Isi **Nama sekolah**, **Kode**, dan **Jenjang**. Kode menjadi alamat sekolah, misalnya `smkharapan` menjadi `smkharapan.sigmateknologi.my.id`.
3. Unggah **logo**. Warna yang cocok akan ditawarkan dari logo itu; pilih salah satu atau pakai warna siap pakai.
4. Isi akun admin sekolah. Password boleh dikosongkan agar dibuat otomatis.
5. Centang fitur yang dibeli (lihat bagian 3).
6. Tekan **Simpan**. Alamat, username, dan password tampil di layar. Tekan **Salin** saat itu juga.

> **Penting:** kode tidak bisa diganti setelah sekolah dibuat, dan password otomatis hanya tampil sekali.

![Mengisi data sekolah baru](../../frontend/public/panduan/gambar/super-tambah.jpg)

![Akun admin dan fitur tambahan](../../frontend/public/panduan/gambar/super-tambah-admin.jpg)

## 3. Menyalakan dan mematikan fitur

1. Buka **Daftar Sekolah**. Fitur yang sedang menyala tertulis di kartu setiap sekolah.
2. Tekan **Fitur** di kartu sekolah itu.
3. Centang yang dibeli, hilangkan centang yang tidak, lalu **Simpan**.

Pengguna yang sedang membuka aplikasi perlu memuat ulang halamannya agar menu baru terlihat. Fitur yang dimatikan hanya disembunyikan; datanya tetap tersimpan.

![Memilih fitur sekolah](../../frontend/public/panduan/gambar/super-fitur.jpg)

| Fitur | Yang didapat sekolah | Yang harus disiapkan setelah menyala |
|---|---|---|
| Kategori & Mode Kelas | Halaman kelas guru menyesuaikan kondisi kelas, misalnya tanpa perangkat siswa | Kategori mapel dan mode kelas di Pengaturan Pembelajaran |
| Mode Presentasi Kelas | Materi tampil penuh di TV atau proyektor | Tidak ada |
| Penilaian Langsung | Guru mengetik nilai tanpa pengumpulan siswa | Jenis penilaian di Pengaturan Pembelajaran |
| Kuis Kartu QR | Kuis sekelas; siswa memegang kartu, guru memindai dengan HP | Cetak kartu QR |
| Monitoring Progres Guru | Kepala Sekolah dan Waka melihat keaktifan guru, plus surat teguran | Tentukan jabatan pimpinan dan isi kop surat |
| Rapor & Buku Induk | Nilai rapor, leger, cetak rapor, buku induk | Isi pengaturan di menu Rapor |

"LKPD Ber-QR & Foto Massal" berlabel Segera karena belum dibuat. Jangan ditawarkan dulu.

Materi, tugas, ujian, presensi, jadwal, pengumuman, obrolan, dan laporan nilai selalu tersedia di semua sekolah.

## 4. Mengatur tampilan sekolah

1. Tekan **Pilih Sekolah**, lalu pilih sekolahnya.
2. Nama, slogan, logo, dan warna: menu **Identitas Sekolah**.
3. Gaya dan huruf: menu **Pengaturan Pembelajaran**, tab **Umum**:
   - **Tampilan Beranda**: Klasik atau Interaktif. Interaktif memuat kartu "Siapkan sekolah" yang memandu admin baru.
   - **Gaya tampilan**: Standar atau Ringan.
   - **Huruf tampilan**: jenis huruf untuk seluruh halaman.
   - **Periode pembayaran**: bulanan, triwulan, dan seterusnya.

Tampilan mode Super Admin sendiri diatur di menu **Identitas Aplikasi**.

## 5. Daftar periksa sebelum diserahkan

- [ ] Alamat sekolah terbuka dan logo serta warnanya benar, di laptop dan di HP.
- [ ] Fitur yang dibeli sudah menyala.
- [ ] Username dan password admin sudah dicoba untuk masuk.
- [ ] Periode pembayaran sesuai kebiasaan sekolah.
- [ ] **Panduan Admin Sekolah** (PDF) dikirim bersama alamat dan akun admin.
- [ ] Admin sekolah diminta mengganti password setelah masuk pertama kali.

Contoh pesan serah terima:

> Yth. Admin sekolah, LMS sudah siap dipakai.\
> Alamat: (alamat sekolah)\
> Username: (username)\
> Password: (password)\
> Mohon ganti password setelah masuk pertama kali. Panduan terlampir.

## 6. Membantu sekolah

### Admin lupa password

1. Tekan **Pilih Sekolah**, pilih sekolahnya.
2. Buka **Data Sekolah** lalu **Pengguna**, pilih peran Admin.
3. Tekan **Reset Password** pada akunnya. Kosongkan isian agar dibuat otomatis, lalu kirim lewat WhatsApp.

Password lama tidak bisa dilihat oleh siapa pun, termasuk Super Admin.

### Melihat layar pengguna lain

Jika guru atau siswa melapor ada masalah, buka **Masuk sebagai Pengguna**, cari namanya, lalu tekan tombol masuk pada kartunya. Pita kuning tampil selama Anda berada di akun itu. Tekan **Kembali ke** (nama Anda) di pita tersebut untuk selesai. Setiap kali masuk tercatat.

> Gunakan hanya untuk membantu. Yang Anda ubah di akun itu tersimpan sebagai perbuatan pemilik akun.

![Masuk sebagai Pengguna](../../frontend/public/panduan/gambar/super-masuk.jpg)

### Membagikan media interaktif ke sekolah lain

Media buatan guru tersimpan di sekolahnya. Agar bisa dipakai sekolah lain, salin dulu ke Pustaka.

1. Di mode Super Admin, buka **Pustaka Media**, lalu tekan **Ambil dari Sekolah**.
2. Pilih sekolah asal, lalu centang medianya. Hanya media yang sudah diterbitkan yang tampil.
3. Centang sekolah tujuan, lalu tekan **Ambil Media**. Gambarnya ikut tersalin.
4. Guru di sekolah tujuan membuka **Media Interaktif**, tab **Pustaka**, lalu menekan **Salin**.

Media asli tidak berubah. Beri tahu guru pembuatnya sebelum karyanya dibagikan.

## 7. Sekolah berhenti berlangganan

1. **Daftar Sekolah**, tekan **Ubah** pada sekolahnya.
2. Hilangkan centang "Sekolah aktif", lalu **Simpan**.

Penggunanya tidak bisa masuk, tetapi datanya tetap ada dan bisa diaktifkan lagi. Tombol **Hapus** hanya berhasil untuk sekolah yang belum punya kelas atau mapel.

## 8. Akun Super Admin Anda

Nama, username, dan email bisa diubah di **Profil Saya**, tombol **Ubah**. Ganti password lewat menu di kanan atas. Jangan membagikan akun ini kepada sekolah, karena akun ini membuka data semua sekolah.

## 9. Mengatur hak akses admin, pimpinan, dan guru

Guru bisa memakai fitur admin tanpa akun kedua. Buka sekolahnya, lalu **Pengaturan > Hak Akses**.

1. Tab **Per Jabatan**: centang fitur untuk Kepala Sekolah, Waka, jabatan lain, atau semua guru, lalu tekan **Simpan**. Pemegang jabatan diatur di bagian **Akses Pimpinan** di bawah tabel.
2. Tab **Per Akun**: pilih satu guru atau admin, centang fiturnya, lalu tekan **Simpan**. Pilih **Semua fitur admin** untuk memberi semuanya.
3. Minta guru memuat ulang halaman. Di bar atas muncul tombol **Guru | Admin**.

### Membatasi akun admin

Kolom **Admin** awalnya tercentang semua. Hapus centang fitur yang tidak boleh dibuka admin sekolah itu, lalu tekan **Simpan**. Jika satu admin perlu fitur lebih, tambahkan lewat tab **Per Akun**.

### Meminjamkan Masuk sebagai Pengguna

**Masuk sebagai Pengguna** punya centang sendiri dan tidak ikut **Semua fitur admin**. Pemegangnya bisa membuka akun guru dan siswa sekolah itu tanpa password. Akun admin, pimpinan, dan pemegang hak akses tidak bisa dimasuki.

> Berikan hanya kepada orang yang dipercaya. Ia bisa membaca obrolan dan mengubah isi akun yang dimasuki.

### Menggabungkan dan mencabut hak

Hak dari jabatan dan dari akun digabung. Untuk menariknya kembali, hapus centangnya atau tekan **Cabut**; hak itu langsung tidak berlaku.

> Guru di Mode Admin dan admin yang dibatasi tidak bisa membuat akun admin, memberi jabatan, atau mengubah akun admin dan akun lain yang punya hak akses. Daftar Sekolah dan saklar fitur tetap khusus Super Admin.
