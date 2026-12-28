import assert from 'node:assert/strict'
import { test } from 'node:test'
import {
  completeness,
  completenessTone,
  fieldText,
  highlights,
  neighbour,
  reportTimeline,
  subjectChange,
} from './studentProfile.js'

const trend = {
  semesters: [
    { key: '1-1', average: 80, rank: 2 },
    { key: '1-2', average: 85, rank: 1 },
  ],
  subjects: [
    { id: 1, name: 'MTK', scores: [70, 90] },
    { id: 2, name: 'PAI', scores: [90, 80] },
    { id: 3, name: 'BIN', scores: [null, 75] },
    { id: 4, name: 'SB', scores: [88, null] },
  ],
}

test('completeness: isian opsional tidak dihitung, foto dihitung', () => {
  assert.equal(completeness({ full_name: 'Ani' }), null) // data pribadi tidak dikirim
  const empty = completeness({ birth_date: null })
  assert.equal(empty.percent, 0)
  assert.ok(empty.missing.includes('Pas foto'))
  assert.ok(!empty.missing.includes('Nama wali'))
  const some = completeness({ birth_date: '2010-01-01', full_name: 'Ani', has_photo: true })
  assert.ok(some.percent > 0 && some.percent < 100)
  assert.ok(!some.missing.includes('Nama peserta didik'))
})

test('completenessTone', () => {
  assert.deepEqual([95, 60, 20].map(completenessTone), ['brand', 'amber', 'red'])
})

test('neighbour', () => {
  const rows = [{ id: 5 }, { id: 7 }]
  assert.equal(neighbour(rows, 5, 1).id, 7)
  assert.equal(neighbour(rows, 5, -1), null)
  assert.equal(neighbour(rows, 7, 1), null)
  assert.equal(neighbour(undefined, 7, 1), null)
})

test('reportTimeline: terlama dulu + rata-rata', () => {
  const reports = [
    { class_group: 1, term: 2, academic_year: '2025/2026', semester: 2 },
    { class_group: 1, term: 1, academic_year: '2025/2026', semester: 1 },
    { class_group: 9, term: 9, academic_year: '2024/2025', semester: 2 },
  ]
  const rows = reportTimeline(reports, trend)
  assert.deepEqual(
    rows.map((r) => r.key),
    ['9-9', '1-1', '1-2'],
  )
  assert.deepEqual(
    rows.map((r) => r.average),
    [null, 80, 85],
  )
  assert.deepEqual(reportTimeline(null, null), [])
})

test('highlights: tidak ada mapel yang muncul dua kali', () => {
  const { strong, weak } = highlights(trend, 2)
  assert.deepEqual(
    strong.map((s) => s.name),
    ['MTK', 'PAI'],
  )
  assert.deepEqual(
    weak.map((s) => s.name),
    ['BIN'],
  )
  assert.deepEqual(highlights({ semesters: [], subjects: [] }), { strong: [], weak: [] })
})

test('subjectChange', () => {
  assert.equal(subjectChange(trend, '1-2', 'MTK'), 20)
  assert.equal(subjectChange(trend, '1-1', 'MTK'), null)
  assert.equal(subjectChange(trend, '1-2', 'BIN'), null)
  assert.equal(subjectChange(null, '1-2', 'BIN'), null)
})

test('fieldText: tanggal & jenis kelamin jadi teks, kosong = null', () => {
  const student = { birth_date: '2010-03-04', gender: 'P', child_order: 0, religion: '' }
  assert.equal(fieldText(student, ['birth_date', 'Tanggal lahir', 'date']), '4 Maret 2010')
  assert.equal(fieldText(student, ['gender', 'Jenis kelamin', 'gender']), 'Perempuan')
  assert.equal(fieldText(student, ['child_order', 'Anak ke', 'number']), '0')
  assert.equal(fieldText(student, ['religion', 'Agama']), null)
})
