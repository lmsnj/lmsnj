import assert from 'node:assert/strict'
import { test } from 'node:test'
import { countStates, filterRows, lastSeenText, proctorState, remainingText } from './proctoring.js'

const NOW = Date.parse('2026-12-12T08:00:00Z')
const later = (min) => new Date(NOW + min * 60000).toISOString()
const working = { status: 'in_progress', deadline: later(30), online: true }

test('proctorState: keadaan siswa', () => {
  assert.equal(proctorState(null, NOW).id, 'not_started')
  assert.equal(proctorState(working, NOW).id, 'working')
  assert.equal(proctorState({ ...working, online: false }, NOW).label, 'Tidak terhubung')
  assert.equal(proctorState({ ...working, deadline: later(-1) }, NOW).label, 'Waktu habis')
  assert.equal(proctorState({ status: 'submitted' }, NOW).label, 'Selesai')
  assert.equal(proctorState({ status: 'submitted', auto_submitted: true }, NOW).color, 'red')
})

test('countStates & filterRows', () => {
  const rows = [
    { student: { full_name: 'Ani', nis: '101' }, attempt: null },
    { student: { full_name: 'Bayu', nis: '102' }, attempt: working },
    { student: { full_name: 'Cici', nis: '103' }, attempt: { ...working, online: false } },
  ]
  assert.deepEqual(countStates(rows, NOW), {
    all: 3,
    not_started: 1,
    working: 1,
    inactive: 1,
    submitted: 0,
  })
  assert.deepEqual(
    filterRows(rows, 'inactive', '', NOW).map((r) => r.student.full_name),
    ['Cici'],
  )
  assert.deepEqual(
    filterRows(rows, 'all', '102', NOW).map((r) => r.student.full_name),
    ['Bayu'],
  )
})

test('remainingText & lastSeenText', () => {
  assert.equal(remainingText(later(5.5), NOW), '05:30')
  assert.equal(remainingText(later(90), NOW), '1:30:00')
  assert.equal(remainingText(later(-1), NOW), null)
  assert.equal(lastSeenText(later(-0.5), NOW), 'baru saja')
  assert.equal(lastSeenText(later(-3), NOW), '3 menit lalu')
})
