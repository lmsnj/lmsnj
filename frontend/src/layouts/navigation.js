import {
  Activity,
  Archive,
  BookOpenText,
  BookOpen,
  BookOpenCheck,
  BookUser,
  CalendarClock,
  CalendarDays,
  CalendarSync,
  ChartColumn,
  CircleHelp,
  ChartNoAxesCombined,
  ClipboardCheck,
  ClipboardPen,
  GraduationCap,
  House,
  IdCard,
  LogIn,
  NotebookPen,
  Library,
  Megaphone,
  Presentation,
  Settings,
  MessagesSquare,
  Building2,
  FileWarning,
  FileCheck2,
  Gauge,
  Palette,
  School,
  ShieldCheck,
  SlidersHorizontal,
  Sparkles,
  Trophy,
  UserCheck,
  UserX,
  KeyRound,
  UserRound,
  Wallet,
  Users,
} from 'lucide-react'
import { ROLES } from '../utils/constants'

/**
 * Menu navigasi per peran. Satu-satunya tempat mengatur menu; dipakai sidebar, pencarian menu,
 * penunjuk halaman di bar atas, dan "Mau ke mana?" di Beranda.
 *
 * Bentuk: { home, groups: [{ id, label, info, icon, color, items }], account }
 * - Kelompok disusun menurut KEGIATAN pengguna (mengajar, ujian, nilai, ...), bukan urutan fitur
 *   dibuat. Fitur baru = taruh di kelompok yang cocok, jangan membuat bagian "Lainnya".
 * - `color` kelompok: lihat utils/menuColors.js.
 *
 * Item:
 * - `to`    : halaman yang SUDAH ada (route di routes/AppRoutes.jsx).
 * - `info`  : penjelasan singkat (Beranda & pencarian menu).
 * - `soon`  : fitur belum dibuat -> tampil nonaktif dengan label "Segera" (jangan diberi `to`).
 * - `badge` : 'chat' = jumlah pesan belum dibaca, 'letters' = surat belum dibaca.
 * - `feature`: kode fitur baru (registry.py backend); item hanya tampil jika fitur itu menyala di
 *              sekolah aktif (disaring DashboardLayout lewat utils/settings.js::filterNavByFeatures).
 * - `access`: izin khusus selain peran, mis. 'monitoring' = hanya jabatan pimpinan yang diberi akses
 *             (dicek DashboardLayout lewat /api/monitoring/access/; backend tetap memeriksa).
 */
const PROFILE = { label: 'Profil Saya', icon: UserRound, to: '/profil' }
// Buku panduan digital & PDF per peran (pages/guide/).
const guideItem = (home) => ({ label: 'Panduan', icon: CircleHelp, to: `${home}/panduan` })
const home = (to) => ({ label: 'Beranda', icon: House, to })

const CHAT = {
  label: 'Ruang Obrolan',
  icon: MessagesSquare,
  to: '/obrolan',
  badge: 'chat',
  info: 'Berkirim pesan langsung',
}
const ANNOUNCEMENTS = {
  label: 'Pengumuman',
  icon: Megaphone,
  to: '/pengumuman',
  info: 'Kabar dari sekolah dan kelas',
}
const TIMETABLE = {
  label: 'Jadwal Pelajaran',
  icon: CalendarDays,
  info: 'Jadwal mingguan per hari dan jam',
}
// Surat teguran dari Kepala Sekolah untuk guru (Monitoring Tahap 8b).
const MY_LETTERS = {
  label: 'Surat Saya',
  icon: FileWarning,
  to: '/surat',
  feature: 'monitoring',
  badge: 'letters',
  info: 'Surat dari Kepala Sekolah',
}
// Monitoring progres guru (Mapel Umum Tahap 8): Kepala Sekolah, Waka, Super Admin (sesuai pengaturan).
const MONITORING = {
  label: 'Monitoring Guru',
  icon: Activity,
  to: '/monitoring',
  feature: 'monitoring',
  access: 'monitoring',
  info: 'Keaktifan mengajar setiap guru',
}
// Rapor dan Buku Induk (docs/PRD-rapor.md): dua menu terpisah, hanya tampil jika fitur `rapor` menyala.
const RAPOR = {
  label: 'Rapor',
  icon: NotebookPen,
  to: '/rapor',
  feature: 'rapor',
  info: 'Isi nilai, periksa, dan cetak rapor',
}
const BUKU_INDUK = {
  label: 'Buku Induk',
  icon: BookUser,
  to: '/buku-induk',
  feature: 'rapor',
  info: 'Identitas, orang tua, foto, dan riwayat siswa',
}

