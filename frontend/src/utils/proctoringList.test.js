import assert from 'node:assert/strict'
import { test } from 'node:test'
import {
  EMPTY_PROCTOR_FILTERS,
  countPhases,
  countdownText,
  defaultDay,
  durationText,
  examDays,
  examPhase,
  filterExams,
  groupSessions,
  rowDay,
} from './proctoringList.js'

// Waktu lokal agar test tidak tergantung zona waktu komputer.
const at = (day, h, m = 0) => new Date(2026, 11, day, h, m).toISOString()
const NOW = new Date(2026, 11, 22, 8, 30).getTime()
const row = (id, classroom, opens, due, extra = {}) => ({
  id,
  classroom_name: classroom,
  subject_name: 'Informatika',
  title: 'SAS',
  grade: classroom.split(' ')[0],
  opens_at: opens,
  due_at: due,
  proctor_names: [],
  is_proctor: false,
  ...extra,
})
const ROWS = [
  row(1, 'X RPL 10', at(22, 8), at(22, 11, 45)),
  row(2, 'X RPL 2', at(22, 8), at(22, 11, 45), { is_proctor: true, proctor_names: ['Bu Siti'] }),
  row(3, 'XI TKJ 1', at(22, 9, 15), at(22, 11, 45), { subject_name: 'KIK' }),
  row(4, 'XI TKJ 1', at(21, 8), at(21, 11, 45)),
  row(5, 'X DKV 1', null, at(25, 12)),
]
const ids = (filters, skip) =>
  filterExams(ROWS, { ...EMPTY_PROCTOR_FILTERS, ...filters }, NOW, skip).map((r) => r.id)

test('keadaan & hari ujian', () => {
  assert.deepEqual(
    ROWS.map((r) => examPhase(r, NOW)),
    ['live', 'live', 'upcoming', 'ended', 'live'],
  )
  assert.equal(rowDay(ROWS[4], NOW), '2026-12-22') // tanpa jadwal tetapi masih berjalan = hari ini
  assert.deepEqual(countPhases(ROWS, NOW), { live: 3, upcoming: 1, ended: 1 })
})

test('hari bawaan', () => {
  const days = examDays(ROWS, NOW)
  assert.deepEqual(days, [
    { day: '2026-12-21', count: 1 },
    { day: '2026-12-22', count: 4 },
  ])
  assert.equal(defaultDay(days, NOW), '2026-12-22')
  assert.equal(defaultDay(days, new Date(2026, 11, 20).getTime()), '2026-12-21')
  assert.equal(defaultDay(days, new Date(2026, 11, 30).getTime()), '2026-12-22')
  assert.equal(defaultDay([], NOW), '')
})

test('penyaring bisa digabung', () => {
  assert.deepEqual(ids({ day: '2026-12-22', phase: 'live' }), [1, 2, 5])
  assert.deepEqual(ids({ session: '09.15' }), [3])
  assert.deepEqual(ids({ grade: 'XI', subject: 'KIK' }), [3])
  assert.deepEqual(ids({ mine: true }), [2])
  assert.deepEqual(ids({ search: 'rpl informatika' }), [1, 2])
  assert.deepEqual(ids({ search: 'rpl 2' }), [2])
  assert.deepEqual(ids({ search: 'x dkv' }), [5])
  assert.deepEqual(ids({ search: 'siti' }), [2])
  assert.deepEqual(ids({ grade: 'XI' }, 'grade'), [1, 2, 3, 4, 5])
})

test('kelompok sesi urut jam, kelas urut angka', () => {
  const groups = groupSessions(ROWS.slice(0, 3), NOW)
  assert.deepEqual(
    groups.map((g) => [g.session, g.rows.map((r) => r.id)]),
    [
      ['08.00', [2, 1]],
      ['09.15', [3]],
    ],
  )
})

test('hitung mundur', () => {
  assert.equal(durationText(45000), '45 dtk')
  assert.equal(countdownText(ROWS[0], NOW), 'Ditutup 3 jam 15 mnt lagi')
  assert.equal(countdownText(ROWS[2], NOW), 'Dibuka 45 mnt lagi')
  assert.equal(countdownText(ROWS[3], NOW), 'Ditutup 11.45')
})
