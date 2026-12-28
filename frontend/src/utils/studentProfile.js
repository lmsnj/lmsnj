import { formatDay, STUDENT_SECTIONS } from './rapor.js'

// Fungsi murni profil siswa di Buku Induk (RPT-B07): kelengkapan biodata, urutan semester, dan sorotan nilai.

// Tidak semua siswa punya wali atau telepon rumah, jadi keduanya tidak mengurangi kelengkapan.
const OPTIONAL = new Set([
  'phone',
  'guardian_name',
  'guardian_address',
  'guardian_phone',
  'guardian_job',
])

const isFilled = (value) => value !== null && value !== undefined && value !== ''

/** { percent, missing: [label] }; null bila biodata tidak dikirim backend (bukan admin / wali kelasnya). */
export function completeness(student) {
  if (!student || !('birth_date' in student)) return null
  const fields = STUDENT_SECTIONS.flatMap((s) => s.fields).filter(([name]) => !OPTIONAL.has(name))
  const missing = fields.filter(([name]) => !isFilled(student[name])).map(([, label]) => label)
  if (!student.has_photo) missing.push('Pas foto')
  const total = fields.length + 1
  return { percent: Math.round(((total - missing.length) * 100) / total), missing }
}

/** Isi satu kolom biodata (`field` dari STUDENT_SECTIONS) sebagai teks; null = belum diisi. */
export function fieldText(student, [name, , type]) {
  const value = student[name]
  if (!isFilled(value)) return null
  if (type === 'date') return formatDay(value)
  if (type === 'gender') return value === 'L' ? 'Laki-laki' : 'Perempuan'
  return String(value)
}

export function completenessTone(percent) {
  if (percent >= 90) return 'brand'
  return percent >= 60 ? 'amber' : 'red'
}

/** Siswa sebelum / sesudah di daftar (tombol panah); null di ujung daftar. */
export function neighbour(rows, id, step) {
  const index = (rows ?? []).findIndex((r) => r.id === id)
  return index < 0 ? null : (rows[index + step] ?? null)
}

/** Garis waktu rapor, semester terlama dulu, dilengkapi rata-rata & peringkat dari grafik nilai. */
export function reportTimeline(reports, trend) {
  const semesters = new Map((trend?.semesters ?? []).map((s) => [s.key, s]))
  return [...(reports ?? [])]
    .sort(
      (a, b) =>
        a.academic_year.localeCompare(b.academic_year) || (a.semester ?? 0) - (b.semester ?? 0),
    )
    .map((r) => {
      const key = `${r.class_group}-${r.term}`
      const info = semesters.get(key)
      return { ...r, key, average: info?.average ?? null, rank: info?.rank ?? null }
    })
}

/** Nilai terbaru tiap mapel di semester terakhir: 3 tertinggi & 3 terendah (tanpa mapel yang sama di keduanya). */
export function highlights(trend, count = 3) {
  const last = (trend?.semesters.length ?? 0) - 1
  if (last < 0) return { strong: [], weak: [] }
  const rows = trend.subjects
    .filter((s) => s.scores[last] !== null && s.scores[last] !== undefined)
    .map((s) => ({ id: s.id, name: s.name, score: s.scores[last] }))
    .sort((a, b) => b.score - a.score || a.name.localeCompare(b.name))
  const strong = rows.slice(0, count)
  return { strong, weak: rows.slice(Math.max(count, rows.length - count)).reverse() }
}

/** Perubahan nilai mapel dibanding nilai terakhir sebelum semester `key`; null = tidak ada pembanding. */
export function subjectChange(trend, key, subjectName) {
  const index = trend?.semesters.findIndex((s) => s.key === key) ?? -1
  const scores = trend?.subjects.find((s) => s.name === subjectName)?.scores
  if (index < 1 || !scores || scores[index] === null || scores[index] === undefined) return null
  const before = scores.slice(0, index).findLast((v) => v !== null && v !== undefined)
  return before === undefined ? null : scores[index] - before
}
