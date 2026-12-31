import assert from 'node:assert/strict'
import { test } from 'node:test'
import {
  applySync,
  dayLabel,
  firstUnreadId,
  linkParts,
  listTime,
  mergeMessages,
  presenceText,
  threadRows,
} from './chatFormat.js'

const now = new Date(2026, 11, 31, 10, 0)
const at = (day, hour = 8) => new Date(2026, 11, day, hour, 5).toISOString()
const msg = (id, sender = 1, extra = {}) => ({
  id,
  sender,
  body: `p${id}`,
  created_at: at(31),
  read_at: null,
  deleted: false,
  reply_to: null,
  ...extra,
})

test('nama hari memakai hari kalender', () => {
  assert.equal(dayLabel(at(31), now), 'Hari ini')
  assert.equal(dayLabel(at(30, 23), now), 'Kemarin')
  assert.equal(dayLabel(at(28), now), 'Senin')
  assert.equal(dayLabel(at(1), now), '1 Desember 2026')
  assert.equal(listTime(at(31), now), '08.05')
  assert.equal(listTime(null, now), '')
})

test('status lawan bicara', () => {
  const seen = { online: false, typing: false, last_seen_at: at(30) }
  assert.equal(presenceText({ ...seen, online: true, typing: true }, now), 'sedang mengetik…')
  assert.equal(presenceText({ ...seen, online: true }, now), 'online')
  assert.equal(presenceText(seen, now), 'terakhir dilihat kemarin pukul 08.05')
  assert.equal(presenceText({ ...seen, last_seen_at: null }, now), '')
  assert.equal(presenceText(null, now), '')
})

test('tautan dikenali tanpa tanda baca penutup, skema lain diabaikan', () => {
  assert.deepEqual(linkParts('Buka https://a.id/x?y=1, lalu (www.b.id).'), [
    { text: 'Buka ' },
    { text: 'https://a.id/x?y=1', href: 'https://a.id/x?y=1' },
    { text: ', lalu (' },
    { text: 'www.b.id', href: 'https://www.b.id' },
    { text: ').' },
  ])
  assert.deepEqual(linkParts('javascript:alert(1)'), [{ text: 'javascript:alert(1)' }])
})

test('pesan digabung tanpa ganda dan tetap urut', () => {
  // Pesan sendiri (12) tampil lebih dulu, lalu pesan lawan bicara (11) menyusul dari server.
  const merged = mergeMessages([msg(10), msg(12)], [msg(11, 2), msg(12)])
  assert.deepEqual(
    merged.map((m) => m.id),
    [10, 11, 12],
  )
})

test('sinkron menandai dibaca & dihapus, dan tidak mengubah apa pun jika sama', () => {
  const quote = { id: 1, sender: 1, body: 'p1', deleted: false }
  const list = [msg(1), msg(2, 2, { reply_to: quote }), msg(3)]
  const next = applySync(list, { messages: [], read_up_to: 1, deleted: [1] }, 1)
  assert.equal(next[0].body, '')
  assert.ok(next[0].deleted && next[0].read_at)
  assert.ok(next[1].reply_to.deleted && !next[1].read_at)
  assert.equal(next[2].read_at, null)
  assert.equal(applySync(next, { messages: [], read_up_to: 1, deleted: [1] }, 1), next)
})

test('baris obrolan: pemisah hari, belum dibaca, dan ekor gelembung', () => {
  const list = [msg(1, 1, { created_at: at(30) }), msg(2), msg(3), msg(4, 2)]
  const rows = threadRows(list, 4, now)
  assert.deepEqual(
    rows.map((r) => (r.type === 'message' ? `${r.key}${r.first ? '*' : ''}` : r.type)),
    ['day', '1*', 'day', '2*', '3', 'unread', '4*'],
  )
})

test('pesan pertama yang belum dibaca', () => {
  const list = [msg(1, 2, { read_at: at(31) }), msg(2), msg(3, 2), msg(4, 2)]
  assert.equal(firstUnreadId(list, 1), 3)
  const read = list.map((m) => ({ ...m, read_at: at(31) }))
  assert.equal(firstUnreadId(read, 1), null)
  assert.equal(firstUnreadId(read, 1, 2), 3)
})