const communication = (...items) => ({
  id: 'komunikasi',
  label: 'Komunikasi',
  info: 'Pesan dan pengumuman',
  icon: MessagesSquare,
  color: 'rose',
  items,
})

// Menu panitia ujian: admin, dan guru yang ditunjuk admin (Jadwal Ujian -> Panitia Ujian).
const committeeItems = (base, extra = {}) => [
  {
    label: 'Jadwal Ujian',
    icon: CalendarClock,
    to: `${base}/jadwal-ujian`,
    info: 'Atur jam, terbitkan, dan cek kesiapan ujian',
    ...extra,
  },
  {
    label: 'Rekap Soal Guru',
    icon: FileCheck2,
    to: `${base}/rekap-soal`,
    info: 'Guru yang sudah dan belum membuat soal',
    ...extra,
  },
  {
    label: 'Rekap Peserta Ujian',
    icon: UserX,
    to: `${base}/rekap-peserta-ujian`,
    info: 'Siswa yang belum ikut dan remedial',
    ...extra,
  },
  {
    label: 'Bank Soal',
    icon: Archive,
    to: `${base}/bank-soal`,
    info: 'Kumpulan soal dan mutu tiap soal',
    ...extra,
  },
]

// Admin yayasan masuk ke akun pengguna lain (lihat pages/admin/ImpersonatePage.jsx).
const SCHOOL_LIST = {
  label: 'Daftar Sekolah',
  icon: Building2,
  to: '/admin/sekolah',
  info: 'Tambah dan kelola sekolah',
}
const IMPERSONATE = {
  label: 'Masuk sebagai Pengguna',
  icon: LogIn,
  to: '/admin/masuk-sebagai',
  access: 'impersonate', // Super Admin, atau dicentang di Hak Akses
  info: 'Melihat aplikasi dari akun pengguna lain',
}

// Ceklis fitur per jabatan & per akun guru (pages/admin/AccessPage.jsx); berlaku untuk sekolah yang dibuka.
const ACCESS = {
  label: 'Hak Akses',
  icon: KeyRound,
  to: '/admin/hak-akses',
  info: 'Pilih fitur admin untuk pimpinan dan guru',
}

