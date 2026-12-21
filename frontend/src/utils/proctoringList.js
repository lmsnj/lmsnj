// Fungsi murni daftar menu Pengawasan Ujian (pages/ProctoringPage.jsx). `now` dalam milidetik.

export const PHASES = {
  live: { label: 'Berlangsung', order: 0 },
  upcoming: { label: 'Belum dibuka', order: 1 },
  ended: { label: 'Sudah ditutup', order: 2 },
}

export const EMPTY_PROCTOR_FILTERS = {
  day: '',
  phase: '',
  grade: '',
  subject: '',
  session: '',
  search: '',
  mine: false,
}

const pad = (n) => String(n).padStart(2, '0')

/** "2026-12-22" menurut jam perangkat. */
export function dayKey(value) {
  const d = new Date(value)
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`
}

/** "08.00" */
export function clock(value) {
  const d = new Date(value)
  return `${pad(d.getHours())}.${pad(d.getMinutes())}`
}

/** live / upcoming / ended */
export function examPhase(row, now) {
  if (new Date(row.due_at).getTime() <= now) return 'ended'
  if (row.opens_at && new Date(row.opens_at).getTime() > now) return 'upcoming'
  return 'live'
}

/** Hari ujian. Asesmen tanpa jam dibuka yang masih berjalan dihitung hari ini. */
export function rowDay(row, now) {
  if (row.opens_at) return dayKey(row.opens_at)
  return examPhase(row, now) === 'live' ? dayKey(now) : dayKey(row.due_at)
}

/** Sesi = jam dibuka; '' jika asesmen tidak dijadwalkan. */
export const rowSession = (row) => (row.opens_at ? clock(row.opens_at) : '')

/** [{ day, count }] urut tanggal. */
export function examDays(rows, now) {
  const counts = {}
  for (const row of rows) {
    const day = rowDay(row, now)
    counts[day] = (counts[day] ?? 0) + 1
  }
  return Object.keys(counts)
    .sort()
    .map((day) => ({ day, count: counts[day] }))
}

/** Hari yang dibuka pertama kali: hari ini, atau hari ujian berikutnya, atau yang terakhir. */
export function defaultDay(days, now) {
  const today = dayKey(now)
  return (days.find((d) => d.day >= today) ?? days.at(-1))?.day ?? ''
}

// Pencarian: utamakan yang memuat frasa utuh dalam satu kolom ("rpl 1" tidak ikut menampilkan RPL 2).
// Jika tidak ada, tiap kata boleh dari kolom berbeda ("rpl 1 informatika").
function searchExams(rows, search) {
  const phrase = search.trim().toLowerCase().replace(/\s+/g, ' ')
  if (!phrase) return rows
  const fields = (row) =>
    [row.classroom_name, row.subject_name, row.title, ...(row.proctor_names ?? [])].map(
      (text) => ` ${text.toLowerCase()}`,
    )
  const exact = rows.filter((row) => fields(row).some((text) => text.includes(` ${phrase}`)))
  if (exact.length) return exact
  const words = phrase.split(' ')
  return rows.filter((row) => words.every((word) => fields(row).join(' ').includes(word)))
}

/** `skip` = nama penyaring yang diabaikan (untuk menghitung isi pilihannya sendiri). */
export function filterExams(rows, filters, now, skip = '') {
  const on = (key) => key !== skip && filters[key]
  const matches = rows.filter((row) => {
    if (on('day') && rowDay(row, now) !== filters.day) return false
    if (on('phase') && examPhase(row, now) !== filters.phase) return false
    if (on('grade') && row.grade !== filters.grade) return false
    if (on('subject') && row.subject_name !== filters.subject) return false
    if (on('session') && rowSession(row) !== filters.session) return false
    if (on('mine') && !row.is_proctor) return false
    return true
  })
  return on('search') ? searchExams(matches, filters.search) : matches
}

export function countPhases(rows, now) {
  const counts = { live: 0, upcoming: 0, ended: 0 }
  for (const row of rows) counts[examPhase(row, now)] += 1
  return counts
}

/** Kelompok per hari + sesi: [{ key, day, session, rows }]; kelas urut nama ("X RPL 2" sebelum "X RPL 10"). */
export function groupSessions(rows, now) {
  const groups = {}
  for (const row of rows) {
    const day = rowDay(row, now)
    const session = rowSession(row)
    const key = `${day} ${session || 'z'}` // tanpa jam buka = paling akhir di hari itu
    groups[key] ??= { key, day, session, rows: [] }
    groups[key].rows.push(row)
  }
  return Object.values(groups)
    .sort((a, b) => a.key.localeCompare(b.key))
    .map((group) => ({
      ...group,
      rows: group.rows.sort((a, b) =>
        a.classroom_name.localeCompare(b.classroom_name, 'id', { numeric: true }),
      ),
    }))
}

/** "45 dtk", "12 mnt", "1 jam 5 mnt", "2 hari" */
export function durationText(ms) {
  const seconds = Math.max(0, Math.floor(ms / 1000))
  if (seconds < 60) return `${seconds} dtk`
  const minutes = Math.floor(seconds / 60)
  if (minutes < 60) return `${minutes} mnt`
  const hours = Math.floor(minutes / 60)
  if (hours < 24) return `${hours} jam${minutes % 60 ? ` ${minutes % 60} mnt` : ''}`
  return `${Math.floor(hours / 24)} hari`
}

/** "Dibuka 25 mnt lagi" / "Ditutup 1 jam 5 mnt lagi" / "Ditutup 11.45" */
export function countdownText(row, now) {
  const phase = examPhase(row, now)
  if (phase === 'upcoming')
    return `Dibuka ${durationText(new Date(row.opens_at).getTime() - now)} lagi`
  if (phase === 'live') return `Ditutup ${durationText(new Date(row.due_at).getTime() - now)} lagi`
  return `Ditutup ${clock(row.due_at)}`
}
