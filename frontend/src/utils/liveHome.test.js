import assert from 'node:assert/strict'
import test from 'node:test'
import {
  boardAt,
  boardRange,
  buildMissions,
  clockText,
  countdown,
  dayLabels,
  lessonState,
  missingAttendance,
  percentOf,
  secondsOfDay,
  setupSteps,
  toSeconds,
} from './liveHome.js'

const at = (text) => toSeconds(`${text}:00`)
const lesson = (starts_at, ends_at, extra) => ({
  starts_at: `${starts_at}:00`,
  ends_at: `${ends_at}:00`,
  ...extra,
})
const LESSONS = [lesson('07:00', '08:00', { recorded: true }), lesson('09:00', '10:00')]

test('jam mengikuti WIB, bukan zona waktu perangkat', () => {
  assert.equal(secondsOfDay(Date.parse('2026-12-31T00:30:00Z')), at('07:30'))
  assert.equal(secondsOfDay(Date.parse('2026-12-31T18:00:00Z')), at('01:00'))
  assert.equal(clockText(at('07:05')), '07.05')
})

test('hitung mundur', () => {
  assert.equal(countdown(725), '12:05')
  assert.equal(countdown(-3), '0:00')
  assert.equal(countdown(3600), '1 jam')
  assert.equal(countdown(7800), '2 jam 10 mnt')
})

test('keadaan pelajaran sepanjang hari', () => {
  assert.equal(lessonState([], 0).phase, 'empty')
  const now = lessonState(LESSONS, at('07:15'))
  assert.deepEqual([now.phase, now.percent, now.left], ['now', 25, 2700])
  assert.equal(now.next, LESSONS[1])
  // Tepat jam selesai = sudah bukan pelajaran itu.
  const pause = lessonState(LESSONS, at('08:00'))
  assert.deepEqual([pause.phase, pause.left], ['break', 3600])
  assert.equal(lessonState(LESSONS, at('10:00')).phase, 'finished')
})

test('presensi yang terlewat hanya untuk pelajaran yang sudah dimulai', () => {
  assert.equal(missingAttendance(LESSONS, at('08:30')).length, 0)
  assert.deepEqual(missingAttendance(LESSONS, at('09:00')), [LESSONS[1]])
})

test('misi urut dari yang paling mendesak, materi paling akhir', () => {
  const live = {
    locked_tasks: [9],
    open_assessments: [{ id: 1, title: 'Kuis', subject_name: 'PWEB', at: '2026-12-31T10:00:00Z' }],
    subjects: [
      { teaching_assignment: 5, subject_name: 'A', next: { id: 1, title: 'Baru', opened: false } },
      { teaching_assignment: 6, subject_name: 'B', next: { id: 2, title: 'Lanjut', opened: true } },
      { teaching_assignment: 7, subject_name: 'C', next: null },
    ],
  }
  const tasks = [
    { id: 2, title: 'T2', due_at: '2027-01-02T10:00:00Z' },
    { id: 3, title: 'T3', due_at: '2026-12-30T10:00:00Z', is_past_due: true },
    { id: 9, title: 'Terkunci', due_at: '2026-12-30T10:00:00Z' },
  ]
  assert.deepEqual(
    buildMissions(live, tasks).map((mission) => mission.key),
    ['task-3', 'assessment-1', 'task-2', 'material-2', 'material-1'],
  )
})

test('papan kelas pada jam tertentu', () => {
  const rooms = [
    { id: 1, lessons: LESSONS },
    { id: 2, lessons: [] },
  ]
  assert.deepEqual(
    boardAt(rooms, at('09:30')).map((room) => room.lesson),
    [LESSONS[1], null],
  )
  assert.deepEqual(boardRange(rooms), { start: at('07:00'), end: at('10:00') })
  assert.equal(boardRange([{ lessons: [] }]), null)
})

test('persen dan label hari', () => {
  assert.equal(percentOf(1, 3), 33)
  assert.equal(percentOf(0, 0), 0)
  const label = dayLabels('2026-12-31')
  assert.equal(label.number, 31)
  assert.match(label.title, /Kamis/)
})

test('langkah persiapan sekolah baru mengikuti data asli', () => {
  const empty = { teachers: 0, classrooms: 0, students: 0, subjects: 0, teaching_assignments: 0 }
  assert.equal(setupSteps(empty, false).find((step) => !step.done).id, 'teachers')
  const filled = { teachers: 1, classrooms: 1, students: 1, subjects: 1, teaching_assignments: 1 }
  assert.deepEqual(
    setupSteps(filled, false)
      .filter((step) => !step.done)
      .map((step) => step.id),
    ['timetable'],
  )
  assert.ok(setupSteps(filled, true).every((step) => step.done))
})
