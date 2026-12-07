import assert from 'node:assert/strict'
import { test } from 'node:test'
import { isInvalidSession, isRetryableStatus, retryDelay } from './retry.js'

test('hanya 502/503 yang diulang', () => {
  assert.ok(isRetryableStatus(503))
  assert.ok(isRetryableStatus(502))
  for (const status of [200, 400, 401, 403, 404, 500, 504, undefined]) {
    assert.ok(!isRetryableStatus(status))
  }
})

test('jeda bertambah tiap percobaan', () => {
  assert.equal(
    retryDelay(1, () => 0),
    1000,
  )
  assert.equal(
    retryDelay(3, () => 0),
    3000,
  )
  assert.ok(retryDelay(2, () => 0.99) < 3000)
})

test('sesi hanya dianggap habis jika token ditolak', () => {
  assert.ok(isInvalidSession({ response: { status: 401 } }))
  assert.ok(isInvalidSession({ response: { status: 400 } }))
  assert.ok(!isInvalidSession({ response: { status: 503 } }))
  assert.ok(!isInvalidSession({ message: 'Network Error' })) // tanpa respons = jaringan putus
  assert.ok(!isInvalidSession(new Error('Tidak ada refresh token')))
})
