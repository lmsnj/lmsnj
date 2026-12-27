import assert from 'node:assert/strict'
import { test } from 'node:test'
import { bulkRecords, homeroomProgress, mergeExtra, missingParts, parseDays } from './homeroom.js'

const blank = { id: 1, sick: null, permit: null, absent: null, homeroom_note: '', extras: [] }
const filled = {
  id: 2,
  sick: 0,
  permit: null,
  absent: 2,
  homeroom_note: 'Rajin',
  co_curricular: 'Baik',
  extras: [{ id: 9, extracurricular: 5, name: 'Pramuka', score: 80, description: 'Aktif' }],
}

test('kelengkapan: 0 hari dianggap terisi', () => {
  assert.deepEqual(
    homeroomProgress([blank, filled]).map((p) => `${p.id} ${p.done}/${p.total}`),
    ['attendance 1/2', 'note 1/2', 'extras 1/2', 'co 1/2'],
  )
  assert.deepEqual(missingParts(blank), ['Ketidakhadiran', 'Catatan'])
  assert.deepEqual(missingParts(filled), [])
})

test('parseDays', () => {
  assert.deepEqual(parseDays(' 3 '), { ok: true, value: 3 })
  assert.deepEqual(parseDays(''), { ok: true, value: null })
  for (const text of ['201', '-1', '1,5', 'a']) assert.equal(parseDays(text).ok, false)
})

test('mergeExtra: ekskul lain tidak hilang, yang sama diganti', () => {
  const pmr = { extracurricular: 6, score: null, description: 'x' }
  assert.deepEqual(
    mergeExtra(filled, pmr).map((e) => e.extracurricular),
    [5, 6],
  )
  const again = mergeExtra(filled, { extracurricular: 5, score: 90, description: 'Baru' })
  assert.deepEqual(again, [{ extracurricular: 5, score: 90, description: 'Baru' }])
})

test('bulkRecords', () => {
  const both = [blank, filled]
  const note = bulkRecords('note', both, { text: 'Semangat', overwrite: false })
  assert.deepEqual(note, { records: [{ student: 1, homeroom_note: 'Semangat' }], skipped: 1 })
  assert.equal(bulkRecords('note', both, { text: 'x', overwrite: true }).records.length, 2)
  assert.deepEqual(bulkRecords('zero', both).records, [
    { student: 1, sick: 0, permit: 0, absent: 0 },
    { student: 2, sick: 0, permit: 0, absent: 2 },
  ])
  assert.equal(bulkRecords('zero', [{ ...filled, permit: 1 }]).skipped, 1)
})
