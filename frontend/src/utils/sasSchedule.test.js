import assert from 'node:assert/strict'
import { test } from 'node:test'
import {
  clockOffset,
  countByStatus,
  countdownParts,
  dateBox,
  initials,
  isHighlighted,
  nextExam,
  relativeLabel,
  sasStatus,
  sortBySchedule,
  subjectColor,
  todayLabel,
  windowLabel,
} from './sasSchedule.js'

// 16 Des 2026 05.00 WIB (= 15 Des 22.00 UTC)
const NOW = Date.parse('2026-12-15T22:00:00Z')
const at = (iso) => new Date(Date.parse(iso)).toISOString()
const exam = (id, opens, due, extra = {}) => ({
  id,
  subject_id: id,
  subject_name: `Mapel ${id}`,
  opens_at: opens && at(opens),
  due_at: at(due),
  my_attempt: null,
  ...extra,
})

// Ujian hari ini 10.30-11.45 WIB
const today = exam(1, '2026-12-16T03:30:00Z', '2026-12-16T04:45:00Z')
const later = exam(2, '2026-12-19T03:30:00Z', '2026-12-19T04:45:00Z')
const running = exam(3, '2026-12-15T21:00:00Z', '2026-12-15T22:40:00Z')
const done = exam(4, '2026-12-14T03:30:00Z', '2026-12-14T04:45:00Z', {
  my_attempt: { status: 'graded' },
})
const missed = exam(5, '2026-12-14T03:30:00Z', '2026-12-14T04:45:00Z')

test('status dihitung dari jam (server) yang diberikan', () => {
  assert.equal(sasStatus(today, NOW), 'upcoming')
  assert.equal(sasStatus(running, NOW), 'ongoing')
  assert.equal(sasStatus(done, NOW), 'submitted')
  assert.equal(sasStatus(missed, NOW), 'missed')
  // tanpa jam dibuka = langsung berlangsung sampai tenggat
  assert.equal(sasStatus(exam(6, null, '2026-12-16T00:00:00Z'), NOW), 'ongoing')
  // sedang dikerjakan belum dikumpulkan tetap berlangsung
  assert.equal(sasStatus({ ...running, my_attempt: { status: 'in_progress' } }, NOW), 'ongoing')
  // status berganti sendiri saat waktu berjalan
  assert.equal(sasStatus(today, Date.parse('2026-12-16T03:30:00Z')), 'ongoing')
  assert.equal(sasStatus(today, Date.parse('2026-12-16T04:46:00Z')), 'missed')
})

test('hitungan per status & ujian terdekat', () => {
  const list = [later, today, running, done, missed]
  assert.deepEqual(countByStatus(list, NOW), {
    all: 5,
    upcoming: 2,
    ongoing: 1,
    submitted: 1,
    missed: 1,
  })
  assert.equal(nextExam(list, NOW).assessment.id, 3)
  assert.equal(nextExam(list, NOW).status, 'ongoing')
  assert.equal(nextExam([later, today], NOW).assessment.id, 1)
  assert.equal(nextExam([done, missed], NOW), null)
  assert.deepEqual(
    sortBySchedule(list).map((a) => a.id),
    [4, 5, 3, 1, 2],
  )
})

test('hitung mundur, keterangan relatif, dan label waktu WIB', () => {
  assert.deepEqual(countdownParts(((1 * 24 + 5) * 3600 + 18 * 60 + 44) * 1000), {
    days: 1,
    hours: 5,
    minutes: 18,
    seconds: 44,
  })
  assert.deepEqual(countdownParts(-5000), { days: 0, hours: 0, minutes: 0, seconds: 0 })
  assert.equal(relativeLabel(today, NOW), 'Dibuka dalam 5 jam')
  assert.equal(relativeLabel(later, NOW), 'Dibuka dalam 3 hari')
  assert.equal(relativeLabel(running, NOW), 'Ditutup dalam 40 menit')
  assert.equal(relativeLabel(missed, NOW), 'Sudah ditutup')
  assert.equal(todayLabel(today, NOW), 'Hari ini · 5 jam lagi')
  assert.equal(todayLabel(later, NOW), null)
  assert.equal(isHighlighted(today, NOW), true)
  assert.equal(isHighlighted(later, NOW), false)
  assert.equal(windowLabel(today), '10.30 – 11.45 WIB')
  assert.deepEqual(dateBox(Date.parse(today.opens_at)), { day: 'RAB', date: '16', month: 'DES' })
})

test('selisih jam server, warna mapel tetap, inisial', () => {
  assert.equal(clockOffset('2026-12-16T00:00:10Z', Date.parse('2026-12-16T00:00:00Z')), 10000)
  assert.equal(clockOffset(undefined, 123), 0)
  assert.equal(subjectColor({ subject_id: 7 }), subjectColor({ subject_id: 13 }))
  assert.notEqual(subjectColor({ subject_id: 1 }), subjectColor({ subject_id: 2 }))
  assert.equal(initials('A. Zainuddin Bagir'), 'AZ')
  assert.equal(initials(''), '?')
})
