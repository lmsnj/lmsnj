// Kalender Jadwal Ujian (panitia): kelompok kartu, minggu, linimasa hari, bentrok, dan "Urungkan".
// Semua tanggal & jam memakai WIB, apa pun zona waktu perangkat. Ada test-nya di examCalendar.test.js.
import {
  EMPTY_SCHEDULE_FORM,
  formFromAssessment,
  isOpenWithoutSchedule,
  STATUS_TESTS,
} from './examSchedule.js'
import { clockLabel, dateKey } from './sasSchedule.js'

const DAY = 24 * 60 * 60 * 1000
const ms = (value) => new Date(value).getTime()

/** ISO -> "YYYY-MM-DDTHH:mm" WIB (isian datetime-local). */
export const wibLocal = (iso) => `${dateKey(ms(iso))}T${clockLabel(ms(iso)).replace('.', ':')}`

/** "YYYY-MM-DDTHH:mm" WIB -> ISO. */
export const wibIso = (local) => new Date(`${local}:00+07:00`).toISOString()

// Tanggal kalender ("2026-12-16") dihitung sebagai UTC tengah malam agar tidak bergeser.
const utc = (key) => new Date(`${key}T00:00:00Z`)
const format = (key, options) =>
  new Intl.DateTimeFormat('id-ID', { timeZone: 'UTC', ...options }).format(utc(key))

export const addDays = (key, days) =>
  new Date(utc(key).getTime() + days * DAY).toISOString().slice(0, 10)

/** Senin pada minggu yang memuat tanggal ini. */
export const weekStart = (key) => addDays(key, -((utc(key).getUTCDay() + 6) % 7))

export const daysFrom = (key, count) => Array.from({ length: count }, (_, i) => addDays(key, i))

export const dayLabel = (key) => ({
  name: format(key, { weekday: 'short' }),
  number: format(key, { day: 'numeric' }),
  month: format(key, { month: 'short' }),
  title: format(key, { weekday: 'long', day: 'numeric', month: 'long', year: 'numeric' }),
})

/** "14 – 20 Desember 2026" atau "28 Desember 2026 – 3 Januari 2027". */
export function weekTitle(start) {
  const end = addDays(start, 6)
  const full = { day: 'numeric', month: 'long', year: 'numeric' }
  const sameMonth = start.slice(0, 7) === end.slice(0, 7)
  return `${format(start, sameMonth ? { day: 'numeric' } : full)} – ${format(end, full)}`
}

export const minutesOf = (clock) => Number(clock.slice(0, 2)) * 60 + Number(clock.slice(3, 5))

export function addMinutes(clock, minutes) {
  const total = Math.min(minutesOf(clock) + minutes, 23 * 60 + 59)
  const pad = (n) => String(n).padStart(2, '0')
  return `${pad(Math.floor(total / 60))}:${pad(total % 60)}`
}

/** Jadwal satu asesmen dalam WIB; null jika belum punya jam dibuka. */
export function slotOf(a) {
  if (!a.opens_at) return null
  const opens = wibLocal(a.opens_at)
  const due = wibLocal(a.due_at)
  return {
    date: opens.slice(0, 10),
    start: opens.slice(11),
    end: due.slice(11),
    lastDate: due.slice(0, 10),
  }
}

/** Masih perlu dijadwalkan: tanpa jam dibuka, kecuali yang sudah terbit dan selesai. */
export const needsSchedule = STATUS_TESTS.noSchedule

const titleKey = (title) => title.toLowerCase().split(/\s+/).filter(Boolean).join(' ')

/**
 * Satu kartu = ujian yang sama (mapel + judul) pada jam yang sama, untuk satu atau banyak kelas.
 * Yang belum dijadwalkan digabung walau tenggat sementaranya berbeda.
 */
export function groupExams(list) {
  const groups = new Map()
  for (const a of list) {
    const time = a.opens_at ? `${ms(a.opens_at)}-${ms(a.due_at)}` : 'belum'
    const key = `${a.subject_id ?? a.subject_name}|${titleKey(a.title)}|${time}`
    if (!groups.has(key)) {
      groups.set(key, { key, title: a.title, subject: a.subject_name, slot: slotOf(a), items: [] })
    }
    groups.get(key).items.push(a)
  }
  const byClass = (x, y) =>
    x.classroom_name.localeCompare(y.classroom_name, 'id', { numeric: true })
  return [...groups.values()].map((g) => ({ ...g, items: g.items.sort(byClass) }))
}

