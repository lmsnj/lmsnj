import assert from 'node:assert/strict'
import { test } from 'node:test'
import {
  freshGroups,
  homeroomCounts,
  homeroomCsvRows,
  homeroomRows,
  homeroomShareText,
  matchesHomeroom,
  nextStep,
} from './homeroomBoard.js'

const NONE = { grades: 0, co_curricular: 0, identity: [] }
const group = (id, name, attendance, note, extra = {}) => ({
  id,
  name,
  grade: 'X',
  homeroom_teacher: { id: id + 10, name: `Wali ${id}` },
  state: 'draft',
  members: 2,
  missing: { attendance, note },
  without_extras: ['Budi'],
  waiting: NONE,
  ...extra,
})
const data = {
  term: { id: 1 },
  class_groups: [
    group(1, 'X RPL', [], []),
    group(2, 'X TKJ', ['Ani'], ['Ani', 'Budi']),
    group(3, 'X DKV', ['Ani', 'Budi'], ['Ani', 'Budi']),
    group(4, 'X BP', [], [], { waiting: { grades: 5, co_curricular: 1, identity: ['Ani'] } }),
    group(5, 'X TPTL', ['Ani'], [], { state: 'submitted' }),
    group(6, 'XII RPL', [], [], { grade: 'XII' }),
  ],
}

test('status, urutan, dan siap diajukan', () => {
  const rows = homeroomRows(data, ['X'])
  assert.deepEqual(
    rows.map((r) => [r.name, r.status, r.ready, r.todo]),
    [
      ['X DKV', 'none', false, true],
      ['X TKJ', 'partial', false, true],
      ['X BP', 'done', false, false], // menunggu guru & admin, bukan tugas wali kelas
      ['X RPL', 'done', true, true],
      ['X TPTL', 'done', false, false], // sudah diajukan = terkunci
    ],
  )
  assert.deepEqual(homeroomCounts(rows), { none: 1, partial: 1, done: 3 })
  assert.equal(nextStep(rows[1]), 'Belum: ketidakhadiran 1 siswa, catatan wali kelas 2 siswa.')
  assert.equal(rows[2].waitingFor.length, 3)
  assert.match(nextStep(rows[4]), /Sudah diajukan/)
})

test('rombel tanpa wali kelas paling atas dan bisa dicari', () => {
  const rows = homeroomRows(
    { class_groups: [...data.class_groups, group(7, 'X Z', [], [], { homeroom_teacher: null })] },
    ['X'],
  )
  assert.equal(rows[0].name, 'X Z')
  assert.ok(matchesHomeroom(rows[0], 'belum ada'))
  assert.ok(!matchesHomeroom(rows[1], 'tkj'))
})

test('sorotan hanya saat isian bertambah di semester yang sama', () => {
  const after = { term: { id: 1 }, class_groups: [group(3, 'X DKV', ['Ani'], ['Ani', 'Budi'])] }
  assert.deepEqual(freshGroups(data, after), [3])
  assert.deepEqual(freshGroups(null, after), [])
  assert.deepEqual(freshGroups({ ...data, term: { id: 2 } }, after), [])
})

test('teks grup WhatsApp dan CSV', () => {
  const rows = homeroomRows(data, ['X'])
  const text = homeroomShareText({ rows, termText: 'Ganjil', grades: ['X'], dateText: 'hari ini' })
  assert.match(text, /Lengkap: 3 kelas \| Sebagian: 1 \| Belum: 1/)
  assert.match(text, /1\. X TKJ \(Wali 2\): ketidakhadiran 1 siswa, catatan wali kelas 2 siswa\n/)
  assert.deepEqual(homeroomCsvRows(rows)[1].slice(0, 6), ['X TKJ', 'Wali 2', 2, 1, 0, 1])
})