// Menu admin dipakai juga oleh Super Admin di sekolah yang sedang dibuka (`foundation`).
const adminNavigation = (foundation = false) => ({
  home: home('/admin'),
  groups: [
    {
      id: 'data',
      label: 'Data Sekolah',
      info: 'Akun, buku induk, kelas, dan mapel',
      icon: School,
      color: 'orange',
      items: [
        {
          label: 'Pengguna',
          icon: Users,
          to: '/admin/pengguna',
          info: 'Akun siswa, guru, dan admin',
        },
        BUKU_INDUK,
        {
          label: 'Ruang Kelas',
          icon: School,
          to: '/admin/kelas',
          info: 'Kelas, wali kelas, dan siswanya',
        },
        {
          label: 'Mata Pelajaran',
          icon: Library,
          to: '/admin/mapel',
          info: 'Daftar mapel yang diajarkan',
        },
        {
          label: 'Pengampu',
          icon: GraduationCap,
          to: '/admin/pengampu',
          info: 'Guru mengajar mapel apa di kelas mana',
        },
        {
          label: 'Tahun Ajaran Baru',
          icon: CalendarSync,
          to: '/admin/tahun-ajaran',
          info: 'Kenaikan kelas dan kelulusan',
        },
      ],
    },
    {
      id: 'belajar',
      label: 'Pembelajaran',
      info: 'Media, jadwal, dan presensi',
      icon: BookOpenText,
      color: 'green',
      items: [
        {
          label: 'Media Interaktif',
          icon: Sparkles,
          to: '/admin/media-interaktif',
          info: 'Susun pembelajaran interaktif (MPI)',
        },
        { ...TIMETABLE, to: '/admin/jadwal' },
        {
          label: 'Rekap Presensi',
          icon: UserCheck,
          to: '/admin/presensi',
          info: 'Kehadiran siswa per kelas',
        },
      ],
    },
    {
      id: 'ujian',
      label: 'Ujian',
      info: 'Jadwal, kartu, soal, dan pengawasan',
      icon: ClipboardPen,
      color: 'violet',
      items: [
        ...committeeItems('/admin'),
        {
          label: 'Syarat & Kartu Ujian',
          icon: IdCard,
          to: '/admin/ujian',
          info: 'Kelayakan peserta dan cetak kartu',
        },
        {
          label: 'Pengawasan Ujian',
          icon: ShieldCheck,
          to: '/admin/pengawasan',
          info: 'Pantau siswa saat ujian berlangsung',
        },
      ],
    },
    {
      id: 'nilai',
      label: 'Nilai & Rapor',
      info: 'Rapor dan rekap nilai',
      icon: NotebookPen,
      color: 'blue',
      items: [
        RAPOR,
        {
          label: 'Laporan Nilai',
          icon: ChartColumn,
          to: '/admin/laporan',
          info: 'Rekap nilai tugas dan ujian per kelas',
        },
      ],
    },
    {
      id: 'pantau',
      label: 'Pemantauan',
      info: 'Perkembangan sekolah',
      icon: Gauge,
      color: 'cyan',
      items: [
        {
          label: 'Statistik Sekolah',
          icon: ChartNoAxesCombined,
          to: '/admin/statistik',
          info: 'Grafik siswa, kehadiran, dan nilai',
        },
        MONITORING,
        {
          label: 'Status Pembayaran',
          icon: Wallet,
          to: '/admin/pembayaran',
          info: 'Pelunasan siswa per periode tagihan',
        },
      ],
    },
    communication({ ...ANNOUNCEMENTS, label: 'Pengumuman Sekolah' }, CHAT),
    {
      id: 'pengaturan',
      label: 'Pengaturan',
      info: 'Identitas dan aturan sekolah',
      icon: Settings,
      color: 'slate',
      items: [
        // Di mode yayasan halaman yang sama = identitas aplikasi.
        {
          label: 'Identitas Sekolah',
          icon: Palette,
          to: '/admin/identitas',
          info: 'Nama, logo, dan slogan',
        },
        {
          label: 'Pengaturan Pembelajaran',
          icon: SlidersHorizontal,
          to: '/admin/pengaturan-pembelajaran',
          info: 'Aturan nilai, kuis, dan saklar fitur',
        },
        ...(foundation ? [ACCESS, SCHOOL_LIST] : []),
        IMPERSONATE,
      ],
    },
  ],
  account: [guideItem('/admin'), PROFILE],
})

