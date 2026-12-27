import assert from 'node:assert/strict'
import { test } from 'node:test'
import { journeyPath, journeyPoints, predicateCounts } from './journey.js'

test('journeyPoints: nilai tinggi di atas, semester kosong tanpa titik', () => {
  const points = journeyPoints([
    { key: 'a', average: 80 },
    { key: 'b', average: null },
    { key: 'c', average: 90 },
  ])
  assert.deepEqual(
    points.map((p) => p.y),
    [100, null, 0],
  )
  assert.ok(points[0].x < points[1].x && points[1].x < points[2].x)
})

test('journeyPoints: perubahan kecil tidak dibesar-besarkan, satu titik di tengah', () => {
  const small = journeyPoints([
    { key: 'a', average: 85 },
    { key: 'b', average: 85.4 },
  ])
  assert.ok(Math.abs(small[0].y - small[1].y) <= 10.01)
  assert.deepEqual(journeyPoints([{ key: 'a', average: 85 }]), [{ key: 'a', x: 50, y: 50 }])
  assert.deepEqual(journeyPoints([]), [])
})

test('journeyPath terputus di nilai kosong', () => {
  const path = journeyPath([
    { x: 10, y: 20 },
    { x: 20, y: 30 },
    { x: 30, y: null },
    { x: 40, y: 50 },
  ])
  assert.equal(path, 'M10.00,20.00 L20.00,30.00 M40.00,50.00')
})

test('predicateCounts', () => {
  const predicates = [
    { name: 'Sangat Baik', min_score: 80, max_score: 100 },
    { name: 'Baik', min_score: 50, max_score: 79 },
    { name: 'Perlu Bimbingan', min_score: 0, max_score: 49 },
  ]
  const subjects = [{ score: 80 }, { score: 79 }, { score: 95 }, { score: null }]
  assert.deepEqual(predicateCounts(subjects, predicates), [
    { name: 'Sangat Baik', index: 0, count: 2 },
    { name: 'Baik', index: 1, count: 1 },
  ])
})
