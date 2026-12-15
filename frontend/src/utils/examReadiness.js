// Panel Kesiapan Ujian (Jadwal Ujian, panitia): label masalah, ringkasan, dan pengelompokan per sesi.
// Data dari GET /api/assessments/readiness/ (apps/assessments/readiness.py).

export const ISSUES = {
  missing: 'Belum ada asesmen terbit',
  multiple: 'Lebih dari satu asesmen terbit',
  no_questions: 'Asesmen terbit tanpa soal',
  no_key: 'Ada soal tanpa kunci',
  time: 'Jam beda dengan sesi kelas',
}

/** Tanggal hari ini di zona sekolah (Asia/Jakarta), bentuk YYYY-MM-DD untuk input date & API. */
export function todayKey(now = new Date()) {
  return new Intl.DateTimeFormat('en-CA', { timeZone: 'Asia/Jakarta' }).format(now)
}

/** { total, ready, problem, published, started, submitted, students } dari daftar baris. */
export function readinessSummary(rows) {
  const summary = {
    total: rows.length,
    ready: 0,
    problem: 0,
    students: 0,
    started: 0,
    submitted: 0,
  }
  for (const row of rows) {
    summary[row.issues.length ? 'problem' : 'ready'] += 1
    summary.students += row.students
    for (const a of row.assessments) {
      if (!a.is_published) continue
      summary.started += a.started
      summary.submitted += a.submitted
    }
  }
  return summary
}

/** Kelompok per sesi kelas (urut jam; tanpa sesi = terakhir). `onlyProblems` = hanya baris bermasalah. */
export function groupBySession(rows, onlyProblems = false) {
  const groups = new Map()
  for (const row of rows) {
    if (onlyProblems && !row.issues.length) continue
    const key = row.session ?? ''
    if (!groups.has(key)) groups.set(key, [])
    groups.get(key).push(row)
  }
  return [...groups.entries()]
    .sort(([a], [b]) => (a || '99').localeCompare(b || '99'))
    .map(([session, items]) => ({
      session,
      label: session ? `Sesi ${session}` : 'Sesi belum diketahui',
      rows: items,
    }))
}
