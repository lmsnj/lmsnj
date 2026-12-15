// Halaman SAS siswa (/siswa/asesmen): status, hitung mundur, linimasa, dan warna mapel.
// Semua fungsi menerima `now` (milidetik, sudah dikoreksi ke jam SERVER) agar jam komputer lab
// yang salah tidak memengaruhi status. Jadwal (opens_at, due_at) berasal dari guru/panitia.

export const TIME_ZONE = 'Asia/Jakarta'

const MINUTE = 60 * 1000
const HOUR = 60 * MINUTE
const DAY = 24 * HOUR

/** Selisih jam server dan jam perangkat (ms). Tanpa jam server = 0 (pakai jam perangkat). */
export function clockOffset(serverTime, deviceNow = Date.now()) {
  const server = new Date(serverTime).getTime()
  return Number.isFinite(server) ? server - deviceNow : 0
}

const time = (value) => (value ? new Date(value).getTime() : null)

/** Jam dibuka; kosong = sejak terbit (dianggap sudah dibuka). */
export function openTime(a) {
  return time(a.opens_at)
}

/** Sudah dikumpulkan (bukan sedang dikerjakan). */
export function isSubmitted(a) {
  return Boolean(a.my_attempt) && a.my_attempt.status !== 'in_progress'
}

/**
 * Status otomatis:
 * - submitted: sudah dikumpulkan (kapan pun; tidak bisa dikerjakan lagi dari halaman ini)
 * - upcoming: sebelum jam dibuka
 * - ongoing: antara jam dibuka dan tenggat
 * - missed: tenggat lewat dan belum dikumpulkan
 */
export function sasStatus(a, now) {
  if (isSubmitted(a)) return 'submitted'
  const opens = openTime(a)
  if (opens !== null && now < opens) return 'upcoming'
  if (now <= time(a.due_at)) return 'ongoing'
  return 'missed'
}

export const STATUS_INFO = {
  upcoming: { label: 'Belum dibuka', pill: 'bg-sky-100 text-sky-800', dot: 'bg-blue-600' },
  ongoing: {
    label: 'Sedang berlangsung',
    pill: 'bg-amber-100 text-amber-900',
    dot: 'bg-amber-500',
  },
  submitted: {
    label: 'Sudah dikumpulkan',
    pill: 'bg-brand-100 text-brand-800',
    dot: 'bg-brand-600',
  },
  missed: { label: 'Terlewat', pill: 'bg-orange-100 text-orange-800', dot: 'bg-orange-600' },
}

/** Pil penyaring daftar (urutan tampil). */
export const FILTERS = [
  { id: 'all', label: 'Semua' },
  { id: 'upcoming', label: 'Belum dibuka' },
  { id: 'ongoing', label: 'Berlangsung' },
  { id: 'submitted', label: 'Sudah dikumpulkan' },
  { id: 'missed', label: 'Terlewat' },
]

export function countByStatus(list, now) {
  const counts = { all: list.length, upcoming: 0, ongoing: 0, submitted: 0, missed: 0 }
  for (const a of list) counts[sasStatus(a, now)] += 1
  return counts
}

/** Urutan linimasa & daftar: jam dibuka (cadangan: tenggat), lalu id. */
export function sortBySchedule(list) {
  const key = (a) => openTime(a) ?? time(a.due_at)
  return [...list].sort((x, y) => key(x) - key(y) || x.id - y.id)
}

/**
 * Ujian terdekat untuk kartu hero: yang sedang berlangsung (tenggat paling dekat) lebih dulu,
 * lalu yang akan dibuka paling cepat. null = tidak ada lagi yang bisa dikerjakan.
 */
export function nextExam(list, now) {
  const ongoing = list
    .filter((a) => sasStatus(a, now) === 'ongoing')
    .sort((x, y) => time(x.due_at) - time(y.due_at))
  if (ongoing.length)
    return { assessment: ongoing[0], status: 'ongoing', target: time(ongoing[0].due_at) }
  const upcoming = sortBySchedule(list.filter((a) => sasStatus(a, now) === 'upcoming'))
  if (upcoming.length)
    return { assessment: upcoming[0], status: 'upcoming', target: openTime(upcoming[0]) }
  return null
}

/** Sisa waktu -> kotak hari/jam/menit/detik (tidak pernah negatif). */
export function countdownParts(ms) {
  const total = Math.max(0, Math.floor(ms / 1000))
  return {
    days: Math.floor(total / 86400),
    hours: Math.floor((total % 86400) / 3600),
    minutes: Math.floor((total % 3600) / 60),
    seconds: total % 60,
  }
}

/** Lama waktu singkat: "3 hari", "5 jam", "40 menit" (minimal 1 menit). */
export function durationLabel(ms) {
  if (ms >= DAY) return `${Math.floor(ms / DAY)} hari`
  if (ms >= HOUR) return `${Math.floor(ms / HOUR)} jam`
  return `${Math.max(1, Math.ceil(ms / MINUTE))} menit`
}

