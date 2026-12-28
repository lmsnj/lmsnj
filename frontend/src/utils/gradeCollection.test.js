import assert from 'node:assert/strict'
import { test } from 'node:test'
import {
  collectedPercent,
  collectionCounts,
  collectionCsvRows,
  collectionRows,
  collectionShareText,
  countdownText,
  defaultGrades,
  freshTeachers,
  itemText,
  matchesSearch,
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

test('persen tidak dibulatkan menjadi 100 sebelum lengkap', () => {
  assert.equal(collectedPercent({ collected: 999, expected: 1000 }), 99)
  assert.equal(collectedPercent({ collected: 5, expected: 5 }), 100)
  assert.equal(collectedPercent({ collected: 0, expected: 0 }), 0)
})

test('pencarian guru, mapel, dan kelas', () => {
  const row = data.teachers[1]
  assert.equal(matchesSearch(row, ''), true)
  assert.equal(matchesSearch(row, 'budi'), true)
  assert.equal(matchesSearch(row, 'matematika xi rpl'), true)
  assert.equal(matchesSearch(row, 'budi tkj'), false)
})

test('guru yang baru mengumpulkan disorot, tidak saat pertama dibuka atau ganti semester', () => {
  const before = { term: { id: 1 }, teachers: data.teachers }
  const teachers = data.teachers.map((t) =>
    t.id === 3 ? { ...t, items: [item('X', 'X TKJ', 1, [])] } : t,
  )
  assert.deepEqual(freshTeachers(before, { term: { id: 1 }, teachers }), [3])
  assert.deepEqual(freshTeachers(null, { term: { id: 1 }, teachers }), [])
  assert.deepEqual(freshTeachers(before, { term: { id: 2 }, teachers }), [])
})

test('hitung mundur memakai hari kalender', () => {
  const night = new Date(2026, 11, 28, 23, 30)
  assert.equal(countdownText('2026-12-30', night), '2 hari lagi rapor dibagikan')
  assert.equal(countdownText('2026-12-29', night), 'Rapor dibagikan besok')
  assert.equal(countdownText('2026-12-28', night), 'Rapor dibagikan hari ini')
  assert.equal(countdownText('2026-12-27', night), '')
  assert.equal(countdownText(null, night), '')
})
