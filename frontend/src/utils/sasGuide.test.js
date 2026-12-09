import assert from 'node:assert/strict'
import test from 'node:test'
import {
  firstOpenStep,
  guideKey,
  guideProgress,
  loadChecks,
  saveChecks,
  stepDone,
  toggleCheck,
} from './sasGuide.js'

const STEPS = [{ items: [{ id: 'a1' }, { id: 'a2' }] }, { items: [{ id: 'b1' }] }]

function memoryStorage() {
  const data = {}
  return { getItem: (k) => data[k] ?? null, setItem: (k, v) => (data[k] = v) }
}

test('simpan & muat centang per pengguna', () => {
  const storage = memoryStorage()
  saveChecks(guideKey(7), ['a1'], storage)
  assert.deepEqual(loadChecks(guideKey(7), storage), ['a1'])
  assert.deepEqual(loadChecks(guideKey(8), storage), [])
})

test('isi rusak atau storage tidak ada = kosong', () => {
  const storage = memoryStorage()
  storage.setItem('x', '{rusak')
  assert.deepEqual(loadChecks('x', storage), [])
  storage.setItem('y', '{"a":1}')
  assert.deepEqual(loadChecks('y', storage), [])
  assert.deepEqual(loadChecks('z', undefined), [])
})

test('toggleCheck menambah lalu menghapus', () => {
  assert.deepEqual(toggleCheck([], 'a1'), ['a1'])
  assert.deepEqual(toggleCheck(['a1', 'b1'], 'a1'), ['b1'])
})

test('progres, langkah selesai, dan langkah yang dibuka', () => {
  assert.deepEqual(guideProgress(STEPS, ['a1']), { done: 1, total: 3, percent: 33 })
  assert.equal(stepDone(STEPS[0], ['a1']), false)
  assert.equal(stepDone(STEPS[0], ['a1', 'a2']), true)
  assert.equal(firstOpenStep(STEPS, []), 0)
  assert.equal(firstOpenStep(STEPS, ['a1', 'a2']), 1)
  assert.equal(firstOpenStep(STEPS, ['a1', 'a2', 'b1']), 1)
})