/** Keterangan relatif di kartu tiket. */
export function relativeLabel(a, now) {
  const status = sasStatus(a, now)
  if (status === 'upcoming') return `Dibuka dalam ${durationLabel(openTime(a) - now)}`
  if (now <= time(a.due_at)) return `Ditutup dalam ${durationLabel(time(a.due_at) - now)}`
  return 'Sudah ditutup'
}

/** Tanggal kalender di zona Asia/Jakarta, mis. "2026-12-16" (untuk "hari ini"). */
export function dateKey(ms) {
  return new Intl.DateTimeFormat('en-CA', { timeZone: TIME_ZONE }).format(new Date(ms))
}

/** Ujian dibuka hari ini (WIB). */
export function isToday(a, now) {
  const start = openTime(a) ?? time(a.due_at)
  return dateKey(start) === dateKey(now)
}

/** Pil kuning "Hari ini · 5 jam lagi" hanya untuk ujian hari ini yang belum dibuka. */
export function todayLabel(a, now) {
  if (!isToday(a, now) || sasStatus(a, now) !== 'upcoming') return null
  return `Hari ini · ${durationLabel(openTime(a) - now)} lagi`
}

/** Kartu disorot: ujian hari ini (belum lewat) atau sedang berlangsung. */
export function isHighlighted(a, now) {
  const status = sasStatus(a, now)
  return status === 'ongoing' || (status === 'upcoming' && isToday(a, now))
}

const part = (ms, options) =>
  new Intl.DateTimeFormat('id-ID', { timeZone: TIME_ZONE, ...options }).format(new Date(ms))

/** Bagian tanggal untuk kotak tiket: { day: "RAB", date: "16", month: "DES" }. */
export function dateBox(ms) {
  return {
    day: part(ms, { weekday: 'short' }).replace('.', '').toUpperCase(),
    date: part(ms, { day: 'numeric' }),
    month: part(ms, { month: 'short' }).replace('.', '').toUpperCase(),
  }
}

/** "10.30" (WIB). */
export function clockLabel(ms) {
  return part(ms, { hour: '2-digit', minute: '2-digit', hour12: false }).replace(':', '.')
}

/** "Rabu, 16 Desember 2026". */
export function longDate(ms) {
  return part(ms, { weekday: 'long', day: 'numeric', month: 'long', year: 'numeric' })
}

/** "Sabtu, 10.30" untuk titik linimasa. */
export function weekdayClock(ms) {
  return `${part(ms, { weekday: 'long' })}, ${clockLabel(ms)}`
}

/** "10.30 – 11.45 WIB"; tanpa jam dibuka = hanya tenggat. */
export function windowLabel(a) {
  const due = time(a.due_at)
  const opens = openTime(a)
  if (opens === null) return `Tenggat ${clockLabel(due)} WIB`
  const sameDay = dateKey(opens) === dateKey(due)
  const end = sameDay
    ? clockLabel(due)
    : `${dateBox(due).date} ${dateBox(due).month} ${clockLabel(due)}`
  return `${clockLabel(opens)} – ${end} WIB`
}

/** Tombol "Kerjakan sekarang" hanya saat berlangsung & tidak terkunci materi. */
export function canWorkNow(a, now) {
  return sasStatus(a, now) === 'ongoing' && !a.locked_by_material
}

// Warna kotak tanggal per mapel (token di index.css). Kelas ditulis lengkap agar terbaca Tailwind.
export const SUBJECT_COLORS = [
  { bg: 'bg-subject-1', text: 'text-subject-1', border: 'border-subject-1' },
  { bg: 'bg-subject-2', text: 'text-subject-2', border: 'border-subject-2' },
  { bg: 'bg-subject-3', text: 'text-subject-3', border: 'border-subject-3' },
  { bg: 'bg-subject-4', text: 'text-subject-4', border: 'border-subject-4' },
  { bg: 'bg-subject-5', text: 'text-subject-5', border: 'border-subject-5' },
  { bg: 'bg-subject-6', text: 'text-subject-6', border: 'border-subject-6' },
]

function hashText(text) {
  let hash = 0
  for (const char of String(text)) hash = (hash * 31 + char.charCodeAt(0)) >>> 0
  return hash
}

/** Warna tetap per mapel: dari id mapel (cadangan: nama mapel). */
export function subjectColor(a) {
  const index =
    a.subject_id != null
      ? Number(a.subject_id) % SUBJECT_COLORS.length
      : hashText(a.subject_name) % SUBJECT_COLORS.length
  return SUBJECT_COLORS[index]
}

/** Inisial nama untuk kartu profil: "A. Zainuddin Bagir" -> "AZ". */
export function initials(name) {
  const words = String(name ?? '')
    .replace(/[^\p{L}\s]/gu, ' ')
    .split(/\s+/)
    .filter(Boolean)
  return (
    words
      .slice(0, 2)
      .map((w) => w[0])
      .join('') || '?'
  ).toUpperCase()
}
