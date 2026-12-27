import { parseScore } from './rapor.js'

// Fungsi murni tabel isian nilai rapor (RPT-C06): tempel dari Excel, pindah sel, dan hitungan terisi.

export const cellKey = (student, curriculum) => `${student}:${curriculum}`

/** Teks salinan Excel -> baris x kolom. Baris kosong di akhir dibuang; "85,0" / "85.00" dianggap 85. */
export function parsePasted(text) {
  const lines = String(text ?? '')
    .replace(/\r\n?/g, '\n')
    .split('\n')
  while (lines.length && !lines.at(-1).trim()) lines.pop()
  return lines.map((line) =>
    line.split('\t').map((cell) => cell.trim().replace(/^(\d+)[.,]0+$/, '$1')),
  )
}

const nameKey = (name) =>
  String(name ?? '')
    .toUpperCase()
    .replace(/[^\p{L}\p{N}]+/gu, ' ')
    .trim()

/**
 * Sasaran tiap nilai yang ditempel mulai sel (`row`, `col`).
 * Jika kolom pertama salinan berisi nama siswa, nilai dicocokkan lewat NAMA (urutan boleh beda), selain itu lewat urutan.
 * Sel kosong tidak menghapus nilai. Mengembalikan { cells: [{student, curriculum, text}], unmatched: [nama], skipped }.
 */
export function pasteTargets({ matrix, students, curricula, row, col }) {
  const filled = matrix.filter((line) => line.some(Boolean))
  const byName =
    filled.length > 0 &&
    filled.some((line) => line.length > 1) &&
    filled.every((line) => /\p{L}/u.test(line[0]))
  const ids = new Map()
  for (const s of students) {
    const key = nameKey(s.full_name)
    ids.set(key, ids.has(key) ? null : s.id) // nama kembar tidak boleh ditebak
  }
  const result = { cells: [], unmatched: [], skipped: 0, byName }
  matrix.forEach((line, i) => {
    if (!line.some(Boolean)) return
    const student = byName ? ids.get(nameKey(line[0])) : students[row + i]?.id
    if (byName && !student) {
      result.unmatched.push(line[0])
      return
    }
    ;(byName ? line.slice(1) : line).forEach((text, j) => {
      if (!text) return
      const curriculum = curricula[col + j]
      if (!student || !curriculum?.can_edit) result.skipped += 1
      else result.cells.push({ student, curriculum: curriculum.id, text })
    })
  })
  return result
}

export function pasteSummary({ cells, unmatched, skipped, byName }) {
  const invalid = cells.filter((c) => !parseScore(c.text).ok).length
  const parts = [
    `${cells.length - invalid} nilai ditempel${byName ? ' (dicocokkan lewat nama)' : ' sesuai urutan baris'}.`,
  ]
  if (invalid) parts.push(`${invalid} bukan angka bulat 0-100, ditandai merah dan tidak disimpan.`)
  if (skipped) parts.push(`${skipped} di luar tabel atau bukan mapel Anda, dilewati.`)
  if (unmatched.length) parts.push(`Nama tidak ditemukan: ${unmatched.join(', ')}.`)
  return parts.join(' ')
}

/** Arah dari tombol, atau null. Panah kiri/kanan hanya pindah sel bila kursor teks sudah di tepi. */
export function moveFor({ key, shiftKey, atStart, atEnd }) {
  if (key === 'Enter') return shiftKey ? [-1, 0] : [1, 0]
  if (key === 'ArrowDown') return [1, 0]
  if (key === 'ArrowUp') return [-1, 0]
  if (key === 'ArrowLeft' && atStart) return [0, -1]
  if (key === 'ArrowRight' && atEnd) return [0, 1]
  return null
}

/** Posisi kursor teks di kotak isian untuk `moveFor`; semua teks tersorot = di kedua tepi. */
export function caretEdges({ selectionStart, selectionEnd, value }) {
  const all = selectionStart === 0 && selectionEnd === value.length
  return {
    atStart: all || (selectionStart === 0 && selectionEnd === 0),
    atEnd: all || (selectionStart === value.length && selectionEnd === value.length),
  }
}

/** Sel kosong berikutnya (menurun per mapel) setelah posisi sekarang; berputar ke awal. null = semua terisi. */
export function nextEmpty({ students, curricula, scoreOf, row = -1, col = 0 }) {
  const total = students.length * curricula.length
  const start = col * students.length + row
  for (let step = 1; step <= total; step += 1) {
    const index = (((start + step) % total) + total) % total
    const c = Math.floor(index / students.length)
    const r = index % students.length
    if (curricula[c].can_edit && scoreOf(students[r], curricula[c]) === null) return [r, c]
  }
  return null
}

export function averageOf(values) {
  const present = values.filter((v) => v !== null && v !== undefined)
  return present.length ? present.reduce((a, b) => a + b, 0) / present.length : null
}
