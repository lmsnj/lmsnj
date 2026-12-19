import assert from 'node:assert/strict'
import { test } from 'node:test'
import { matchGroup, recapCellClass, recapCellText } from './assessmentRecap.js'

const format = (value) => String(value)

test('teks sel rekap', () => {
  assert.equal(recapCellText(null, format), '-')
  assert.equal(recapCellText({ status: 'none', score: null }, format), '-')
  assert.equal(recapCellText({ status: 'pending', score: null }, format), 'Esai')
  assert.equal(recapCellText({ status: 'failed', score: 50 }, format), '50')
  assert.equal(
    recapCellText({ status: 'passed', score: 35, remedial_score: 80 }, format),
    '35 (R: 80)',
  )
})

test('warna sel mengikuti status', () => {
  assert.match(recapCellClass('failed'), /red/)
  assert.match(recapCellClass('passed'), /brand/)
  assert.equal(recapCellClass('aneh'), recapCellClass('none'))
})

test('cari grup asesmen', () => {
  const group = { title: 'PTS Ganjil', subject_name: 'Bahasa Indonesia', classrooms: ['X RPL 1'] }
  assert.ok(matchGroup(group, 'pts indonesia'))
  assert.ok(matchGroup(group, 'rpl'))
  assert.ok(!matchGroup(group, 'matematika'))
})