export const PHASES = {
  open: { label: 'Terbuka tanpa jadwal', dot: 'bg-red-600', pill: 'bg-red-100 text-red-800' },
  live: { label: 'Berlangsung', dot: 'bg-amber-500', pill: 'bg-amber-100 text-amber-900' },
  empty: { label: 'Belum ada soal', dot: 'bg-red-600', pill: 'bg-red-100 text-red-800' },
  draft: { label: 'Draf', dot: 'bg-slate-400', pill: 'bg-slate-200 text-slate-700' },
  ready: { label: 'Terbit', dot: 'bg-ok-600', pill: 'bg-ok-100 text-ok-800' },
  done: { label: 'Selesai', dot: 'bg-slate-300', pill: 'bg-slate-100 text-slate-600' },
}

/** Keadaan satu kartu; yang paling perlu perhatian didahulukan. */
export function phaseOf(items, now) {
  if (items.some(isOpenWithoutSchedule)) return 'open'
  const scheduled = items.every((a) => a.opens_at)
  if (scheduled && items.every((a) => ms(a.due_at) < now)) return 'done'
  if (
    items.some((a) => a.is_published && a.opens_at && ms(a.opens_at) <= now && now <= ms(a.due_at))
  )
    return 'live'
  if (items.some((a) => !a.question_count)) return 'empty'
  return items.every((a) => a.is_published) ? 'ready' : 'draft'
}

/** { "2026-12-16": [kelompok urut jam] } untuk yang sudah dijadwalkan. */
export function groupsByDay(groups) {
  const days = {}
  for (const g of groups) if (g.slot) (days[g.slot.date] ??= []).push(g)
  for (const list of Object.values(days)) {
    list.sort(
      (x, y) =>
        x.slot.start.localeCompare(y.slot.start) || x.subject.localeCompare(y.subject, 'id'),
    )
  }
  return days
}

/** Tanggal pertama yang ditampilkan: hari ini bila minggu ini ada ujian, lalu ujian terdekat, lalu terakhir. */
export function startDate(days, today) {
  const dates = Object.keys(days).sort()
  const monday = weekStart(today)
  if (dates.some((d) => weekStart(d) === monday)) return today
  return dates.find((d) => d > today) ?? dates.at(-1) ?? today
}

/** Jam yang paling sering dipakai (maks. `limit`), urut jam: pilihan "sesi" di dialog. */
export function commonSessions(list, limit = 6) {
  const counts = new Map()
  for (const a of list) {
    const slot = slotOf(a)
    if (!slot || slot.date !== slot.lastDate) continue
    const key = `${slot.start}-${slot.end}`
    counts.set(key, (counts.get(key) ?? 0) + 1)
  }
  return [...counts]
    .sort((x, y) => y[1] - x[1])
    .slice(0, limit)
    .map(([key, count]) => ({ start: key.slice(0, 5), end: key.slice(6), count }))
    .sort((x, y) => x.start.localeCompare(y.start) || x.end.localeCompare(y.end))
}

/** Asesmen lain di kelas yang sama yang waktunya bertumpuk dengan rencana jadwal ini. */
export function findClashes(items, all, { date, start, end }) {
  if (!date || !start || !end) return []
  const ids = new Set(items.map((a) => a.id))
  const classes = new Set(items.map((a) => a.classroom_name))
  const from = ms(wibIso(`${date}T${start}`))
  const to = ms(wibIso(`${date}T${end}`))
  return all.filter(
    (a) =>
      !ids.has(a.id) &&
      a.opens_at &&
      classes.has(a.classroom_name) &&
      ms(a.opens_at) < to &&
      from < ms(a.due_at),
  )
}

const same = (items, pick) => new Set(items.map(pick)).size === 1

/**
 * Isian awal dialog. Jadwal yang seragam disalin; `date` = hari tempat kartu dijatuhkan.
 * Yang belum punya jam memakai sesi pertama yang tidak bertumpuk di kelasnya pada hari itu.
 */
