import {
  Archive,
  Activity,
  BookOpen,
  BookOpenCheck,
  CalendarClock,
  CalendarDays,
  CalendarSync,
  ChartColumn,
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
  MessagesSquare,
  Building2,
  FileWarning,
  FileCheck2,
  Palette,
  School,
  ShieldCheck,
  SlidersHorizontal,
  Sparkles,
  Trophy,
  UserCheck,
  UserX,
  UserRound,
  Wallet,
  Users,
} from 'lucide-react'
import { ROLES } from '../utils/constants'

/**
 * Menu navigasi per peran. Satu-satunya tempat mengatur menu.
 *
 * - `to`    : halaman yang SUDAH ada (route di routes/AppRoutes.jsx).
 * - `soon`  : fitur belum dibuat -> tampil nonaktif dengan label "Segera" (jangan diberi `to`).
 * - `end`   : aktif hanya jika alamatnya persis sama (untuk Beranda).
 * - `badge` : 'chat' = tampilkan jumlah pesan belum dibaca.
 * - `more`  : item di bagian "Lainnya" pada sidebar.
 * - `feature`: kode fitur baru (registry.py backend); item hanya tampil jika fitur itu menyala di
 *              sekolah aktif (disaring DashboardLayout lewat utils/settings.js::filterNavByFeatures).
 * - `access`: izin khusus selain peran, mis. 'monitoring' = hanya jabatan pimpinan yang diberi akses
 *             (dicek DashboardLayout lewat /api/monitoring/access/; backend tetap memeriksa).
 */
const PROFILE = { label: 'Profil Saya', icon: UserRound, to: '/profil' }
const CHAT = { label: 'Ruang Obrolan', icon: MessagesSquare, to: '/obrolan', badge: 'chat' }
const TIMETABLE = { label: 'Jadwal Pelajaran', icon: CalendarDays }
const ANNOUNCEMENTS = { label: 'Pengumuman', icon: Megaphone, to: '/pengumuman' }
// Surat teguran dari Kepala Sekolah untuk guru (Monitoring Tahap 8b); badge = surat belum dibaca.
const MY_LETTERS = {
  label: 'Surat Saya',
  icon: FileWarning,
  to: '/surat',
  feature: 'monitoring',
  badge: 'letters',
}
// Monitoring progres guru (Mapel Umum Tahap 8): Kepala Sekolah, Waka, Super Admin (sesuai pengaturan).
const MONITORING = {
  label: 'Monitoring Guru',
  icon: Activity,
  to: '/monitoring',
  feature: 'monitoring',
  access: 'monitoring',
}

// Rapor & Buku Induk (docs/PRD-rapor.md): hanya tampil jika fitur `rapor` menyala.
const RAPOR = { label: 'Rapor & Buku Induk', icon: NotebookPen, to: '/rapor', feature: 'rapor' }

// Studio Media Interaktif; di mode yayasan = Pustaka Media global.
const MEDIA_STUDIO = { label: 'Media Interaktif', icon: Sparkles, to: '/admin/media-interaktif' }

// Menu admin dipakai juga oleh admin yayasan (di sekolah yang sedang dibuka).
const ADMIN_MAIN = [
  { label: 'Beranda', icon: House, to: '/admin', end: true },
  { label: 'Pengguna', icon: Users, to: '/admin/pengguna' },
  { label: 'Ruang Kelas', icon: School, to: '/admin/kelas' },
  { label: 'Mata Pelajaran', icon: Library, to: '/admin/mapel' },
  { label: 'Pengampu', icon: GraduationCap, to: '/admin/pengampu' },
  CHAT,
]
const ADMIN_MORE = [
  { ...TIMETABLE, to: '/admin/jadwal' },
  { label: 'Statistik Sekolah', icon: ChartNoAxesCombined, to: '/admin/statistik' },
  MONITORING,
  RAPOR,
  { label: 'Laporan Nilai', icon: ChartColumn, to: '/admin/laporan' },
  { label: 'Rekap Presensi', icon: UserCheck, to: '/admin/presensi' },
  { label: 'Status Pembayaran', icon: Wallet, to: '/admin/pembayaran' },
  { label: 'Ujian & Kartu Ujian', icon: IdCard, to: '/admin/ujian' },
  { label: 'Jadwal Ujian', icon: CalendarClock, to: '/admin/jadwal-ujian' },
  { label: 'Rekap Soal Guru', icon: FileCheck2, to: '/admin/rekap-soal' },
  { label: 'Rekap Peserta Ujian', icon: UserX, to: '/admin/rekap-peserta-ujian' },
  { label: 'Bank Soal', icon: Archive, to: '/admin/bank-soal' },
  { label: 'Pengawasan Ujian', icon: ShieldCheck, to: '/admin/pengawasan' },
  { ...ANNOUNCEMENTS, label: 'Pengumuman Sekolah' },
  { label: 'Tahun Ajaran Baru', icon: CalendarSync, to: '/admin/tahun-ajaran' },
  MEDIA_STUDIO,
]
// Identitas sekolah yang sedang dibuka; di mode yayasan halaman yang sama = identitas yayasan.
const IDENTITY = { label: 'Identitas Sekolah', icon: Palette, to: '/admin/identitas' }
// Aturan penilaian, kuis, LKPD & saklar fitur sekolah yang dibuka (apps/school_settings).
const LEARNING_SETTINGS = {
  label: 'Pengaturan Pembelajaran',
  icon: SlidersHorizontal,
  to: '/admin/pengaturan-pembelajaran',
}
const SCHOOL_LIST = { label: 'Daftar Sekolah', icon: Building2, to: '/admin/sekolah' }
// Admin yayasan masuk ke akun pengguna lain (lihat pages/admin/ImpersonatePage.jsx).
const IMPERSONATE = { label: 'Masuk sebagai Pengguna', icon: LogIn, to: '/admin/masuk-sebagai' }

