// Fungsi murni Rekap Soal Guru & Rekap Peserta Ujian (admin/panitia). Ada test-nya di examRecap.test.js.

// Status pengumpulan soal satu kelas-mapel (sama dengan apps/assessments/exam_recap.py).
export const COLLECTION_STATUS = {
  ready: { label: 'Soal lengkap', color: 'green' },
  no_key: { label: 'Kunci belum lengkap', color: 'amber' },
  empty: { label: 'Asesmen tanpa soal', color: 'red' },
  missing: { label: 'Belum membuat asesmen', color: 'red' },
}

// `grades` = tingkat yang ikut ujian (kosong = semua), mis. ['X', 'XI'] saat kelas XII prakerin.
export const EMPTY_RECAP_FILTERS = { search: '', grades: [], subject: '', status: '' }

const inGrades = (filters, grade) => !filters.grades?.length || filters.grades.includes(grade)

const text = (value) => (value || '').toLowerCase()

/** Nilai unik terurut (pilihan penyaring), mis. nama mapel atau tingkat. */
export function uniqueSorted(list, pick) {
  return [...new Set(list.map(pick))].sort((a, b) => a.localeCompare(b, 'id', { numeric: true }))
}

/** Saring baris pengampu: nama guru / kelas / mapel, tingkat, mapel, dan status per guru. */
export function filterCollection(rows, filters) {
  const term = text(filters.search).trim()
  return rows.filter(
    (r) =>
      (!term ||
        text(r.teacher.full_name).includes(term) ||
        text(r.classroom.name).includes(term) ||
        text(r.subject.name).includes(term)) &&
      inGrades(filters, r.classroom.grade) &&
      (!filters.subject || r.subject.name === filters.subject),
  )
}

/**
 * Kelompokkan baris pengampu per guru. Guru "sudah" jika SEMUA kelas-mapelnya berstatus ready,
 * "sebagian" jika ada yang ready, selain itu "belum".
 */
export function groupByTeacher(rows) {
  const teachers = new Map()
  for (const row of rows) {
    const entry = teachers.get(row.teacher.id) ?? { teacher: row.teacher, rows: [], done: 0 }
    entry.rows.push(row)
    if (row.status === 'ready') entry.done += 1
    teachers.set(row.teacher.id, entry)
  }
  return [...teachers.values()].map((t) => ({
    ...t,
    total: t.rows.length,
    state: t.done === t.rows.length ? 'done' : t.done ? 'partial' : 'none',
  }))
}

export const TEACHER_STATES = {
  done: { label: 'Sudah lengkap', color: 'green' },
  partial: { label: 'Sebagian', color: 'amber' },
  none: { label: 'Belum', color: 'red' },
}

/** Penyaring status guru ('' = semua, 'done', 'pending' = sebagian + belum). */
export function filterTeachers(teachers, state) {
  if (!state) return teachers
  return teachers.filter((t) => (state === 'done' ? t.state === 'done' : t.state !== 'done'))
}

/** Isi CSV Rekap Soal Guru: satu baris per kelas-mapel. */
export function collectionCsvRows(teachers) {
  const rows = []
  for (const t of teachers) {
    for (const r of t.rows) {
      rows.push([
        rows.length + 1,
        t.teacher.full_name,
        t.teacher.nip || '',
        r.subject.name,
        r.classroom.name,
        COLLECTION_STATUS[r.status].label,
        r.assessments.map((a) => `${a.title} (${a.question_count} soal)`).join(', '),
      ])
    }
  }
  return rows
}

// --- Rekap Peserta Ujian ---

/** Saring baris asesmen: judul / kelas / mapel, tingkat, mapel; `status` 'absent' = ada yang belum ikut. */
export function filterParticipation(rows, filters) {
  const term = text(filters.search).trim()
  return rows.filter(
    (r) =>
      (!term ||
        text(r.title).includes(term) ||
        text(r.classroom.name).includes(term) ||
        text(r.subject.name).includes(term)) &&
      inGrades(filters, r.classroom.grade) &&
      (!filters.subject || r.subject.name === filters.subject) &&
      (filters.status !== 'absent' || r.absent.length > 0),
  )
}

/** Jumlah keseluruhan: kursi ujian (siswa x asesmen), sudah mengumpulkan, sedang, belum ikut. */
export function participationTotals(rows) {
  return rows.reduce(
    (sum, r) => ({
      seats: sum.seats + r.student_count,
      submitted: sum.submitted + r.submitted,
      inProgress: sum.inProgress + r.in_progress.length,
      absent: sum.absent + r.absent.length,
    }),
    { seats: 0, submitted: 0, inProgress: 0, absent: 0 },
  )
}