export function initialForm(items, all, date = '') {
  const first = items[0]
  const uniform = same(items, (a) => `${a.opens_at}|${a.due_at}`)
  const duration = same(items, (a) => a.duration_minutes) ? first.duration_minutes : null
  const duration_minutes = duration ? String(duration) : ''
  if (uniform && first.opens_at) {
    const form = { ...formFromAssessment(first, wibLocal), duration_minutes }
    if (!date) return form
    if (form.mode === 'day') return { ...form, date }
    return {
      ...EMPTY_SCHEDULE_FORM,
      date,
      start: form.opens_at.slice(11),
      end: form.due_at.slice(11),
      duration_minutes,
    }
  }
  const sessions = commonSessions(all)
  const free = sessions.find((s) => !findClashes(items, all, { date, ...s }).length)
  const { start } = EMPTY_SCHEDULE_FORM
  const session = free ?? { start, end: addMinutes(start, duration || 90) }
  return { ...EMPTY_SCHEDULE_FORM, date, start: session.start, end: session.end, duration_minutes }
}

/** Permintaan untuk mengembalikan jadwal semula, dikelompokkan. Tenggat yang sudah lewat tidak bisa. */
export function undoRequests(items, now) {
  if (items.some((a) => ms(a.due_at) <= now)) return []
  const groups = new Map()
  for (const a of items) {
    const key = `${a.opens_at}|${a.due_at}|${a.duration_minutes}|${a.schedule_locked}`
    if (!groups.has(key)) {
      groups.set(key, {
        schedule: {
          assessments: [],
          opens_at: a.opens_at,
          due_at: a.due_at,
          duration_minutes: a.duration_minutes,
        },
        release: !a.schedule_locked, // dulu diatur guru: kuncinya dibuka lagi
      })
    }
    groups.get(key).schedule.assessments.push(a.id)
  }
  return [...groups.values()]
}

/** Linimasa satu hari: baris = kelas, balok = ujian (persen dari rentang jam), lajur jika bertumpuk. */
export function dayTimeline(list, date) {
  const entries = list
    .map((a) => ({ a, slot: slotOf(a) }))
    .filter(({ slot }) => slot?.date === date)
    .map(({ a, slot }) => ({
      a,
      from: minutesOf(slot.start),
      to: slot.lastDate === date ? minutesOf(slot.end) : 24 * 60,
    }))
  if (!entries.length) return { hours: [], rows: [] }
  const first = Math.floor(Math.min(...entries.map((e) => e.from)) / 60)
  const last = Math.max(first + 1, Math.ceil(Math.max(...entries.map((e) => e.to)) / 60))
  const span = (last - first) * 60
  const rows = new Map()
  for (const e of entries.sort((x, y) => x.from - y.from || x.to - y.to)) {
    const name = e.a.classroom_name
    if (!rows.has(name)) rows.set(name, { classroom: name, bars: [], ends: [] })
    const row = rows.get(name)
    let lane = row.ends.findIndex((end) => end <= e.from)
    if (lane < 0) lane = row.ends.length
    row.ends[lane] = e.to
    row.bars.push({
      assessment: e.a,
      lane,
      left: ((e.from - first * 60) / span) * 100,
      width: ((e.to - e.from) / span) * 100,
    })
  }
  return {
    hours: Array.from({ length: last - first }, (_, i) => first + i),
    rows: [...rows.values()]
      .map(({ classroom, bars, ends }) => ({ classroom, bars, lanes: ends.length }))
      .sort((x, y) => x.classroom.localeCompare(y.classroom, 'id', { numeric: true })),
  }
}

/** Kata depan judul yang sering dipakai ("SAS - Matematika" -> "SAS"), untuk tombol penyaring. */
export function titlePrefixes(list, minimum = 3) {
  const counts = new Map()
  for (const a of list) {
    const match = a.title.match(/^(.{2,30}?)\s*[-–:]\s+/)
    if (match) counts.set(match[1].trim(), (counts.get(match[1].trim()) ?? 0) + 1)
  }
  return [...counts]
    .filter(([, count]) => count >= minimum)
    .sort((x, y) => y[1] - x[1])
    .slice(0, 5)
    .map(([label]) => label)
}
