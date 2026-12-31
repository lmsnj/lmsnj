import assert from 'node:assert/strict'
import { test } from 'node:test'
import {
  addMinutes,
  commonSessions,
  dayTimeline,
  daysFrom,
  findClashes,
  groupExams,
  groupsByDay,
  initialForm,
  needsSchedule,
  phaseOf,
  startDate,
  titlePrefixes,
  undoRequests,
  weekStart,
  weekTitle,
  wibIso,
  wibLocal,
} from './examCalendar.js'

let id = 0
const exam = (over = {}) => ({
  id: ++id,
  title: 'SAS - Matematika',
  subject_id: 1,
  subject_name: 'Matematika',
  classroom_name: 'X RPL 1',
  opens_at: '2026-12-16T00:30:00Z', // 07.30 WIB
  due_at: '2026-12-16T02:00:00Z', // 09.00 WIB
  duration_minutes: 90,
  question_count: 10,
  is_published: true,
  is_past_due: false,
  schedule_locked: true,
  ...over,
})
const NOW = new Date('2026-12-10T00:00:00Z').getTime()

test('waktu WIB bolak-balik, termasuk lewat tengah malam UTC', () => {
  assert.equal(wibLocal('2026-12-15T18:00:00Z'), '2026-12-16T01:00')
  assert.equal(wibIso('2026-12-16T01:00'), '2026-12-15T18:00:00.000Z')
})

test('minggu dimulai Senin, juga lintas tahun', () => {
  assert.equal(weekStart('2026-12-20'), '2026-12-14') // Ahad
  assert.equal(weekStart('2027-01-01'), '2026-12-28')
  assert.deepEqual(daysFrom('2026-12-31', 2), ['2026-12-31', '2027-01-01'])
  assert.equal(weekTitle('2026-12-14'), '14 – 20 Desember 2026')
  assert.equal(weekTitle('2026-12-28'), '28 Desember 2026 – 3 Januari 2027')
})

test('groupExams: ujian sama & jam sama = satu kartu, kelas urut angka', () => {
  const groups = groupExams([
    exam({ classroom_name: 'X RPL 10' }),
    exam({ classroom_name: 'X RPL 2', title: 'sas -  matematika' }),
    exam({ opens_at: '2026-12-17T00:30:00Z', due_at: '2026-12-17T02:00:00Z' }),
    exam({ opens_at: null, due_at: '2026-12-20T00:00:00Z' }),
    exam({ opens_at: null, due_at: '2026-12-25T00:00:00Z' }),
  ])
  assert.deepEqual(
    groups.map((g) => g.items.length),
    [2, 1, 2],
  )
  assert.deepEqual(
    groups[0].items.map((a) => a.classroom_name),
    ['X RPL 2', 'X RPL 10'],
  )
  assert.deepEqual(Object.keys(groupsByDay(groups)), ['2026-12-16', '2026-12-17'])
})

test('phaseOf: yang perlu perhatian didahulukan', () => {
  const live = new Date('2026-12-16T01:00:00Z').getTime()
  const after = new Date('2026-12-17T00:00:00Z').getTime()
  assert.equal(phaseOf([exam()], NOW), 'ready')
  assert.equal(phaseOf([exam()], live), 'live')
  assert.equal(phaseOf([exam()], after), 'done')
  assert.equal(phaseOf([exam(), exam({ is_published: false })], NOW), 'draft')
  assert.equal(phaseOf([exam({ question_count: 0, is_published: false })], NOW), 'empty')
  assert.equal(phaseOf([exam({ opens_at: null })], NOW), 'open')
})

test('needsSchedule: yang terbit & selesai tidak ditagih', () => {
  assert.equal(needsSchedule(exam()), false)
  assert.equal(
    needsSchedule(exam({ opens_at: null, is_published: false, is_past_due: true })),
    true,
  )
  assert.equal(needsSchedule(exam({ opens_at: null, is_past_due: true })), false)
})

test('startDate: minggu ini, lalu terdekat, lalu terakhir', () => {
  const days = { '2026-12-01': [], '2026-12-16': [], '2026-12-22': [] }
  assert.equal(startDate(days, '2026-12-15'), '2026-12-15')
  assert.equal(startDate(days, '2026-12-08'), '2026-12-16')
  assert.equal(startDate(days, '2027-02-01'), '2026-12-22')
  assert.equal(startDate({}, '2027-02-01'), '2027-02-01')
})

