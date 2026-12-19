import assert from 'node:assert/strict'
import { test } from 'node:test'
import {
  EMPTY_SCHEDULE_FILTERS,
  EMPTY_SCHEDULE_FORM,
  EMPTY_SETTINGS_FORM,
  settingsPayload,
  settingsSummary,
  formFromAssessment,
  isOpenWithoutSchedule,
  scheduleSummary,
  filterSchedule,
  hasScheduleChange,
  schedulePayload,
  subjectNames,
} from './examSchedule.js'

const LIST = [
  {
    id: 1,
    question_count: 20,
    title: 'SAS - Matematika',
    classroom_name: 'X RPL 1',
    classroom_grade: 'X',
    subject_name: 'Matematika',
    is_published: true,
  },
  {
    id: 2,
    question_count: 0,
    title: 'SAS - Bahasa Arab',
    classroom_name: 'XI TKJ 1',
    classroom_grade: 'XI',
    subject_name: 'Bahasa Arab',
    is_published: false,
  },
  {
    id: 3,
    question_count: 5,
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

test('filterSchedule menyaring asesmen yang sudah / belum ada soal', () => {
  assert.deepEqual(
    ids(filterSchedule(LIST, { ...EMPTY_SCHEDULE_FILTERS, questions: 'with' })),
    [1, 3],
  )
  assert.deepEqual(
    ids(filterSchedule(LIST, { ...EMPTY_SCHEDULE_FILTERS, questions: 'without' })),
    [2],
  )
  assert.deepEqual(
    ids(filterSchedule(LIST, { ...EMPTY_SCHEDULE_FILTERS, questions: 'with', status: 'draft' })),
    [3],
  )
})

test('subjectNames unik dan urut abjad', () => {
  assert.deepEqual(subjectNames(LIST), ['Bahasa Arab', 'Matematika'])
})

test('schedulePayload hanya mengirim isian yang diisi', () => {
  const iso = (v) => `iso:${v}`
  const empty = { ...EMPTY_SCHEDULE_FORM, mode: 'free' }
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

test('mode satu hari: dibuka & tenggat di tanggal yang sama', () => {
  const iso = (v) => `iso:${v}`
  const form = { ...EMPTY_SCHEDULE_FORM, date: '2026-12-15' }
  assert.equal(hasScheduleChange({ ...EMPTY_SCHEDULE_FORM }), false)
  assert.equal(hasScheduleChange(form), true)
  assert.deepEqual(schedulePayload([4], form, iso), {
    assessments: [4],
    opens_at: 'iso:2026-12-15T07:30',
    due_at: 'iso:2026-12-15T12:00',
  })
  assert.match(scheduleSummary(form), /15 Desember 2026 pukul 07\.30 sampai 12\.00/)
})

test('isOpenWithoutSchedule dan saringan "belum dijadwalkan"', () => {
  const list = [
    { ...LIST[0], opens_at: null, is_past_due: false },
    { ...LIST[0], id: 9, opens_at: '2026-12-15T00:30:00Z', is_past_due: false },
    { ...LIST[1], opens_at: null, is_past_due: false },
  ]
  assert.equal(isOpenWithoutSchedule(list[0]), true)
  assert.equal(isOpenWithoutSchedule(list[1]), false)
  assert.deepEqual(
    ids(filterSchedule(list, { ...EMPTY_SCHEDULE_FILTERS, status: 'unscheduled' })),
    [1],
  )
})

test('formFromAssessment: jadwal satu hari & bebas', () => {
  const toLocal = (value) => value.slice(0, 16) // contoh: waktu sudah setempat
  assert.deepEqual(
    formFromAssessment(
      { opens_at: '2026-12-16T07:30', due_at: '2026-12-16T12:00', duration_minutes: 90 },
      toLocal,
    ),
    {
      ...EMPTY_SCHEDULE_FORM,
      mode: 'day',
      date: '2026-12-16',
      start: '07:30',
      end: '12:00',
      duration_minutes: '90',
    },
  )
  const free = formFromAssessment({ opens_at: null, due_at: '2026-12-20T23:59' }, toLocal)
  assert.equal(free.mode, 'free')
  assert.equal(free.opens_at, '')
  assert.equal(free.due_at, '2026-12-20T23:59')
})

test('settingsPayload: hanya isian yang diubah', () => {
  const toIso = (v) => `${v}Z`
  assert.deepEqual(settingsPayload(EMPTY_SETTINGS_FORM, toIso), {})
  assert.deepEqual(
    settingsPayload(
      {
        ...EMPTY_SETTINGS_FORM,
        passing_score: '75',
        remedial_attempts: '2',
        remedialDue: 'date',
        remedial_due_at: '2026-12-20T12:00',
        max_violations: '0',
        shuffle_questions: 'yes',
        lock_device: 'no',
        exam_event: 'none',
        proctorsMode: 'set',
        proctors: [4, 5],
      },
      toIso,
    ),
    {
      passing_score: 75,
      remedial_attempts: 2,
      remedial_due_at: '2026-12-20T12:00Z',
      max_violations: 0,
      shuffle_questions: true,
      lock_device: false,
      exam_event: null,
      proctors: [4, 5],
    },
  )
  assert.deepEqual(
    settingsPayload(
      { ...EMPTY_SETTINGS_FORM, passing_score: 'none', remedialDue: 'follow' },
      toIso,
    ),
    { passing_score: null, remedial_due_at: null },
  )
})

test('settingsSummary', () => {
  assert.equal(settingsSummary({}), '')
  assert.equal(
    settingsSummary({
      passing_score: 75,
      remedial_attempts: 2,
      shuffle_questions: true,
      proctors: [1],
    }),
    'KKM 75 · Remedial 2× · Acak soal · 1 pengawas',
  )
})

test('settingsPayload: remedial dibuka (hari remedial)', () => {
  const toIso = (v) => `${v}Z`
  assert.deepEqual(
    settingsPayload(
      { ...EMPTY_SETTINGS_FORM, remedialOpens: 'date', remedial_opens_at: '2026-12-26T07:00' },
      toIso,
    ),
    { remedial_opens_at: '2026-12-26T07:00Z' },
  )
  assert.deepEqual(settingsPayload({ ...EMPTY_SETTINGS_FORM, remedialOpens: 'now' }, toIso), {
    remedial_opens_at: null,
  })
  assert.match(
    settingsSummary({ remedial_attempts: 1, remedial_opens_at: '2026-12-26T07:00:00' }),
    /Remedial dibuka 26\/12/,
  )
})
