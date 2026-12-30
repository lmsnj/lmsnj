// Fungsi murni halaman Progres Wali Kelas (RPT-J06).
import { matchesWords } from './gradeCollection.js'

export const HOMEROOM_STATES = {
  none: { label: 'Belum mengisi', short: 'Belum', color: 'red' },
  partial: { label: 'Sebagian', short: 'Sebagian', color: 'amber' },
  done: { label: 'Isian lengkap', short: 'Lengkap', color: 'green' },
}

// Isian yang hanya bisa dikerjakan wali kelas.
export const REQUIRED_PARTS = [
  { id: 'attendance', label: 'Ketidakhadiran' },
  { id: 'note', label: 'Catatan wali kelas' },
]

const ORDER = ['none', 'partial', 'done']

/** Hal yang masih ditunggu dari pihak lain, mis. "45 nilai dari guru mapel". */
export function waitingTexts({ grades, co_curricular: co, identity }) {
  return [
    grades > 0 && `${grades} nilai dari guru mapel`,
    co > 0 && `kokurikuler ${co} siswa (otomatis setelah nilai lengkap)`,
    identity.length > 0 && `NISN/nomor induk ${identity.length} siswa dari admin`,
  ].filter(Boolean)
}

/**
 * Baris per rombel untuk tingkat terpilih + { parts, collected, expected, status, waitingFor, ready, todo }.
 * `status` = none/partial/done; rapor yang sudah diajukan/final terkunci sehingga dianggap selesai. `ready` = tinggal
 * diajukan; `todo` = masih ada yang harus dikerjakan wali kelas. Yang belum mengisi paling atas.
 */
export function homeroomRows(data, grades) {
  return data.class_groups
    .filter((group) => grades.includes(group.grade))
    .map((group) => {
      const parts = REQUIRED_PARTS.map((part) => ({
        ...part,
        missing: group.missing[part.id],
        done: group.members - group.missing[part.id].length,
        total: group.members,
      }))
      const collected = parts.reduce((sum, part) => sum + part.done, 0)
      const expected = parts.reduce((sum, part) => sum + part.total, 0)
      const locked = group.state !== 'draft'
      let status = collected ? 'partial' : 'none'
      if (locked || collected >= expected) status = 'done'
      const waitingFor = locked ? [] : waitingTexts(group.waiting)
      const ready = !locked && status === 'done' && !waitingFor.length
      return {
        ...group,
        parts,
        collected,
        expected,
        status,
        waitingFor,
        ready,
        todo: status !== 'done' || ready,
      }
    })
    .sort(
      (a, b) =>
        Boolean(a.homeroom_teacher) - Boolean(b.homeroom_teacher) ||
        ORDER.indexOf(a.status) - ORDER.indexOf(b.status) ||
        a.name.localeCompare(b.name, 'id', { numeric: true }),
    )
}

export function homeroomCounts(rows) {
  const counts = { none: 0, partial: 0, done: 0 }
  for (const row of rows) counts[row.status] += 1
  return counts
}

/** Langkah berikutnya untuk rombel ini, dalam satu kalimat. */
export function nextStep(row) {
  if (row.state === 'final') return 'Rapor sudah final.'
  if (row.state === 'submitted') return 'Sudah diajukan, menunggu validasi Waka Kurikulum.'
  if (row.status !== 'done')
    return `Belum: ${row.parts
      .filter((part) => part.missing.length)
      .map((part) => `${part.label.toLowerCase()} ${part.missing.length} siswa`)
      .join(', ')}.`
  if (row.waitingFor.length) return 'Isian wali kelas lengkap, belum bisa diajukan.'
  return 'Isian lengkap. Tinggal diajukan di Status & Validasi.'
}

export const matchesHomeroom = (row, query) =>
  matchesWords([row.name, row.homeroom_teacher?.name ?? 'belum ada wali kelas'], query)

/** Id rombel yang isiannya bertambah sejak data sebelumnya (semester sama), untuk disorot. */
export function freshGroups(before, after) {
  if (!before || before.term.id !== after.term.id) return []
  const missing = (group) => group.missing.attendance.length + group.missing.note.length
  const old = new Map(before.class_groups.map((g) => [g.id, missing(g)]))
  return after.class_groups.filter((g) => missing(g) < (old.get(g.id) ?? 0)).map((g) => g.id)
}

/** Teks untuk grup WhatsApp wali kelas. */
export function homeroomShareText({ rows, termText, grades, dateText }) {
  const counts = homeroomCounts(rows)
  const person = (row) => `${row.name} (${row.homeroom_teacher?.name ?? 'belum ada wali kelas'})`
  const lines = [
    '*PROGRES ISIAN WALI KELAS*',
    `Rapor semester ${termText}, kelas ${grades.join(' & ')}`,
    `Keadaan ${dateText}`,
    '',
    `Lengkap: ${counts.done} kelas | Sebagian: ${counts.partial} | Belum: ${counts.none}`,
  ]
  for (const [status, title] of [
    ['none', 'BELUM MENGISI'],
    ['partial', 'BELUM LENGKAP'],
  ]) {
    const list = rows.filter((row) => row.status === status)
    if (list.length)
      lines.push(
        '',
        `*${title}*`,
        ...list.map(
          (r, i) => `${i + 1}. ${person(r)}: ${nextStep(r).replace(/^Belum: |\.$/g, '')}`,
        ),
      )
  }
  const done = rows.filter((row) => row.status === 'done')
  if (done.length) lines.push('', '*SUDAH LENGKAP* (terima kasih)', done.map(person).join('; '))
  if (counts.none + counts.partial) lines.push('', 'Cara mengisi: LMS > Rapor > Wali Kelas.')
  return lines.join('\n')
}

export const HOMEROOM_CSV_HEADER = [
  'Kelas', 'Wali Kelas', 'Jumlah Siswa', 'Ketidakhadiran Terisi', 'Catatan Terisi', 'Siswa Punya Ekskul',
  'Status', 'Langkah Berikutnya', 'Menunggu Pihak Lain',
] // prettier-ignore

export function homeroomCsvRows(rows) {
  return rows.map((row) => [
    row.name,
    row.homeroom_teacher?.name ?? '',
    row.members,
    ...row.parts.map((part) => part.done),
    row.members - row.without_extras.length,
    HOMEROOM_STATES[row.status].label,
    nextStep(row),
    row.waitingFor.join('; '),
  ])
}
