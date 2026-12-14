import assert from 'node:assert/strict'
import { test } from 'node:test'
import {
  EMPTY_SCHEDULE_FILTERS,
  filterSchedule,
  hasScheduleChange,
  schedulePayload,
  subjectNames,
} from './examSchedule.js'

const LIST = [
  {
    id: 1,
    title: 'SAS - Matematika',
    classroom_name: 'X RPL 1',
    classroom_grade: 'X',
    subject_name: 'Matematika',
    is_published: true,
  },
  {
    id: 2,
    title: 'SAS - Bahasa Arab',
    classroom_name: 'XI TKJ 1',
    classroom_grade: 'XI',
    subject_name: 'Bahasa Arab',
    is_published: false,
  },
  {
    id: 3,
    title: 'Kuis 1',
    classroom_name: 'X TKJ 2',
    classroom_grade: 'X',
    subject_name: 'Matematika',
    is_published: false,
  },
]

const ids = (list) => list.map((a) => a.id)

test('filterSchedule menyaring judul/kelas, tingkat, mapel, status', () => {
  assert.deepEqual(ids(filterSchedule(LIST, EMPTY_SCHEDULE_FILTERS)), [1, 2, 3])
  assert.deepEqual(ids(filterSchedule(LIST, { ...EMPTY_SCHEDULE_FILTERS, search: 'sas' })), [1, 2])
  assert.deepEqual(ids(filterSchedule(LIST, { ...EMPTY_SCHEDULE_FILTERS, search: 'tkj' })), [2, 3])
  assert.deepEqual(ids(filterSchedule(LIST, { ...EMPTY_SCHEDULE_FILTERS, grade: 'X' })), [1, 3])
  assert.deepEqual(
    ids(
      filterSchedule(LIST, { ...EMPTY_SCHEDULE_FILTERS, subject: 'Matematika', status: 'draft' }),
    ),
    [3],
  )
  assert.deepEqual(
    ids(filterSchedule(LIST, { ...EMPTY_SCHEDULE_FILTERS, status: 'published' })),
    [1],
  )
})

test('subjectNames unik dan urut abjad', () => {
  assert.deepEqual(subjectNames(LIST), ['Bahasa Arab', 'Matematika'])
})

test('schedulePayload hanya mengirim isian yang diisi', () => {
  const iso = (v) => `iso:${v}`
  const empty = { opens_at: '', due_at: '', duration_minutes: '', clearOpens: false }
  assert.equal(hasScheduleChange(empty), false)
  assert.deepEqual(schedulePayload([1], { ...empty, opens_at: '2026-12-15T07:30' }, iso), {
    assessments: [1],
    opens_at: 'iso:2026-12-15T07:30',
  })
  assert.deepEqual(
    schedulePayload(
      [1, 2],
      { ...empty, opens_at: 'x', clearOpens: true, duration_minutes: '90' },
      iso,
    ),
    { assessments: [1, 2], opens_at: null, duration_minutes: 90 },
  )
  assert.equal(hasScheduleChange({ ...empty, due_at: '2026-12-20T23:59' }), true)
})
