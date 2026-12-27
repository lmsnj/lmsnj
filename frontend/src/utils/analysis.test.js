import assert from 'node:assert/strict'
import { test } from 'node:test'
import { pklProgress, rangeDomain, sortSubjects } from './analysis.js'

const subjects = [
  { id: 1, average: 80, lowest: 75, highest: 85 },
  { id: 2, average: null, lowest: null, highest: null },
  { id: 3, average: 70, lowest: 62, highest: 95 },
]

test('rangeDomain', () => {
  assert.deepEqual(rangeDomain(subjects), [60, 100])
  assert.deepEqual(rangeDomain([subjects[1]]), [0, 100])
  assert.deepEqual(rangeDomain([{ lowest: 80, highest: 80 }]), [70, 80])
  assert.deepEqual(rangeDomain([{ lowest: 0, highest: 0 }]), [0, 10])
})

test('sortSubjects: mapel tanpa nilai selalu di akhir', () => {
  const ids = (sort) => sortSubjects(subjects, sort).map((s) => s.id)
  assert.deepEqual(ids('order'), [1, 2, 3])
  assert.deepEqual(ids('low'), [3, 1, 2])
  assert.deepEqual(ids('spread'), [3, 1, 2])
})

test('pklProgress: dinilai = semua TP terisi, nilai 0 dihitung', () => {
  const objectives = [{ id: 1 }, { id: 2 }]
  const students = [
    { place: 'PT A', mentor_name: 'X', cells: { 1: { score: 0 }, 2: { score: 80 } } },
    { place: '', mentor_name: '', cells: { 1: { score: 80 } } },
  ]
  assert.deepEqual(pklProgress(students, objectives), { placed: 1, mentored: 1, graded: 1 })
  assert.equal(pklProgress(students, []).graded, 0)
})
