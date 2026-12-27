// Fungsi murni data wali kelas (RPT-D05): kelengkapan per siswa dan isian sekaligus.

const hasDays = (s) => [s.sick, s.permit, s.absent].some((v) => v !== null && v !== undefined)

export const HOMEROOM_PARTS = [
  { id: 'attendance', label: 'Ketidakhadiran', done: hasDays },
  { id: 'note', label: 'Catatan', done: (s) => Boolean(s.homeroom_note) },
  { id: 'extras', label: 'Ekstrakurikuler', done: (s) => s.extras.length > 0 },
  { id: 'co', label: 'Kokurikuler', done: (s) => Boolean(s.co_curricular) },
]

export function homeroomProgress(students) {
  return HOMEROOM_PARTS.map(({ id, label, done }) => ({
    id,
    label,
    done: students.filter(done).length,
    total: students.length,
  }))
}

/** Bagian yang masih harus diisi wali kelas (kokurikuler otomatis dari nilai, ekskul boleh kosong). */
export function missingParts(student) {
  return HOMEROOM_PARTS.filter(
    (p) => (p.id === 'attendance' || p.id === 'note') && !p.done(student),
  ).map((p) => p.label)
}

/** Isian jumlah hari: '' = kosong; selain itu bilangan bulat 0-200 (sama dengan backend). */
export function parseDays(text) {
  const value = String(text ?? '').trim()
  if (value === '') return { ok: true, value: null }
  if (!/^\d{1,3}$/.test(value) || Number(value) > 200) return { ok: false, value: null }
  return { ok: true, value: Number(value) }
}

/** Daftar ekskul lengkap satu siswa setelah `extra` ditambahkan (ekskul yang sama diganti, lainnya tetap). */
export function mergeExtra(student, extra) {
  const rows = student.extras.map(({ extracurricular, score, description }) => ({
    extracurricular,
    score,
    description,
  }))
  const index = rows.findIndex((e) => e.extracurricular === extra.extracurricular)
  if (index < 0) return [...rows, extra]
  return rows.map((e, i) => (i === index ? extra : e))
}

/**
 * Isian sekaligus untuk `students` terpilih -> { records, skipped }.
 * note: hanya siswa yang catatannya kosong, kecuali `overwrite`; zero: S/I/A yang kosong menjadi 0.
 */
export function bulkRecords(kind, students, value) {
  const records = []
  for (const s of students) {
    if (kind === 'extra') records.push({ student: s.id, extras: mergeExtra(s, value) })
    else if (kind === 'note' && (value.overwrite || !s.homeroom_note))
      records.push({ student: s.id, homeroom_note: value.text })
    else if (kind === 'zero' && [s.sick, s.permit, s.absent].some((v) => v === null))
      records.push({
        student: s.id,
        sick: s.sick ?? 0,
        permit: s.permit ?? 0,
        absent: s.absent ?? 0,
      })
  }
  return { records, skipped: students.length - records.length }
}
