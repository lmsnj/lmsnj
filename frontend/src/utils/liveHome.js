// Fungsi murni Beranda Interaktif (data dari /api/dashboard/live/). Ada test-nya di liveHome.test.js.

const DAY = 86400
// Jam jadwal adalah jam sekolah (WIB), jadi tidak memakai zona waktu perangkat.
const WIB = 7 * 3600

/** Detik sejak tengah malam WIB untuk waktu `ms` (epoch, sudah mengikuti jam server). */
export const secondsOfDay = (ms) => (Math.floor(ms / 1000) + WIB) % DAY

/** "07:30:00" -> 27000. */
export function toSeconds(value) {
  const [hours, minutes, seconds = 0] = value.split(':').map(Number)
  return hours * 3600 + minutes * 60 + seconds
}

/** 27000 -> "07.30". */
export function clockText(seconds) {
  const pad = (value) => String(value).padStart(2, '0')
  return `${pad(Math.floor(seconds / 3600))}.${pad(Math.floor((seconds % 3600) / 60))}`
}

/** Hitung mundur: di bawah 1 jam "12:05", selebihnya "2 jam 10 mnt". */
export function countdown(seconds) {
  const left = Math.max(0, Math.round(seconds))
  if (left < 3600) {
    return `${Math.floor(left / 60)}:${String(left % 60).padStart(2, '0')}`
  }
  const minutes = Math.floor((left % 3600) / 60)
  return `${Math.floor(left / 3600)} jam${minutes ? ` ${minutes} mnt` : ''}`
}

export function lessonStatus(lesson, now) {
  if (now >= toSeconds(lesson.ends_at)) return 'done'
  return now >= toSeconds(lesson.starts_at) ? 'now' : 'upcoming'
}

/**
 * Keadaan pelajaran pada detik `now`: pelajaran yang berlangsung, berikutnya, sisa detik, dan persen
 * yang sudah berjalan. `phase`: 'now' | 'break' (menunggu berikutnya) | 'finished' | 'empty'.
 */
export function lessonState(lessons, now) {
  if (!lessons.length) return { phase: 'empty', current: null, next: null }
  const current = lessons.find((lesson) => lessonStatus(lesson, now) === 'now') ?? null
  const next = lessons.find((lesson) => lessonStatus(lesson, now) === 'upcoming') ?? null
  if (current) {
    const start = toSeconds(current.starts_at)
    const end = toSeconds(current.ends_at)
    return {
      phase: 'now',
      current,
      next,
      left: end - now,
      percent: Math.round(((now - start) / (end - start)) * 100),
    }
  }
  if (next) return { phase: 'break', current, next, left: toSeconds(next.starts_at) - now }
  return { phase: 'finished', current, next }
}

const dayName = new Intl.DateTimeFormat('id-ID', { weekday: 'short', timeZone: 'UTC' })
const dayTitle = new Intl.DateTimeFormat('id-ID', {
  weekday: 'long',
  day: 'numeric',
  month: 'long',
  timeZone: 'UTC',
})

/** Label tombol kalender: { name: "Kam", number: 31, title: "Kamis, 31 Desember" }. */
export function dayLabels(isoDate) {
  const date = new Date(`${isoDate}T00:00:00Z`)
  return { name: dayName.format(date), number: date.getUTCDate(), title: dayTitle.format(date) }
}

export const MISSION_KINDS = { assessment: 'Asesmen', task: 'Tugas', material: 'Materi' }

/**
 * Misi siswa = hal nyata yang belum selesai, urut dari yang paling mendesak: asesmen yang sedang
 * dibuka & tugas (menurut tenggat), lalu materi berikutnya tiap mapel (yang sudah dibuka lebih dulu).
 */
export function buildMissions(live, pendingTasks) {
  const locked = new Set(live.locked_tasks)
  const urgent = [
    ...live.open_assessments.map((item) => ({
      key: `assessment-${item.id}`,
      kind: 'assessment',
      title: item.title,
      subject: item.subject_name,
      at: item.at,
      to: `/siswa/asesmen/${item.id}`,
      action: 'Kerjakan',
    })),
    ...pendingTasks
      .filter((task) => !locked.has(task.id))
      .map((task) => ({
        key: `task-${task.id}`,
        kind: 'task',
        title: task.title,
        subject: task.subject_name,
        at: task.due_at,
        late: task.is_past_due,
        to: `/siswa/tugas/${task.id}`,
        action: 'Kerjakan',
      })),
  ].sort((a, b) => new Date(a.at) - new Date(b.at))
  const materials = live.subjects
    .filter((subject) => subject.next)
    .sort((a, b) => Number(b.next.opened) - Number(a.next.opened))
    .map((subject) => ({
      key: `material-${subject.next.id}`,
      kind: 'material',
      title: subject.next.title,
      subject: subject.subject_name,
      to: `/siswa/mapel/${subject.teaching_assignment}?tab=materi`,
      action: subject.next.opened ? 'Lanjutkan' : 'Mulai',
    }))
  return [...urgent, ...materials]
}

export const percentOf = (done, total) =>
  total ? Math.min(100, Math.round((done / total) * 100)) : 0

/** Papan kelas admin pada detik `now`: pelajaran yang berlangsung di setiap kelas (null = kosong). */
export function boardAt(classrooms, now) {
  return classrooms.map((classroom) => ({
    ...classroom,
    lesson: classroom.lessons.find((lesson) => lessonStatus(lesson, now) === 'now') ?? null,
  }))
}

/** Jam pelajaran paling awal & paling akhir hari ini (batas penggeser waktu); null jika tidak ada. */
export function boardRange(classrooms) {
  const lessons = classrooms.flatMap((classroom) => classroom.lessons)
  if (!lessons.length) return null
  return {
    start: Math.min(...lessons.map((lesson) => toSeconds(lesson.starts_at))),
    end: Math.max(...lessons.map((lesson) => toSeconds(lesson.ends_at))),
  }
}

/** Pelajaran hari ini yang sudah dimulai tetapi presensinya belum diisi (guru). */
export const missingAttendance = (lessons, now) =>
  lessons.filter((lesson) => !lesson.recorded && lessonStatus(lesson, now) !== 'upcoming')

/**
 * Langkah menyiapkan sekolah baru (admin), berurutan karena langkah berikutnya butuh data sebelumnya.
 * `done` dihitung dari data asli.
 */
export function setupSteps(stats, hasTimetable) {
  return [
    {
      id: 'teachers',
      label: 'Tambah guru',
      to: '/admin/pengguna?impor=1',
      done: stats.teachers > 0,
    },
    { id: 'classrooms', label: 'Buat kelas', to: '/admin/kelas', done: stats.classrooms > 0 },
    {
      id: 'students',
      label: 'Tambah siswa',
      to: '/admin/pengguna?impor=1',
      done: stats.students > 0,
    },
    { id: 'subjects', label: 'Isi mata pelajaran', to: '/admin/mapel', done: stats.subjects > 0 },
    {
      id: 'assignments',
      label: 'Atur guru pengampu',
      to: '/admin/pengampu',
      done: stats.teaching_assignments > 0,
    },
    { id: 'timetable', label: 'Impor jadwal pelajaran', to: '/admin/jadwal', done: hasTimetable },
  ]
}
