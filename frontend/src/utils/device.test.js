import assert from 'node:assert/strict'
import { test } from 'node:test'
import { deviceId, makeDeviceId } from './device.js'

const memoryStorage = () => {
  const data = new Map()
  return { getItem: (k) => data.get(k) ?? null, setItem: (k, v) => data.set(k, v) }
}

test('deviceId tetap sama di browser yang sama, beda di browser lain', () => {
  const lab = memoryStorage()
  const first = deviceId(lab)
  assert.equal(deviceId(lab), first)
  assert.notEqual(deviceId(memoryStorage()), first)
  assert.ok(first.length >= 32 && first.length <= 64)
})

test('deviceId tetap jalan jika penyimpanan diblokir', () => {
  const blocked = {
    getItem: () => {
      throw new Error('diblokir')
    },
  }
  assert.equal(deviceId(blocked), deviceId(blocked))
  assert.match(makeDeviceId(), /^[0-9a-f-]+$/)
})
