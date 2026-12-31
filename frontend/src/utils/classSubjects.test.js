import assert from 'node:assert/strict'
import test from 'node:test'
import { subjectChanges } from './classSubjects.js'

const subjects = [
  { id: 1, excluded: false, graded: 30 },
  { id: 2, excluded: false, graded: 0 },
  { id: 3, excluded: true, graded: 5 },
]

test('tanpa perubahan', () => {
  assert.deepEqual(subjectChanges(subjects, [3]), { count: 0, graded: [] })
})

test('hanya mapel bernilai yang baru dikeluarkan perlu konfirmasi', () => {
  const { count, graded } = subjectChanges(subjects, [1, 2])
  assert.equal(count, 3)
  assert.deepEqual(
    graded.map((s) => s.id),
    [1],
  )
})
