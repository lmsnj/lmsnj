import assert from 'node:assert/strict'
import { test } from 'node:test'
import { cellState, nextActions, subjectsByGroup } from './progressBoard.js'

const item = (class_group, curriculum, subject, filled) => ({
  class_group,
  curriculum,
  subject,
  filled,
  expected: 10,
})
const group = (id, extra) => ({
  id,
  name: `R${id}`,
  state: 'draft',
  released: false,
  homeroom_teacher: { id: 1 },
  grades: { percent: 0 },
  homeroom: { percent: 0 },
  ...extra,
})
const full = { grades: { percent: 100 }, homeroom: { percent: 100 } }

test('subjectsByGroup: dua guru satu mapel = satu kotak', () => {
  const map = subjectsByGroup({
    teachers: [
      { id: 1, name: 'A', items: [item(1, 5, 'PAI', 10), item(1, 6, 'BIN', 3)] },
      { id: 2, name: 'B', items: [item(1, 5, 'PAI', 10)] },
      { id: null, name: 'Belum ada guru', items: [item(2, 7, 'SJR', 0)] },
    ],
  })
  assert.deepEqual(
    map[1].map((c) => c.subject),
    ['BIN', 'PAI'],
  )
  assert.deepEqual(map[1][1].teachers, ['A', 'B'])
  assert.deepEqual(map[2][0].teachers, [])
  assert.deepEqual(subjectsByGroup(null), {})
})

test('cellState', () => {
  const states = [
    [0, 0],
    [0, 10],
    [4, 10],
    [10, 10],
  ].map(([filled, expected]) => cellState({ filled, expected }))
  assert.deepEqual(states, ['none', 'empty', 'partial', 'done'])
})

test('nextActions: yang menghambat dulu, yang nol tidak ditampilkan', () => {
  const actions = nextActions({
    teachers: [
      { id: null, items: [{}, {}, {}] },
      { id: 1, expected: 10, filled: 0, items: [] },
      { id: 2, expected: 10, filled: 5, items: [] },
    ],
    class_groups: [
      group(1, { homeroom_teacher: null }),
      group(2, full),
      group(3, { state: 'submitted', ...full }),
      group(4, { state: 'final', ...full }),
      group(5, { state: 'final', released: true, ...full }),
    ],
  })
  assert.deepEqual(
    actions.map((a) => `${a.id}:${a.count}`),
    ['orphan:3', 'homeroom:1', 'idle:1', 'waiting:1', 'ready:1', 'unreleased:1'],
  )
  assert.deepEqual(nextActions({ teachers: [], class_groups: [] }), [])
})