/**
 * Balik daftar "belum ikut" menjadi per siswa: [{ student, classroom, missed: [asesmen] }],
 * urut kelas lalu nama. Dipakai untuk daftar ujian susulan.
 */
export function absentByStudent(rows) {
  const students = new Map()
  for (const r of rows) {
    for (const s of r.absent) {
      const entry = students.get(s.id) ?? { student: s, classroom: r.classroom, missed: [] }
      entry.missed.push({ id: r.id, title: r.title, subject: r.subject.name, due_at: r.due_at })
      students.set(s.id, entry)
    }
  }
  return [...students.values()].sort(
    (a, b) =>
      a.classroom.name.localeCompare(b.classroom.name, 'id', { numeric: true }) ||
      a.student.full_name.localeCompare(b.student.full_name, 'id'),
  )
}

/** Isi CSV siswa yang belum ikut: satu baris per siswa-asesmen. */
export function absentCsvRows(students) {
  const rows = []
  for (const s of students) {
    for (const m of s.missed) {
      rows.push([
        rows.length + 1,
        s.classroom.name,
        s.student.nis || '',
        s.student.full_name,
        m.subject,
        m.title,
      ])
    }
  }
  return rows
}

// --- Bagikan ke grup WhatsApp: teks RINGKAS per tingkat (rincian nama ada di PDF) ---

const ROMAN = { I: 1, V: 5, X: 10, L: 50 }
/** Nilai angka romawi tingkat ("XI" -> 11) agar urutan VII, VIII, IX benar; selain romawi = 999. */
function gradeValue(grade) {
  if (!/^[IVXL]+$/.test(grade)) return 999
  let total = 0
  for (let i = 0; i < grade.length; i++) {
    const value = ROMAN[grade[i]]
    total += value < (ROMAN[grade[i + 1]] ?? 0) ? -value : value
  }
  return total
}
export const sortGrades = (grades) =>
  [...grades].sort((a, b) => gradeValue(a) - gradeValue(b) || a.localeCompare(b, 'id'))

/** Judul: "*Rekap Peserta Ujian SAS*" + "_Data sementara, 14 Desember 2026 pukul 10.30_". */
function shareHeader(title, { q, school, now }) {
  const date = new Intl.DateTimeFormat('id-ID', { dateStyle: 'long' }).format(now)
  const time = new Intl.DateTimeFormat('id-ID', { timeStyle: 'short' }).format(now)
  return [
    `*${title}${q ? ` ${q.toUpperCase()}` : ''}*`,
    school,
    `_Data sementara, ${date} pukul ${time}_`,
  ]
    .filter(Boolean)
    .join('\n')
}

/** Satu blok per tingkat: judul tebal, baris "✅ Kelas X: 54 Siswa", lalu total tebal. */
function gradeBlock(title, icon, counts, grades, unit) {
  const total = grades.reduce((sum, g) => sum + (counts[g] ?? 0), 0)
  return [
    `*${title}:*`,
    ...grades.map((g) => `${icon} Kelas ${g}: ${counts[g] ?? 0} ${unit}`),
    `${icon} *Total: ${total} ${unit}*`,
  ]
}

const countBy = (items, key) => {
  const counts = {}
  for (const item of items) counts[key(item)] = (counts[key(item)] ?? 0) + 1
  return counts
}

/** Mapel yang belum siap (tanpa kelas, agar ringkas; rincian kelas ada di PDF): "IPA, PAI". */
export function pendingSubjects(rows) {
  return [...new Set(rows.filter((r) => r.status !== 'ready').map((r) => r.subject.name))].join(
    ', ',
  )
}

/**
 * Teks WA Rekap Soal Guru: kelas-mapel yang soalnya sudah / belum lengkap per tingkat, lalu setiap guru
 * yang belum lengkap beserta mapelnya (satu baris per guru, lihat `pendingSubjects`).
 */
export function collectionShareText(teachers, info) {
  const rows = teachers.flatMap((t) => t.rows)
  const grades = sortGrades(new Set(rows.map((r) => r.classroom.grade)))
  const grade = (r) => r.classroom.grade
  const pending = teachers.filter((t) => t.state !== 'done')
  const lines = [
    shareHeader('Rekap Pengumpulan Soal', info),
    '',
    ...gradeBlock(
      'Soal Sudah Lengkap',
      '✅',
      countBy(
        rows.filter((r) => r.status === 'ready'),
        grade,
      ),
      grades,
      'Mapel',
    ),
    '',
    ...gradeBlock(
      'Soal Belum Lengkap',
      '❌',
      countBy(
        rows.filter((r) => r.status !== 'ready'),
        grade,
      ),
      grades,
      'Mapel',
    ),
  ]
  if (pending.length) {
    lines.push('', `*Guru yang Belum Lengkap (${pending.length}):*`)
    pending.forEach((t, n) =>
      lines.push(`${n + 1}. ${t.teacher.full_name} — ${pendingSubjects(t.rows)}`),
    )
  }
  return lines.join('\n')
}

