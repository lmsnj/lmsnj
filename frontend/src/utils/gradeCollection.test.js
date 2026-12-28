import assert from 'node:assert/strict'
import { test } from 'node:test'
import {
  collectionCounts,
  collectionCsvRows,
  collectionRows,
  collectionShareText,
  defaultGrades,
  itemText,
} from './gradeCollection.js'

const item = (grade, name, collected, missing) => ({
  grade,
  class_group_name: name,
  subject: 'Matematika',
  collected,
  expected: collected + missing.length,
  missing,
})
const data = {
  grades: ['X', 'XI', 'XII'],
  graded: ['X', 'XI'],
  teachers: [
    { id: 1, name: 'Ani', items: [item('X', 'X RPL', 2, []), item('XII', 'XII RPL', 0, ['Z'])] },
    { id: 2, name: 'Budi', items: [item('X', 'X RPL', 1, ['A']), item('XI', 'XI RPL', 0, ['B'])] },
    { id: 3, name: 'Cici', items: [item('X', 'X TKJ', 0, ['C']), item('XI', 'XI TKJ', 0, ['D'])] },
    { id: 4, name: 'Dedi', items: [item('XII', 'XII TKJ', 0, ['E'])] },
    { id: null, name: 'Belum ada guru', items: [item('X', 'X DKV', 0, ['F'])] },
  ],
}

test('tingkat tanpa nilai sama sekali tidak dicentang, kecuali semuanya masih kosong', () => {
  assert.deepEqual(defaultGrades(data), ['X', 'XI'])
  assert.deepEqual(defaultGrades({ ...data, graded: [] }), ['X', 'XI', 'XII'])
})

test('status per guru hanya dari tingkat terpilih, yang belum di atas', () => {
  const rows = collectionRows(data, ['X', 'XI'])
  assert.deepEqual(
    rows.map((r) => `${r.name}:${r.state}:${r.sheetsDone}/${r.sheets}`),
    ['Belum ada guru:none:0/1', 'Cici:none:0/2', 'Budi:partial:0/2', 'Ani:done:1/1'],
  )
  assert.deepEqual(collectionCounts(rows), { none: 1, partial: 1, done: 1 })
  assert.deepEqual(rows[2].items.map(itemText), ['kurang 1 siswa', 'belum dikumpulkan'])
  assert.equal(collectionCsvRows(rows).length, 6)
})

test('teks WhatsApp: kelas digabung per mapel, mapel tanpa guru tidak ikut', () => {
  const text = collectionShareText({
    rows: collectionRows(data, ['X', 'XI']),
    termText: '2026/2027 Ganjil',
    grades: ['X', 'XI'],
    dateText: '28 Desember 2026',
  })
  assert.match(text, /Sudah: 1 guru \| Sebagian: 1 \| Belum: 1/)
  assert.match(text, /1\. Cici: Matematika \(X TKJ, XI TKJ\)/)
  assert.doesNotMatch(text, /Belum ada guru/)
})
