// Fungsi murni halaman Pengumpulan Nilai (RPT-J05).

export const COLLECTION_STATES = {
  none: { label: 'Belum mengumpulkan', color: 'red' },
  partial: { label: 'Sebagian', color: 'amber' },
  done: { label: 'Sudah mengumpulkan', color: 'green' },
}

function stateOf(collected, expected) {
  if (collected >= expected) return 'done'
  return collected ? 'partial' : 'none'
}

/** Tingkat yang dicentang saat dibuka: yang sudah punya nilai; jika belum ada satu pun, semuanya. */
export function defaultGrades(data) {
  return data.graded.length ? data.grades.filter((g) => data.graded.includes(g)) : data.grades
}

/**
 * Baris per guru untuk tingkat terpilih: { id, name, last_upload, items, state, collected, expected, sheets, sheetsDone }.
 * Yang belum mengumpulkan di atas; "Belum ada guru" (id null) paling atas.
 */
export function collectionRows(data, grades) {
  const order = ['none', 'partial', 'done']
  return data.teachers
    .map((teacher) => {
      const items = teacher.items
        .filter((item) => grades.includes(item.grade))
        .map((item) => ({ ...item, state: stateOf(item.collected, item.expected) }))
      const sum = (key) => items.reduce((total, item) => total + item[key], 0)
      const collected = sum('collected')
      const expected = sum('expected')
      return {
        ...teacher,
        items,
        collected,
        expected,
        state: stateOf(collected, expected),
        sheets: items.length,
        sheetsDone: items.filter((item) => item.state === 'done').length,
      }
    })
    .filter((row) => row.items.length)
    .sort(
      (a, b) =>
        Boolean(a.id) - Boolean(b.id) ||
        order.indexOf(a.state) - order.indexOf(b.state) ||
        a.name.localeCompare(b.name),
    )
}

/** { none, partial, done } = jumlah guru; mapel tanpa guru tidak dihitung. */
export function collectionCounts(rows) {
  const counts = { none: 0, partial: 0, done: 0 }
  for (const row of rows) if (row.id) counts[row.state] += 1
  return counts
}

/** Kekurangan satu mapel-kelas, mis. "belum dikumpulkan" atau "kurang 2 siswa". */
export function itemText(item) {
  if (item.state === 'done') return 'lengkap'
  if (item.state === 'none') return 'belum dikumpulkan'
  return `kurang ${item.missing.length} siswa`
}

// "Matematika (X RPL 1, X TKJ 1)": kelas digabung per mapel agar pesan grup tidak terlalu panjang.
function pendingText(row) {
  const subjects = new Map()
  for (const item of row.items)
    if (item.state !== 'done')
      subjects.set(item.subject, [...(subjects.get(item.subject) ?? []), item.class_group_name])
  return [...subjects].map(([subject, groups]) => `${subject} (${groups.join(', ')})`).join('; ')
}

/** Teks untuk grup WhatsApp guru. */
export function collectionShareText({ rows, termText, grades, dateText }) {
  const people = rows.filter((row) => row.id)
  const of = (state) => people.filter((row) => row.state === state)
  const counts = collectionCounts(rows)
  const lines = [
    '*PENGUMPULAN NILAI RAPOR*',
    `Semester ${termText}, kelas ${grades.join(' & ')}`,
    `Keadaan ${dateText}`,
    '',
    `Sudah: ${counts.done} guru | Sebagian: ${counts.partial} | Belum: ${counts.none}`,
  ]
  for (const [state, title] of [
    ['none', 'BELUM MENGUMPULKAN'],
    ['partial', 'BELUM LENGKAP'],
  ]) {
    const list = of(state)
    if (list.length)
      lines.push('', `*${title}*`, ...list.map((r, i) => `${i + 1}. ${r.name}: ${pendingText(r)}`))
  }
  if (counts.done)
    lines.push(
      '',
      '*SUDAH LENGKAP* (terima kasih)',
      of('done')
        .map((r) => r.name)
        .join('; '),
    )
  if (counts.none + counts.partial)
    lines.push('', 'Cara mengumpulkan: LMS > Rapor > Nilai > Form Nilai Guru.')
  return lines.join('\n')
}

export const COLLECTION_CSV_HEADER = [
  'Guru', 'Mapel', 'Kelas', 'Terkumpul', 'Jumlah Siswa', 'Status', 'Siswa Belum Ada Nilai',
] // prettier-ignore

export function collectionCsvRows(rows) {
  return rows.flatMap((row) =>
    row.items.map((item) => [
      row.name,
      item.subject,
      item.class_group_name,
      item.collected,
      item.expected,
      COLLECTION_STATES[item.state].label,
      item.missing.join(', '),
    ]),
  )
}
