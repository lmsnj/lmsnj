import assert from 'node:assert/strict'
import test from 'node:test'
import { isExamPath, levelLabel, popupQueue, popupStatus } from './announcements.js'

test('pop-up tidak tampil di halaman mengerjakan asesmen', () => {
  assert.equal(isExamPath('/siswa/asesmen/12'), true)
  assert.equal(isExamPath('/siswa/asesmen'), false)
  assert.equal(isExamPath('/siswa/asesmen/'), false)
  assert.equal(isExamPath('/siswa'), false)
})

test('antrean pop-up melewati yang sudah ditutup', () => {
  assert.deepEqual(popupQueue([{ id: 1 }, { id: 2 }], [1]), [{ id: 2 }])
  assert.deepEqual(popupQueue(null, []), [])
})

test('keterangan pop-up: mati, tayang, hari terakhir, berakhir', () => {
  const item = { show_popup: true, popup_until: null, read_count: 3 }
  assert.equal(popupStatus({ ...item, show_popup: false }, '2026-12-23'), null)
  assert.equal(popupStatus(item, '2026-12-23'), 'Pop-up siswa · dibaca 3 siswa')
  const dated = { ...item, popup_until: '2026-12-23' }
  assert.equal(popupStatus(dated, '2026-12-23'), 'Pop-up siswa · dibaca 3 siswa')
  assert.equal(popupStatus(dated, '2026-12-24'), 'Pop-up berakhir · dibaca 3 siswa')
})

test('label tingkat', () => {
  assert.equal(levelLabel('warning'), 'Peringatan')
  assert.equal(levelLabel(undefined), 'Info')
})
