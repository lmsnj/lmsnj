var e=`Panduan Admin Sekolah`,t=`<p>Untuk admin yang mengelola LMS di sekolah: dari masuk pertama kali sampai dipakai guru dan siswa.</p>
<blockquote>
<p>Sebagian menu hanya tampil jika fiturnya menyala di sekolah Anda. Bagian yang bertanda <strong>(fitur tambahan)</strong> bisa dilewati jika menunya tidak ada.</p>
</blockquote>`,n=[{number:1,title:`Masuk pertama kali`,html:`<ol>
<li>Buka alamat sekolah Anda di browser (Chrome atau Edge), misalnya <code>namasekolah.sigmateknologi.my.id</code>.</li>
<li>Masukkan username dan password dari penyedia aplikasi.</li>
<li>Tekan nama Anda di kanan atas, pilih <strong>Ganti Password</strong>, lalu buat password sendiri.</li>
<li>Periksa nama, slogan, logo, dan warna di menu <strong>Identitas Sekolah</strong> (kelompok Pengaturan). Ubah jika perlu, lalu tekan <strong>Simpan Perubahan</strong>.</li>
</ol>
<figure><img src="/panduan/gambar/admin-identitas.jpg" alt="Identitas Sekolah" width="1770" height="1140"><figcaption>Identitas Sekolah</figcaption></figure>
<p>Bingung mencari menu? Ketik namanya di kotak <strong>Cari menu...</strong> di kiri atas.</p>`},{number:2,title:`Urutan menyiapkan sekolah`,html:`<p>Ikuti urutan ini, karena setiap langkah memakai data langkah sebelumnya.</p>
<table>
<thead>
<tr>
<th>Urutan</th>
<th>Yang diisi</th>
<th>Menu</th>
</tr>
</thead>
<tbody><tr>
<td>1</td>
<td>Guru</td>
<td>Pengguna</td>
</tr>
<tr>
<td>2</td>
<td>Kelas dan wali kelas</td>
<td>Ruang Kelas</td>
</tr>
<tr>
<td>3</td>
<td>Siswa</td>
<td>Pengguna</td>
</tr>
<tr>
<td>4</td>
<td>Mata pelajaran</td>
<td>Mata Pelajaran</td>
</tr>
<tr>
<td>5</td>
<td>Guru mengajar apa di kelas mana</td>
<td>Pengampu</td>
</tr>
<tr>
<td>6</td>
<td>Jadwal pelajaran</td>
<td>Jadwal Pelajaran</td>
</tr>
</tbody></table>
<p>Jika Beranda sekolah memakai tampilan Interaktif, kartu &quot;Siapkan sekolah&quot; menunjukkan langkah yang sudah dan belum selesai.</p>
<figure><img src="/panduan/gambar/admin-siapkan.jpg" alt="Kartu Siapkan sekolah" width="1770" height="1140"><figcaption>Kartu Siapkan sekolah</figcaption></figure>
<h3>Cara impor Excel (sama di semua menu)</h3>
<ol>
<li>Tekan <strong>Impor Excel</strong>, lalu unduh template-nya.</li>
<li>Isi template di Excel. Baca lembar Petunjuk; jangan mengubah judul kolom.</li>
<li>Pilih file, lalu tekan <strong>Periksa File</strong>. Pada tahap ini belum ada yang disimpan.</li>
<li>Jika ada baris yang salah, perbaiki di Excel lalu unggah lagi. Jika semua benar, tekan tombol impor.</li>
</ol>
<p>Data disimpan hanya jika semua baris benar, jadi tidak akan ada data setengah masuk.</p>`},{number:3,title:`Guru dan siswa`,html:`<p>Menu: <strong>Data Sekolah</strong>, lalu <strong>Pengguna</strong>.</p>
<ol>
<li>Impor guru lebih dulu, karena wali kelas dipilih dari akun guru.</li>
<li>Buat kelas (bagian 4).</li>
<li>Impor siswa. Isi kolom <strong>Kelas</strong> dengan memilih dari daftar di template.</li>
</ol>
<figure><img src="/panduan/gambar/admin-impor-pengguna.jpg" alt="Impor pengguna" width="1770" height="1140"><figcaption>Impor pengguna</figcaption></figure>
<p>Yang perlu diketahui saat mengisi template:</p>
<ul>
<li>Kolom <strong>Peran</strong> diisi Siswa, Guru, atau Admin.</li>
<li>Username siswa boleh dikosongkan; NIS akan dipakai sebagai username.</li>
<li>Password boleh dikosongkan agar dibuat otomatis.</li>
<li>Maksimal 1000 baris sekali impor. Jika lebih, bagi menjadi beberapa file.</li>
</ul>
<blockquote>
<p><strong>Penting:</strong> password otomatis hanya tampil sekali setelah impor. Unduh daftarnya atau cetak kartunya sebelum jendela ditutup.</p>
</blockquote>
<h3>Membagikan akun</h3>
<p>Tekan <strong>Cetak Kartu Akun</strong>, pilih kelas atau peran, lalu <strong>Buat Kartu</strong>. Kartu bisa dicetak atau dikirim satu per satu lewat WhatsApp.</p>
<blockquote>
<p>Jika &quot;Buat password baru&quot; dicentang, password lama langsung tidak berlaku. Hilangkan centangnya jika akun sudah dipakai siswa.</p>
</blockquote>
<figure><img src="/panduan/gambar/admin-kartu.jpg" alt="Cetak kartu akun" width="1770" height="1140"><figcaption>Cetak kartu akun</figcaption></figure>
<h3>Pekerjaan sehari-hari</h3>
<ul>
<li><strong>Lupa password:</strong> cari namanya di Pengguna, lalu tekan <strong>Reset Password</strong>.</li>
<li><strong>Guru atau siswa keluar:</strong> tekan <strong>Ubah</strong>, lalu nonaktifkan akunnya. Nilai dan riwayatnya tetap tersimpan.</li>
<li><strong>Melengkapi NIS atau NIP</strong> akun yang sudah ada: tekan <strong>Lengkapi NIS/NIP</strong>.</li>
</ul>`},{number:4,title:`Kelas`,html:`<p>Menu: <strong>Data Sekolah</strong>, lalu <strong>Ruang Kelas</strong>. Tekan <strong>Tambah Kelas</strong> atau <strong>Impor Excel</strong>.</p>
<ul>
<li>Tulis nama kelas lengkap, misalnya <code>X RPL 1</code>.</li>
<li>Tahun ajaran ditulis <code>2026/2027</code>.</li>
<li><strong>Wali kelas</strong> diambil dari akun guru. Wali kelas nantinya bisa melihat laporan nilai dan presensi kelasnya.</li>
</ul>
<p>Tekan nama kelas untuk melihat isinya, menambah, atau mengeluarkan siswa.</p>
<figure><img src="/panduan/gambar/admin-tambah-kelas.jpg" alt="Menambah kelas" width="1770" height="1140"><figcaption>Menambah kelas</figcaption></figure>`},{number:5,title:`Mata pelajaran dan pengampu`,html:`<ol>
<li><strong>Mata Pelajaran</strong>: isi kode singkat dan nama, misalnya <code>MTK</code> dan Matematika.</li>
<li><strong>Pengampu</strong>: tentukan guru, mapel, dan kelas. Satu baris berarti satu guru mengajar satu mapel di satu kelas.</li>
</ol>
<p>Guru baru melihat kelasnya, dan siswa baru melihat mapelnya, setelah pengampu diisi. Untuk sekolah dengan banyak kelas, pakai <strong>Impor Excel</strong>.</p>
<figure><img src="/panduan/gambar/admin-pengampu.jpg" alt="Daftar pengampu" width="1770" height="1140"><figcaption>Daftar pengampu</figcaption></figure>`},{number:6,title:`Jadwal pelajaran`,html:`<p>Menu: <strong>Pembelajaran</strong>, lalu <strong>Jadwal Pelajaran</strong>. Tekan <strong>Impor Excel</strong>, isi template (tersedia contohnya), periksa, lalu impor.</p>
<p>Setelah jadwal masuk, guru bisa membuat sesi mengajar dari jadwalnya dan mengisi presensi. Siswa melihat jadwal hari ini di Beranda.</p>
<figure><img src="/panduan/gambar/admin-jadwal.jpg" alt="Jadwal pelajaran" width="1770" height="1140"><figcaption>Jadwal pelajaran</figcaption></figure>`},{number:7,title:`Aturan sekolah`,html:`<p>Menu: <strong>Pengaturan</strong>, lalu <strong>Pengaturan Pembelajaran</strong>. Setiap pengaturan sudah punya nilai bawaan, jadi cukup ubah yang berbeda di sekolah Anda. Yang biasanya perlu dicek:</p>
<ul>
<li>Tab <strong>Umum</strong>: tampilan Beranda, huruf, <strong>Periode pembayaran</strong>, dan <strong>Grup kelas di Ruang Obrolan</strong> (bisa dimatikan).</li>
<li>Tab <strong>Penilaian</strong>: KKM, skala nilai, dan predikat.</li>
<li>Tab <strong>Jadwal Ujian</strong>: siapa yang menerbitkan ujian (guru atau panitia).</li>
</ul>
<p>Tekan <strong>Simpan</strong> pada setiap pengaturan yang diubah. Salah mengubah? Tekan <strong>Kembalikan ke default</strong>, atau lihat tab <strong>Riwayat</strong>.</p>
<figure><img src="/panduan/gambar/admin-pengaturan.jpg" alt="Pengaturan Pembelajaran" width="1770" height="1140"><figcaption>Pengaturan Pembelajaran</figcaption></figure>
<p>Tab <strong>Fitur</strong> memperlihatkan fitur mana yang aktif dan mati. Hanya penyedia aplikasi yang bisa menyalakannya.</p>`},{number:8,title:`Menyelenggarakan ujian`,html:`<h3>Jadwal dan pelaksanaan</h3>
<ol>
<li>Guru membuat asesmen beserta soalnya di kelas masing-masing.</li>
<li>Cek guru yang belum membuat soal di <strong>Rekap Soal Guru</strong>.</li>
<li>Di <strong>Jadwal Ujian</strong>, seret kartu dari <strong>ujian belum dijadwalkan</strong> ke harinya di kalender. Di HP, tekan kartunya. Pilih jam, lalu tekan <strong>Simpan jadwal</strong> atau <strong>Simpan &amp; terbitkan</strong>. Salah hari? Tekan <strong>Urungkan</strong>.</li>
<li>Untuk mengatur banyak ujian sekaligus, buka tab <strong>Daftar</strong>, centang ujiannya, lalu pakai tombol di bilah bawah.</li>
<li>Buka tab <strong>Kesiapan</strong> sebelum hari H. Tab ini menandai kelas yang belum punya soal atau jamnya berbeda. Tombol <strong>Cetak Dokumen Ujian</strong> untuk daftar hadir dan berita acara juga ada di sini.</li>
<li>Saat ujian berlangsung, pantau lewat <strong>Pengawasan Ujian</strong>: menambah waktu, membuka kembali jawaban, dan sebagainya.</li>
<li>Setelah selesai, lihat siswa yang perlu susulan atau remedial di <strong>Rekap Peserta Ujian</strong>.</li>
</ol>
<p>Guru bisa ditunjuk sebagai panitia di Jadwal Ujian, tab <strong>Aturan &amp; Panitia</strong>.</p>
<blockquote>
<p>Asesmen yang terbit tanpa jam dibuka bisa langsung dikerjakan siswa. Perhatikan kotak merah <strong>Terbuka tanpa jadwal</strong> di halaman Jadwal Ujian.</p>
</blockquote>
<figure><img src="/panduan/gambar/admin-jadwal-ujian.jpg" alt="Jadwal Ujian" width="1770" height="1140"><figcaption>Jadwal Ujian</figcaption></figure>
<h3>Kartu ujian</h3>
<p>Di <strong>Syarat &amp; Kartu Ujian</strong>, tekan <strong>Tambah Acara</strong>, lalu isi tanggal dan syaratnya, misalnya kehadiran minimal atau pembayaran lunas. Buka acaranya untuk melihat siswa yang layak, memberi pengecualian, dan mencetak kartu per kelas.</p>`},{number:9,title:`Status pembayaran`,html:`<p>Menu: <strong>Pemantauan</strong>, lalu <strong>Status Pembayaran</strong>. Pilih kelas, tentukan setiap siswa lunas sampai kapan, lalu <strong>Simpan</strong>. Bisa juga lewat <strong>Impor Excel</strong> (dicocokkan dengan NIS). Catatan ini dipakai sebagai syarat kartu ujian, bukan pembukuan keuangan.</p>
<figure><img src="/panduan/gambar/admin-pembayaran.jpg" alt="Status Pembayaran" width="1770" height="1140"><figcaption>Status Pembayaran</figcaption></figure>`},{number:10,title:`Monitoring guru (fitur tambahan)`,html:`<p>Sebelum dipakai pimpinan, siapkan di <strong>Pengaturan Pembelajaran</strong>, tab <strong>Monitoring</strong>:</p>
<ol>
<li>Tambahkan akun guru yang menjabat Kepala Sekolah atau Waka di daftar <strong>Akses Pimpinan</strong>.</li>
<li>Isi <strong>Kop Surat</strong> sekolah. Kop ini juga dipakai di berita acara ujian.</li>
<li>Periksa jabatan yang boleh membuka Monitoring. Bawaannya, admin sekolah tidak termasuk.</li>
</ol>
<p>Setelah itu pimpinan membuka menu <strong>Monitoring Guru</strong> dari akunnya sendiri. Surat teguran hanya bisa diterbitkan Kepala Sekolah.</p>
<figure><img src="/panduan/gambar/admin-monitoring.jpg" alt="Pengaturan Monitoring" width="1770" height="1140"><figcaption>Pengaturan Monitoring</figcaption></figure>`},{number:11,title:`Rapor (fitur tambahan)`,html:`<p>Menu: <strong>Nilai &amp; Rapor</strong>, lalu <strong>Rapor</strong>. Siapkan sekali di awal lewat tab <strong>Pengaturan</strong> di halaman itu:</p>
<ol>
<li><strong>Data Sekolah</strong>: alamat, NPSN, dan kota yang tercetak di rapor.</li>
<li><strong>Penanda Tangan</strong>: Kepala Sekolah beserta NIP-nya.</li>
<li><strong>Tahun Ajaran &amp; Semester</strong>: termasuk tanggal rapor.</li>
<li><strong>Program Keahlian</strong>, <strong>Rombel</strong>, <strong>Kelompok Mapel</strong>, dan <strong>Struktur Kurikulum</strong>. Kelas, siswa, dan pengampu bisa diambil dari LMS.</li>
</ol>
<p>Setiap akhir semester:</p>
<ol>
<li>Guru mengisi nilai di tab <strong>Nilai</strong>. Pantau di <strong>Pengumpulan Nilai</strong>.</li>
<li>Wali kelas melengkapi kehadiran, catatan, dan lainnya di tab <strong>Wali Kelas</strong>. Pantau di <strong>Progres Wali Kelas</strong>.</li>
<li>Periksa hasilnya di <strong>Leger</strong>.</li>
<li>Sahkan di <strong>Status &amp; Validasi</strong>, lalu cetak dari <strong>Rapor Siswa</strong>.</li>
</ol>
<p>Aspek softskill yang tertulis di form nilai guru bisa diganti di Pengaturan Pembelajaran, tab Penilaian.</p>
<figure><img src="/panduan/gambar/admin-rapor.jpg" alt="Pengaturan Rapor" width="1770" height="1140"><figcaption>Pengaturan Rapor</figcaption></figure>`},{number:12,title:`Tahun ajaran baru`,html:`<p>Menu: <strong>Data Sekolah</strong>, lalu <strong>Tahun Ajaran Baru</strong>. Lakukan setelah nilai dan rapor tahun lama selesai.</p>
<ol>
<li>Pilih tahun ajaran asal dan tahun ajaran baru.</li>
<li>Buka daftar siswa setiap kelas, lalu hapus centang siswa yang tinggal kelas.</li>
<li>Periksa ringkasannya, lalu tekan <strong>Proses Kenaikan Kelas</strong>.</li>
</ol>
<p>Kelas baru dibuat, siswa dipindahkan, dan siswa tingkat akhir dinyatakan lulus. Data tahun lama tidak dihapus.</p>
<figure><img src="/panduan/gambar/admin-tahun-ajaran.jpg" alt="Tahun Ajaran Baru" width="1770" height="1140"><figcaption>Tahun Ajaran Baru</figcaption></figure>`},{number:13,title:`Masalah yang sering muncul`,html:`<table>
<thead>
<tr>
<th>Masalah</th>
<th>Penyebab dan solusi</th>
</tr>
</thead>
<tbody><tr>
<td>Guru tidak melihat kelasnya</td>
<td>Pengampunya belum diisi. Buka menu Pengampu.</td>
</tr>
<tr>
<td>Siswa tidak melihat mapel</td>
<td>Siswa belum dimasukkan ke kelas, atau kelas itu belum punya pengampu.</td>
</tr>
<tr>
<td>Siswa tidak melihat materi atau tugas</td>
<td>Guru masih menyimpannya sebagai draf. Minta guru menerbitkannya.</td>
</tr>
<tr>
<td>Siswa tidak bisa mulai ujian</td>
<td>Jam dibuka belum tiba, tenggat sudah lewat, atau token kartu ujian salah.</td>
</tr>
<tr>
<td>Impor ditolak</td>
<td>Lihat keterangan di baris yang salah, perbaiki di Excel, lalu unggah lagi.</td>
</tr>
<tr>
<td>Kelas tidak ada di template siswa</td>
<td>Buat kelasnya dulu, lalu unduh ulang template.</td>
</tr>
<tr>
<td>Ada menu yang tidak tampil</td>
<td>Fiturnya belum menyala. Hubungi penyedia aplikasi.</td>
</tr>
<tr>
<td>Lupa password admin</td>
<td>Hubungi penyedia aplikasi untuk dibuatkan password baru.</td>
</tr>
</tbody></table>`},{number:14,title:`Menjaga keamanan`,html:`<ul>
<li>Jangan memakai satu akun admin bersama-sama. Buat akun admin sendiri untuk setiap petugas.</li>
<li>Jangan membagikan daftar password di grup. Bagikan kartu akun kepada pemiliknya.</li>
<li>Selalu tekan <strong>Keluar</strong> jika memakai komputer bersama.</li>
</ul>`}],r={title:e,intro:t,chapters:n};export{n as chapters,r as default,t as intro,e as title};