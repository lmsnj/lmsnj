import assert from 'node:assert/strict'
import { test } from 'node:test'
import { changeText, gridTicks, linePath, scoreDomain, trendTable } from './trend.js'

test('scoreDomain', () => {
  assert.deepEqual(scoreDomain([72, 88]), [60, 100])
  assert.deepEqual(scoreDomain([3, null]), [0, 100])
  assert.deepEqual(scoreDomain([99, 100]), [90, 100])
  assert.deepEqual(scoreDomain([]), [0, 100])
})

test('gridTicks', () => {
  assert.deepEqual(gridTicks([60, 100]), [60, 70, 80, 90, 100])
  assert.deepEqual(gridTicks([0, 100]), [0, 20, 40, 60, 80, 100])
})

test('linePath memutus garis di nilai kosong', () => {
  assert.equal(linePath([[0, 10], [5, 20], null, [10, 5]]), 'M0.0,10.0 L5.0,20.0 M10.0,5.0')
  assert.equal(linePath([null]), '')
})

test('changeText', () => {
  assert.equal(changeText(6.5), '+6,5')
  assert.equal(changeText(-2), '−2')
  assert.equal(changeText(0), 'tetap')
  assert.equal(changeText(null), null)
})

test('trendTable', () => {
  const data = {
    semesters: [
      {
        semester_number: 1,
        class_group_name: 'X-RPL',
        academic_year: '2025/2026',
        average: 75,
        rank: 2,
        class_size: 30,
      },
      {
        semester_number: 2,
        class_group_name: 'X-RPL',
        academic_year: '2025/2026',
        average: 81.5,
        rank: null,
        class_size: 30,
      },
    ],
  }
  const table = trendTable(data, { name: 'Matematika', scores: [70, null] })
  assert.deepEqual(table.columns, ['Semester', 'Rata-rata', 'Peringkat', 'Matematika'])
  assert.deepEqual(table.rows[0], ['Smt 1 · X-RPL (2025/2026)', '75', '2 dari 30', '70'])
  assert.deepEqual(table.rows[1].slice(1), ['81,5', '–', '–'])
})