// Super Admin yang belum membuka sekolah: ringkasan semua sekolah & pengaturan aplikasi.
const FOUNDATION_NAVIGATION = {
  home: home('/admin'),
  groups: [
    {
      id: 'sekolah',
      label: 'Sekolah',
      info: 'Sekolah dan penggunanya',
      icon: Building2,
      color: 'orange',
      items: [SCHOOL_LIST, IMPERSONATE],
    },
    {
      id: 'belajar',
      label: 'Pembelajaran',
      info: 'Media untuk semua sekolah',
      icon: BookOpenText,
      color: 'green',
      items: [
        {
          label: 'Pustaka Media',
          icon: Sparkles,
          to: '/admin/media-interaktif',
          info: 'Media interaktif yang dibagikan ke sekolah',
        },
      ],
    },
    communication(CHAT),
    {
      id: 'pengaturan',
      label: 'Pengaturan',
      info: 'Identitas aplikasi',
      icon: Settings,
      color: 'slate',
      items: [
        {
          label: 'Identitas Aplikasi',
          icon: Palette,
          to: '/admin/identitas',
          info: 'Nama dan logo aplikasi',
        },
      ],
    },
  ],
  account: [guideItem('/admin'), PROFILE],
}

const TEACHER_NAVIGATION = {
  home: home('/guru'),
  groups: [
    {
      id: 'mengajar',
      label: 'Mengajar',
      info: 'Kelas, materi, tugas, dan sesi',
      icon: Presentation,
      color: 'green',
      items: [
        {
          label: 'Ruang Kelas',
          icon: School,
          to: '/guru/kelas',
          info: 'Kelas yang Anda ajar beserta isinya',
        },
        {
          label: 'Materi Pembelajaran',
          icon: BookOpen,
          to: '/guru/materi',
          info: 'Modul, video, dan tautan untuk siswa',
        },
        {
          label: 'Media Interaktif',
          icon: Sparkles,
          to: '/guru/media-interaktif',
          info: 'Susun pembelajaran interaktif (MPI)',
        },
        {
          label: 'Tugas & Nilai',
          icon: ClipboardCheck,
          to: '/guru/tugas',
          info: 'Bagikan tugas dan nilai jawaban',
        },
        {
          label: 'Sesi Mengajar',
          icon: CalendarClock,
          to: '/guru/sesi',
          info: 'Pertemuan dan presensi kelas',
        },
        { ...TIMETABLE, to: '/guru/jadwal' },
      ],
    },
    {
      id: 'ujian',
      label: 'Ujian',
      info: 'Soal SAS, kartu, dan pengawasan',
      icon: ClipboardPen,
      color: 'violet',
      items: [
        {
          label: 'Sumatif Akhir Semester (SAS)',
          icon: ClipboardPen,
          to: '/guru/asesmen',
          info: 'Buat soal dan lihat hasil ujian',
        },
        {
          label: 'Panduan SAS',
          icon: BookOpenCheck,
          to: '/guru/panduan-sas',
          info: 'Langkah menyiapkan ujian',
        },
        {
          label: 'Pengawasan Ujian',
          icon: ShieldCheck,
          to: '/guru/pengawasan',
          info: 'Pantau siswa saat ujian berlangsung',
        },
        {
          label: 'Syarat & Kartu Ujian',
          icon: IdCard,
          to: '/guru/ujian',
          info: 'Kelayakan peserta dan cetak kartu',
        },
      ],
    },
    {
      id: 'panitia',
      label: 'Panitia Ujian',
      info: 'Khusus guru yang ditunjuk',
      icon: CalendarClock,
      color: 'cyan',
      items: committeeItems('/guru', { access: 'committee' }),
    },
    {
      id: 'nilai',
      label: 'Rapor & Wali Kelas',
      info: 'Rapor, buku induk, dan kelas perwalian',
      icon: NotebookPen,
      color: 'blue',
      items: [
        RAPOR,
        BUKU_INDUK,
        {
          label: 'Laporan Kelas Wali',
          icon: ChartColumn,
          to: '/guru/laporan',
          info: 'Rekap nilai kelas yang Anda walikan',
        },
        {
          label: 'Presensi Kelas Wali',
          icon: UserCheck,
          to: '/guru/presensi',
          info: 'Kehadiran kelas yang Anda walikan',
        },
      ],
    },
    {
      id: 'pantau',
      label: 'Pimpinan',
      info: 'Pemantauan oleh pimpinan',
      icon: Gauge,
      color: 'orange',
      items: [MONITORING],
    },
    communication(ANNOUNCEMENTS, CHAT, MY_LETTERS),
  ],
  account: [guideItem('/guru'), PROFILE],
}

