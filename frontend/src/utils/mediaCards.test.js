import assert from 'node:assert/strict'
import { test } from 'node:test'
import { mediaCards, mediaState } from './mediaCards.js'

const media = (id, progress) => ({ id, material_type: 'media', progress })

test('keadaan media bagi siswa', () => {
  assert.equal(mediaState(media(1, { locked: true, opened: true })), 'locked')
  assert.equal(mediaState(media(1, { opened: false, checks: [] })), 'new')
  assert.equal(mediaState(media(1, { opened: true, checks: [{ key: 'media' }] })), 'ongoing')
  assert.equal(
    mediaState(media(1, { opened: true, checks: [{ key: 'media', done: true }] })),
    'done',
  )
  assert.equal(mediaState(media(1, null)), 'new')
})

test('hanya media interaktif; yang sedang dikerjakan lebih dulu, terkunci terakhir', () => {
  const list = [
    media(1, { locked: true }),
    { id: 2, material_type: 'pdf' },
    media(3, { opened: false }),
    media(4, { opened: true }),
  ]
  assert.deepEqual(
    mediaCards(list).map(({ material }) => material.id),
    [4, 3, 1],
  )
})
