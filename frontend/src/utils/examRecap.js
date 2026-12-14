// Fungsi murni Rekap Soal Guru & Rekap Peserta Ujian (admin/panitia). Ada test-nya di examRecap.test.js.

// Status pengumpulan soal satu kelas-mapel (sama dengan apps/assessments/exam_recap.py).
export const COLLECTION_STATUS = {
  ready: { label: 'Soal lengkap', color: 'green' },
  no_key: { label: 'Kunci belum lengkap', color: 'amber' },
  empty: { label: 'Asesmen tanpa soal', color: 'red' },
  missing: { label: 'Belum membuat asesmen', color: 'red' },
}

export const EMPTY_RECAP_FILTERS = { search: '', grade: '', subject: '', status: '' }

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
      (!filters.grade || r.classroom.grade === filters.grade) &&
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
      (!filters.grade || r.classroom.grade === filters.grade) &&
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

// --- Bagikan ke grup WhatsApp (teks berformat WA: *tebal*, _miring_) ---

/** Judul kecil rekap: "SAS · SMKS Nurul Jadid · TA 2026/2027 · per 14 Desember 2026 10.30". */
function shareHeader(title, { q, year, school, now }) {
  const time = new Intl.DateTimeFormat('id-ID', { dateStyle: 'long', timeStyle: 'short' }).format(
    now,
  )
  return [
    `*${title}${q ? ` ${q.toUpperCase()}` : ''}*`,
    [school, year && `TA ${year}`].filter(Boolean).join(' · '),
    `Per ${time}`,
  ]
    .filter(Boolean)
    .join('\n')
}

/** Kelas-mapel yang belum siap, mis. "IPA X RPL 1 (belum membuat asesmen)". */
const pendingText = (rows) =>
  rows
    .filter((r) => r.status !== 'ready')
    .map(
      (r) =>
        `${r.subject.name} ${r.classroom.name} (${COLLECTION_STATUS[r.status].label.toLowerCase()})`,
    )
    .join(', ')

/** Teks WA Rekap Soal Guru: jumlah, daftar guru belum lengkap (+ apa yang kurang), daftar guru sudah. */
export function collectionShareText(teachers, info) {
  const done = teachers.filter((t) => t.state === 'done')
  const pending = teachers.filter((t) => t.state !== 'done')
  const lines = [
    shareHeader('REKAP PENGUMPULAN SOAL', info),
    '',
    `✅ Sudah lengkap: ${done.length} guru`,
    `⏳ Belum lengkap: ${pending.length} guru`,
  ]
  if (pending.length) {
    lines.push('', '*Guru yang BELUM lengkap:*')
    pending.forEach((t, i) =>
      lines.push(`${i + 1}. ${t.teacher.full_name} — ${pendingText(t.rows)}`),
    )
  }
  if (done.length) {
    lines.push('', '*Guru yang SUDAH lengkap:*')
    done.forEach((t, i) => lines.push(`${i + 1}. ${t.teacher.full_name}`))
  }
  if (pending.length)
    lines.push('', '_Mohon segera melengkapi soal & kunci jawaban. Terima kasih._')
  return lines.join('\n')
}

/** Teks WA Rekap Peserta Ujian: jumlah + siswa belum ikut dikelompokkan per kelas. */
export function participationShareText(rows, students, info) {
  const totals = participationTotals(rows)
  const percent = totals.seats ? Math.round((totals.submitted / totals.seats) * 100) : 0
  const lines = [
    shareHeader('REKAP PESERTA UJIAN', info),
    '',
    `📝 Asesmen: ${rows.length}`,
    `✅ Sudah ikut: ${totals.submitted} dari ${totals.seats} (${percent}%)`,
  ]
  if (totals.inProgress) lines.push(`⏳ Belum dikumpulkan: ${totals.inProgress}`)
  lines.push(`❌ Belum ikut: ${students.length} siswa`)
  let classroom = null
  let number = 0
  for (const s of students) {
    if (s.classroom.name !== classroom) {
      classroom = s.classroom.name
      number = 0
      lines.push('', `*${classroom}*`)
    }
    number += 1
    lines.push(`${number}. ${s.student.full_name} — ${s.missed.map((m) => m.subject).join(', ')}`)
  }
  if (students.length)
    lines.push('', '_Siswa di atas mohon menghubungi panitia untuk ujian susulan._')
  return lines.join('\n')
}

/** Tautan WhatsApp (pengguna memilih grup di WhatsApp). */
export const whatsAppUrl = (text) => `https://wa.me/?text=${encodeURIComponent(text)}`

/** Alamat halaman cetak/PDF rekap dengan penyaring yang sama dengan halaman asal. */
export function recapPrintUrl(kind, params, filters) {
  const query = new URLSearchParams({ jenis: kind, q: params.q ?? '' })
  if (params.year) query.set('year', params.year)
  for (const [key, value] of Object.entries(filters)) if (value) query.set(key, value)
  return `/cetak/rekap-ujian?${query}`
}
