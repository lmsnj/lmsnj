import assert from 'node:assert/strict'
import { test } from 'node:test'
import {
  averageOf,
  caretEdges,
  moveFor,
  nextEmpty,
  parsePasted,
  pasteSummary,
  pasteTargets,
} from './gradeGrid.js'

const students = [
  { id: 1, full_name: "Sa'adi Rif'at" },
  { id: 2, full_name: 'Budi' },
  { id: 3, full_name: 'Citra' },
]
const curricula = [
  { id: 10, can_edit: true },
  { id: 11, can_edit: false },
  { id: 12, can_edit: true },
]
const paste = (text, row = 0, col = 0, list = students) =>
  pasteTargets({ matrix: parsePasted(text), students: list, curricula, row, col })

test('parsePasted', () => {
  assert.deepEqual(parsePasted('85\t90\r\n\r\n70\r\n\r\n'), [['85', '90'], [''], ['70']])
  assert.deepEqual(parsePasted('85,0\n85.00\n85,5'), [['85'], ['85'], ['85,5']])
  assert.deepEqual(parsePasted(''), [])
})

test('tempel sesuai urutan, mulai dari sel terpilih; sel kosong tidak menghapus', () => {
  const result = paste('80\n\n90\n70', 0)
  assert.deepEqual(result.cells, [
    { student: 1, curriculum: 10, text: '80' },
    { student: 3, curriculum: 10, text: '90' },
  ])
  assert.equal(result.skipped, 1) // baris ke-4 di luar tabel
  assert.deepEqual(
    paste('80\t81\t82', 1).cells.map((c) => [c.student, c.curriculum]),
    [
      [2, 10],
      [2, 12],
    ],
  ) // mapel yang bukan haknya dilewati
})

test('tempel dengan nama: urutan boleh beda', () => {
  const result = paste('BUDI\t75\nSAADI RIFAT\t60\nSa’adi  Rif’at\t88\nDoni\t70', 2)
  assert.equal(result.byName, true)
  assert.deepEqual(result.cells, [
    { student: 2, curriculum: 10, text: '75' },
    { student: 1, curriculum: 10, text: '88' },
  ])
  assert.deepEqual(result.unmatched, ['SAADI RIFAT', 'Doni'])
  const twins = [
    { id: 1, full_name: 'Budi' },
    { id: 2, full_name: 'Budi' },
  ]
  assert.deepEqual(paste('Budi\t75', 0, 0, twins).unmatched, ['Budi'])
})

test('pasteSummary', () => {
  const text = pasteSummary(paste('80\n85,5'))
  assert.match(text, /^1 nilai ditempel sesuai urutan baris\. 1 bukan angka bulat/)
  assert.match(pasteSummary(paste('Doni\t70')), /Nama tidak ditemukan: Doni/)
})

test('moveFor', () => {
  assert.deepEqual(moveFor({ key: 'Enter' }), [1, 0])
  assert.deepEqual(moveFor({ key: 'Enter', shiftKey: true }), [-1, 0])
  assert.equal(moveFor({ key: 'ArrowLeft', atStart: false }), null)
  assert.deepEqual(moveFor({ key: 'ArrowRight', atEnd: true }), [0, 1])
  assert.equal(moveFor({ key: '8' }), null)
})

test('nextEmpty: menurun per mapel, melewati mapel yang tidak boleh diisi, berputar', () => {
  const scores = { '1:10': 80, '2:10': null, '3:10': 70, '1:12': null, '2:12': 60, '3:12': 60 }
  const scoreOf = (s, c) => scores[`${s.id}:${c.id}`] ?? null
  const find = (row, col) => nextEmpty({ students, curricula, scoreOf, row, col })
  assert.deepEqual(find(-1, 0), [1, 0])
  assert.deepEqual(find(1, 0), [0, 2])
  assert.deepEqual(find(0, 2), [1, 0])
  assert.equal(nextEmpty({ students, curricula, scoreOf: () => 80 }), null)
  assert.equal(nextEmpty({ students: [], curricula, scoreOf }), null)
})

test('averageOf', () => {
  assert.equal(averageOf([80, null, 90]), 85)
  assert.equal(averageOf([null]), null)
})

test('caretEdges: setelah mengetik satu angka, kursor ada di tepi kanan', () => {
  const edges = (selectionStart, selectionEnd, value) =>
    caretEdges({ selectionStart, selectionEnd, value })
  assert.deepEqual(edges(1, 1, '2'), { atStart: false, atEnd: true })
  assert.deepEqual(edges(0, 0, '85'), { atStart: true, atEnd: false })
  assert.deepEqual(edges(1, 1, '85'), { atStart: false, atEnd: false })
  assert.deepEqual(edges(0, 2, '85'), { atStart: true, atEnd: true })
  assert.deepEqual(edges(0, 0, ''), { atStart: true, atEnd: true })
})
