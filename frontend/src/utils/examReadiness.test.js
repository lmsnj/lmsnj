import assert from 'node:assert/strict'
import { test } from 'node:test'
import { groupBySession, readinessSummary, todayKey } from './examReadiness.js'

const row = (name, session, issues, assessments = []) => ({
  classroom: { name },
  session,
  issues,
  students: 10,
  assessments,
})

test('ringkasan menghitung siap/bermasalah dan peserta dari asesmen terbit saja', () => {
  const rows = [
    row(
      'X RPL 1',
      '08.00',
      [],
      [
        { is_published: true, started: 8, submitted: 3 },
        { is_published: false, started: 5, submitted: 5 },
      ],
    ),
    row('X TPTL', '10.30', ['multiple', 'time']),
  ]
  assert.deepEqual(readinessSummary(rows), {
    total: 2,
    ready: 1,
    problem: 1,
    students: 20,
    started: 8,
    submitted: 3,
  })
})

test('dikelompokkan per sesi urut jam, tanpa sesi terakhir, bisa hanya yang bermasalah', () => {
  const rows = [row('A', '10.30', []), row('B', null, ['missing']), row('C', '08.00', ['time'])]
  assert.deepEqual(
    groupBySession(rows).map((g) => [g.label, g.rows.map((r) => r.classroom.name)]),
    [
      ['Sesi 08.00', ['C']],
      ['Sesi 10.30', ['A']],
      ['Sesi belum diketahui', ['B']],
    ],
  )
  assert.deepEqual(
    groupBySession(rows, true).map((g) => g.session),
    ['08.00', ''],
  )
})

test('tanggal hari ini memakai zona Asia/Jakarta', () => {
  assert.equal(todayKey(new Date('2026-12-15T18:00:00Z')), '2026-12-16')
})