test('commonSessions & addMinutes', () => {
  const late = { opens_at: '2026-12-16T02:15:00Z', due_at: '2026-12-16T03:45:00Z' }
  assert.deepEqual(commonSessions([exam(late), exam(), exam(late), exam({ opens_at: null })]), [
    { start: '07:30', end: '09:00', count: 1 },
    { start: '09:15', end: '10:45', count: 2 },
  ])
  assert.equal(addMinutes('07:30', 95), '09:05')
  assert.equal(addMinutes('23:30', 90), '23:59')
})

test('findClashes: hanya kelas sama yang waktunya bertumpuk', () => {
  const moved = exam({ opens_at: null })
  const all = [moved, exam({ title: 'SAS - PAI' }), exam({ classroom_name: 'X TKJ 1' })]
  const at = (start, end) => findClashes([moved], all, { date: '2026-12-16', start, end })
  assert.deepEqual(
    at('08:00', '10:00').map((a) => a.title),
    ['SAS - PAI'],
  )
  assert.equal(at('09:00', '10:00').length, 0) // tepat bersambung = tidak bentrok
  assert.equal(findClashes([moved], all, { date: '', start: '08:00', end: '09:00' }).length, 0)
})

test('initialForm: pindah hari mempertahankan jam; belum terjadwal memilih sesi kosong', () => {
  const a = exam()
  assert.deepEqual(
    [initialForm([a], [a], '2026-12-18')].map((f) => [f.mode, f.date, f.start, f.end]),
    [['day', '2026-12-18', '07:30', '09:00']],
  )
  const b = exam({ classroom_name: 'X TKJ 1', opens_at: '2026-12-15T02:15:00Z', due_at: '2026-12-15T03:45:00Z' }) // prettier-ignore
  const fresh = exam({ opens_at: null, duration_minutes: null })
  const form = initialForm([fresh], [a, b, fresh], '2026-12-16')
  assert.deepEqual([form.start, form.end, form.duration_minutes], ['09:15', '10:45', ''])
  // Jadwal campuran: tanggal dikosongkan agar tidak tertimpa tanpa sengaja.
  assert.equal(initialForm([a, b], [a, b]).date, '')
})

test('undoRequests: jadwal lama per kelompok, yang lewat tenggat tidak bisa', () => {
  const a = exam()
  const b = exam({ opens_at: null, schedule_locked: false })
  const requests = undoRequests([a, b, exam()], NOW)
  assert.equal(requests.length, 2)
  assert.deepEqual(requests[1], {
    schedule: { assessments: [b.id], opens_at: null, due_at: b.due_at, duration_minutes: 90 },
    release: true,
  })
  assert.deepEqual(undoRequests([a], new Date(a.due_at).getTime() + 1), [])
})

test('dayTimeline: posisi balok & lajur saat bertumpuk', () => {
  const list = [
    exam({ opens_at: '2026-12-16T00:00:00Z', due_at: '2026-12-16T02:00:00Z' }), // 07-09
    exam({ opens_at: '2026-12-16T01:00:00Z', due_at: '2026-12-16T04:00:00Z' }), // 08-11
    exam({ opens_at: '2026-12-16T02:00:00Z', due_at: '2026-12-16T03:00:00Z' }), // 09-10
  ]
  const { hours, rows } = dayTimeline(list, '2026-12-16')
  assert.deepEqual(hours, [7, 8, 9, 10])
  assert.equal(rows[0].lanes, 2)
  assert.deepEqual(
    rows[0].bars.map((b) => [b.lane, b.left, b.width]),
    [
      [0, 0, 50],
      [1, 25, 75],
      [0, 50, 25],
    ],
  )
  assert.deepEqual(dayTimeline(list, '2026-12-17').rows, [])
})

test('titlePrefixes hanya awalan yang sering dipakai', () => {
  const list = [exam(), exam(), exam({ title: 'SAS: PAI' }), exam({ title: 'Kuis - Bab 1' })]
  assert.deepEqual(titlePrefixes(list), ['SAS'])
})
