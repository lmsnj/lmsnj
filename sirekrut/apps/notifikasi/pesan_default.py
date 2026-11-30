"""
Template pesan bawaan (SPEC 7.9). Sekolah dapat mengubah isi tiap kode di panel;
bila belum diubah, teks di sini yang dipakai. Placeholder yang tidak tersedia
untuk suatu pesan otomatis dikosongkan.
"""

# kode: (label, placeholder yang tersedia, isi bawaan)
TEMPLATE_BAWAAN = {
    "sambutan_minat": (
        "Sambutan setelah isi form minat (otomatis, mode gateway)",
        ["nama", "wali", "sekolah", "jurusan", "link"],
        "Halo Bapak/Ibu {wali}, terima kasih telah mendaftarkan minat ananda {nama} di {sekolah}. "
        "Tim Humas kami akan segera menghubungi Bapak/Ibu. Info sekolah: {link}",
    ),
    "followup": (
        "Follow-up calon",
        ["nama", "wali", "sekolah", "jurusan", "link"],
        "Halo Bapak/Ibu {wali}, kami dari tim Humas {sekolah}. Terima kasih atas minat ananda {nama}{jurusan} "
        "untuk bersekolah di {sekolah}. Apakah ada yang ingin ditanyakan tentang pendaftaran? Kami siap membantu.",
    ),
    "undangan_acara": (
        "Undangan acara",
        ["nama", "sekolah", "acara", "tanggal", "link"],
        "Halo {nama}, {sekolah} mengundang ke {acara} pada {tanggal}. Gratis! Daftar di: {link}",
    ),
    "terima_kasih_acara": (
        "Terima kasih setelah acara + ajakan daftar",
        ["nama", "sekolah", "acara", "link"],
        "Halo {nama}, terima kasih sudah mengikuti {acara} di {sekolah}. Semoga bermanfaat! "
        "Pendaftaran murid baru {sekolah} sudah dibuka. Info & daftar: {link}",
    ),
    "konfirmasi_daftar": (
        "Konfirmasi pendaftaran diterima (menunggu verifikasi)",
        ["nama", "sekolah", "no_pendaftaran", "link"],
        "Halo, pendaftaran {nama} di {sekolah} sudah kami terima dengan nomor *{no_pendaftaran}*. "
        "Berkas sedang kami periksa. Cek status: {link}",
    ),
    "berkas_terverifikasi": (
        "Berkas terverifikasi",
        ["nama", "sekolah", "no_pendaftaran", "link"],
        "Halo, berkas pendaftaran {nama} ({no_pendaftaran}) di {sekolah} sudah *terverifikasi*. "
        "Mohon tunggu pengumuman berikutnya. Cek status: {link}",
    ),
    "berkas_perbaikan": (
        "Permintaan perbaikan berkas",
        ["nama", "sekolah", "no_pendaftaran", "daftar_berkas"],
        "Halo, ada berkas pendaftaran {nama} ({no_pendaftaran}) di {sekolah} yang perlu diperbaiki: {daftar_berkas}. "
        "Mohon kirim ulang lewat WA ini atau datang ke sekolah.",
    ),
    "hasil_seleksi": (
        "Hasil seleksi: diterima",
        ["nama", "sekolah", "no_pendaftaran", "jurusan", "link"],
        "Selamat! {nama} ({no_pendaftaran}) *DITERIMA* di {sekolah}{jurusan}. "
        "Silakan lakukan daftar ulang. Info lengkap: {link}",
    ),
    "hasil_ditolak": (
        "Hasil seleksi: belum diterima",
        ["nama", "sekolah", "no_pendaftaran", "link"],
        "Halo, mohon maaf pendaftaran {nama} ({no_pendaftaran}) di {sekolah} belum dapat kami terima. "
        "Info lebih lanjut silakan balas pesan ini. Cek status: {link}",
    ),
    "pengingat_daftar_ulang": (
        "Pengingat daftar ulang",
        ["nama", "sekolah", "no_pendaftaran", "jurusan", "link"],
        "Halo, mengingatkan bahwa {nama} ({no_pendaftaran}) yang diterima di {sekolah}{jurusan} belum melakukan "
        "*daftar ulang*. Mohon segera datang/hubungi kami agar kursi tidak hangus. Info: {link}",
    ),
    "daftar_ulang_tercatat": (
        "Daftar ulang tercatat",
        ["nama", "sekolah", "no_pendaftaran", "tanggal"],
        "Terima kasih, daftar ulang {nama} ({no_pendaftaran}) di {sekolah} sudah tercatat pada {tanggal}. "
        "Sampai jumpa di tahun ajaran baru!",
    ),
    "mengundurkan_diri": (
        "Pengunduran diri tercatat",
        ["nama", "sekolah", "no_pendaftaran"],
        "Halo, pengunduran diri {nama} ({no_pendaftaran}) dari {sekolah} sudah kami catat. Terima kasih.",
    ),
    "pengingat_tugas": (
        "Pengingat tugas Humas (ke penanggung jawab)",
        ["nama", "sekolah", "tugas", "tenggat", "keadaan", "status"],
        "Halo {nama}, pengingat tugas Humas {sekolah}:\n*{tugas}*\nTenggat: {tenggat} ({keadaan}).\n"
        "Status saat ini: {status}. Mohon diperbarui di SIREKRUT. Terima kasih.",
    ),
    "pengingat_followup": (
        "Ringkasan follow-up harian (ke petugas)",
        ["nama", "sekolah", "jumlah", "daftar_calon", "link"],
        "Halo {nama}, hari ini ada {jumlah} calon {sekolah} yang perlu di-follow-up:\n{daftar_calon}\n"
        "Buka daftar: {link}",
    ),
    "undangan_perekrut": (
        "Kirim link ke perekrut",
        ["nama", "sekolah", "link", "link_dashboard"],
        "Halo {nama}, terima kasih sudah bersedia membantu promosi {sekolah}. "
        "Ini link pribadi Anda untuk dibagikan ke calon murid: {link}\n"
        "Pantau jumlah calon yang Anda ajak di sini (jangan dibagikan): {link_dashboard}",
    ),
    "bagikan_perekrut": (
        "Teks yang dibagikan perekrut",
        ["sekolah", "link"],
        "Info pendaftaran murid baru {sekolah}. Isi form singkat ini untuk mendapatkan info lengkap: {link}",
    ),
    "ke_humas": (
        "Pesan calon ke Humas (dari halaman terima kasih)",
        ["nama", "sekolah"],
        "Halo Humas {sekolah}, saya {nama} sudah mengisi form minat. Saya ingin bertanya tentang pendaftaran.",
    ),
}

KODE_CHOICES = [(k, v[0]) for k, v in TEMPLATE_BAWAAN.items()]