const STUDENT_NAVIGATION = {
  home: home('/siswa'),
  groups: [
    {
      id: 'belajar',
      label: 'Belajar',
      info: 'Mapel, materi, dan media interaktif',
      icon: BookOpenText,
      color: 'green',
      items: [
        {
          label: 'Ruang Kelas',
          icon: School,
          to: '/siswa/mapel',
          info: 'Semua mapel dan guru di kelasmu',
        },
        {
          label: 'Media Interaktif',
          icon: Sparkles,
          to: '/siswa/media',
          info: 'Belajar sambil bermain dan kumpulkan bintang',
        },
        {
          label: 'Materi Pembelajaran',
          icon: BookOpen,
          to: '/siswa/materi',
          info: 'Modul, video, dan tautan dari guru',
        },
      ],
    },
    {
      id: 'ujian',
      label: 'Tugas & Ujian',
      info: 'Yang harus kamu kerjakan',
      icon: ClipboardPen,
      color: 'violet',
      items: [
        {
          label: 'Tugas',
          icon: ClipboardCheck,
          to: '/siswa/tugas',
          info: 'Kerjakan dan kumpulkan tugas',
        },
        {
          label: 'Sumatif Akhir Semester (SAS)',
          icon: ClipboardPen,
          to: '/siswa/asesmen',
          info: 'Ujian, remedial, dan hasilnya',
        },
      ],
    },
    {
      id: 'nilai',
      label: 'Hasil Belajar',
      info: 'Nilai, rapor, dan kehadiran',
      icon: Trophy,
      color: 'orange',
      items: [
        {
          label: 'Nilai & Progres',
          icon: Trophy,
          to: '/siswa/nilai',
          info: 'Nilai tugas dan catatan guru',
        },
        // rapor Final yang sudah dirilis sekolah (RPT-G04); tampil hanya jika fitur `rapor` menyala
        {
          label: 'Rapor Saya',
          icon: NotebookPen,
          to: '/siswa/rapor',
          feature: 'rapor',
          info: 'Rapor yang sudah dibagikan sekolah',
        },
        {
          label: 'Kehadiran Saya',
          icon: UserCheck,
          to: '/siswa/presensi',
          info: 'Rekap hadir, sakit, izin, dan alpa',
        },
      ],
    },
    {
      id: 'jadwal',
      label: 'Jadwal',
      info: 'Pelajaran dan sesi kelas',
      icon: CalendarDays,
      color: 'blue',
      items: [
        { ...TIMETABLE, to: '/siswa/jadwal' },
        {
          label: 'Jadwal Sesi',
          icon: CalendarClock,
          to: '/siswa/sesi',
          info: 'Pertemuan yang dibuat guru',
        },
      ],
    },
    communication(ANNOUNCEMENTS, CHAT),
  ],
  account: [guideItem('/siswa'), PROFILE],
}

const NAVIGATION = {
  [ROLES.ADMIN]: adminNavigation(),
  [ROLES.TEACHER]: TEACHER_NAVIGATION,
  [ROLES.STUDENT]: STUDENT_NAVIGATION,
}
const FOUNDATION_IN_SCHOOL = adminNavigation(true)

/** Menu untuk user ini. `school` = sekolah yang sedang dibuka (null = mode yayasan). */
export function navigationFor(role, school) {
  if (role !== ROLES.FOUNDATION) return NAVIGATION[role]
  return school ? FOUNDATION_IN_SCHOOL : FOUNDATION_NAVIGATION
}