// Admin yayasan punya dua mode:
// - mode yayasan (belum membuka sekolah): ringkasan semua sekolah & pengaturan yayasan;
// - membuka satu sekolah (lewat "Ganti Sekolah"): menu admin sekolah itu.
const FOUNDATION_HOME = {
  main: [
    { label: 'Beranda', icon: House, to: '/admin', end: true },
    SCHOOL_LIST,
    IMPERSONATE,
    { ...MEDIA_STUDIO, label: 'Pustaka Media' },
    CHAT,
  ],
  more: [{ ...IDENTITY, label: 'Identitas Aplikasi' }, PROFILE],
}

/** Menu untuk user ini. `school` = sekolah yang sedang dibuka (null = mode yayasan). */
export function navigationFor(role, school) {
  if (role !== ROLES.FOUNDATION) return NAVIGATION[role]
  if (!school) return FOUNDATION_HOME
  return {
    main: ADMIN_MAIN,
    more: [...ADMIN_MORE, IDENTITY, LEARNING_SETTINGS, SCHOOL_LIST, IMPERSONATE, PROFILE],
  }
}

export const NAVIGATION = {
  [ROLES.ADMIN]: {
    main: ADMIN_MAIN,
    more: [...ADMIN_MORE, IDENTITY, LEARNING_SETTINGS, PROFILE],
  },
  [ROLES.TEACHER]: {
    main: [
      { label: 'Beranda', icon: House, to: '/guru', end: true },
      { label: 'Ruang Kelas', icon: School, to: '/guru/kelas' },
      { label: 'Materi Pembelajaran', icon: BookOpen, to: '/guru/materi' },
      { label: 'Media Interaktif', icon: Sparkles, to: '/guru/media-interaktif' },
      { label: 'Tugas & Nilai', icon: ClipboardCheck, to: '/guru/tugas' },
      { label: 'Sumatif Akhir Semester (SAS)', icon: ClipboardPen, to: '/guru/asesmen' },
      { label: 'Panduan SAS', icon: BookOpenCheck, to: '/guru/panduan-sas' },
      CHAT,
    ],
    more: [
      ANNOUNCEMENTS,
      { ...TIMETABLE, to: '/guru/jadwal' },
      { label: 'Sesi Mengajar', icon: CalendarClock, to: '/guru/sesi' },
      { label: 'Laporan Kelas Wali', icon: ChartColumn, to: '/guru/laporan' },
      { label: 'Presensi Kelas Wali', icon: UserCheck, to: '/guru/presensi' },
      { label: 'Syarat & Kartu Ujian', icon: IdCard, to: '/guru/ujian' },
      { label: 'Pengawasan Ujian', icon: ShieldCheck, to: '/guru/pengawasan' },
      // Menu panitia ujian: hanya guru yang ditunjuk admin (Jadwal Ujian -> Panitia Ujian).
      { label: 'Jadwal Ujian', icon: CalendarClock, to: '/guru/jadwal-ujian', access: 'committee' },
      { label: 'Rekap Soal Guru', icon: FileCheck2, to: '/guru/rekap-soal', access: 'committee' },
      {
        label: 'Rekap Peserta Ujian',
        icon: UserX,
        to: '/guru/rekap-peserta-ujian',
        access: 'committee',
      },
      { label: 'Bank Soal', icon: Archive, to: '/guru/bank-soal', access: 'committee' },
      MONITORING,
      RAPOR,
      MY_LETTERS,
      PROFILE,
    ],
  },
  [ROLES.STUDENT]: {
    main: [
      { label: 'Beranda', icon: House, to: '/siswa', end: true },
      { label: 'Ruang Kelas', icon: School, to: '/siswa/mapel' },
      { label: 'Materi Pembelajaran', icon: BookOpen, to: '/siswa/materi' },
      { label: 'Tugas', icon: ClipboardCheck, to: '/siswa/tugas' },
      { label: 'Sumatif Akhir Semester (SAS)', icon: ClipboardPen, to: '/siswa/asesmen' },
      CHAT,
    ],
    more: [
      { label: 'Nilai & Progres', icon: Trophy, to: '/siswa/nilai' },
      // rapor Final yang sudah dirilis sekolah (RPT-G04); tampil hanya jika fitur `rapor` menyala
      { label: 'Rapor Saya', icon: NotebookPen, to: '/siswa/rapor', feature: 'rapor' },
      { label: 'Kehadiran Saya', icon: UserCheck, to: '/siswa/presensi' },
      ANNOUNCEMENTS,
      { ...TIMETABLE, to: '/siswa/jadwal' },
      { label: 'Jadwal Sesi', icon: CalendarClock, to: '/siswa/sesi' },
      PROFILE,
    ],
  },
}