/**
 * Teks WA Rekap Peserta Ujian per tingkat, dihitung per SISWA: "belum" = ada minimal satu asesmen yang
 * belum ia ikuti (sama dengan tab Siswa Belum Ikut), "sudah" = sisa siswa kelasnya. Nama ada di PDF.
 */
export function participationShareText(rows, students, info) {
  const classrooms = new Map()
  for (const r of rows) {
    const size = classrooms.get(r.classroom.id)?.size ?? 0
    classrooms.set(r.classroom.id, {
      grade: r.classroom.grade,
      size: Math.max(size, r.student_count),
    })
  }
  const grades = sortGrades(new Set([...classrooms.values()].map((c) => c.grade)))
  const totals = {}
  for (const c of classrooms.values()) totals[c.grade] = (totals[c.grade] ?? 0) + c.size
  const absent = countBy(students, (s) => s.classroom.grade)
  const present = Object.fromEntries(grades.map((g) => [g, totals[g] - (absent[g] ?? 0)]))
  const lines = [
    shareHeader('Rekap Peserta Ujian', info),
    '',
    ...gradeBlock('Sudah Ikut Semua Ujian', '✅', present, grades, 'Siswa'),
    '',
    ...gradeBlock('Belum Ikut Ujian', '❌', absent, grades, 'Siswa'),
  ]
  if (students.length) lines.push('', '_Nama siswa & mapelnya ada di PDF terlampir._')
  return lines.join('\n')
}

/** Tautan WhatsApp (pengguna memilih grup di WhatsApp). */
export const whatsAppUrl = (text) => `https://wa.me/?text=${encodeURIComponent(text)}`

/** Alamat halaman cetak/PDF rekap dengan penyaring yang sama dengan halaman asal. */
export function recapPrintUrl(kind, params, filters) {
  const query = new URLSearchParams({ jenis: kind, q: params.q ?? '' })
  if (params.year) query.set('year', params.year)
  for (const [key, value] of Object.entries(filters)) {
    const text = Array.isArray(value) ? value.join(',') : value
    if (text) query.set(key, text)
  }
  return `/cetak/rekap-ujian?${query}`
}

// --- Daftar Siswa Remedial (lembar tempel di lab, GET /assessments/remedial-list/) ---

/** Kelompokkan siswa remedial per kelas (urut nama kelas), hanya tingkat yang dicentang. */
export function remedialByClass(rows, grades = []) {
  const groups = new Map()
  for (const row of rows) {
    if (grades.length && !grades.includes(row.classroom.grade)) continue
    const group = groups.get(row.classroom.id) ?? { classroom: row.classroom, students: [] }
    group.students.push(row)
    groups.set(row.classroom.id, group)
  }
  return [...groups.values()].sort((a, b) =>
    a.classroom.name.localeCompare(b.classroom.name, 'id', { numeric: true }),
  )
}

/** Teks jadwal remedial, mis. "Sabtu, 26 Desember 2026 pukul 07.30–13.30" (hari sama) atau dua tanggal. */
export function remedialScheduleText(schedule) {
  if (!schedule?.due_at) return ''
  const day = new Intl.DateTimeFormat('id-ID', { dateStyle: 'full', timeZone: 'Asia/Jakarta' })
  const time = new Intl.DateTimeFormat('id-ID', { timeStyle: 'short', timeZone: 'Asia/Jakarta' })
  const due = new Date(schedule.due_at)
  if (!schedule.opens_at) return `sampai ${day.format(due)} pukul ${time.format(due)}`
  const opens = new Date(schedule.opens_at)
  if (day.format(opens) === day.format(due)) {
    return `${day.format(opens)} pukul ${time.format(opens)}–${time.format(due)}`
  }
  return `${day.format(opens)} pukul ${time.format(opens)} sampai ${day.format(due)} pukul ${time.format(due)}`
}

/** Alamat halaman cetak Daftar Siswa Remedial (kata judul, tahun ajaran, tingkat yang dicentang). */
export function remedialPrintUrl(params, filters) {
  const query = new URLSearchParams({ q: params.q ?? '' })
  if (params.year) query.set('year', params.year)
  if (filters.grades?.length) query.set('grades', filters.grades.join(','))
  return `/cetak/daftar-remedial?${query}`
}

/** Alamat Dokumen Ujian (Daftar Hadir & Berita Acara) untuk `exam` = 'susulan' / 'remedial'. */
export function examDocumentsUrl(exam, params) {
  return `/cetak/dokumen-ujian?${new URLSearchParams({ ujian: exam, q: params.q ?? '' })}`
}
