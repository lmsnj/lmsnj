import assert from 'node:assert/strict'
import { test } from 'node:test'
import { activeMenu, countMenu, groupBadge, searchMenu } from './menu.js'

const nav = {
  groups: [
    {
      id: 'mengajar',
      label: 'Mengajar',
      items: [
        { label: 'Ruang Kelas', to: '/guru/kelas', info: 'Kelas yang Anda ajar' },
        { label: 'Materi', to: '/guru/materi' },
        { label: 'Segera', soon: true },
      ],
    },
    {
      id: 'ujian',
      label: 'Ujian',
      items: [
        { label: 'Kartu', to: '/guru/ujian' },
        { label: 'Obrolan', to: '/obrolan', badge: 'chat' },
      ],
    },
  ],
}

test('halaman aktif ditemukan dari alamat, termasuk halaman rincian', () => {
  assert.equal(activeMenu(nav, '/guru/kelas/3').item.label, 'Ruang Kelas')
  assert.equal(activeMenu(nav, '/guru/ujian').group.id, 'ujian')
  assert.equal(activeMenu(nav, '/guru'), null)
  // Awalan yang mirip bukan halaman yang sama.
  assert.equal(activeMenu(nav, '/guru/kelas-lain'), null)
})

test('alamat yang lebih panjang menang', () => {
  const nested = {
    groups: [
      {
        id: 'a',
        items: [
          { label: 'A', to: '/a' },
          { label: 'B', to: '/a/b' },
        ],
      },
    ],
  }
  assert.equal(activeMenu(nested, '/a/b/1').item.label, 'B')
  assert.equal(activeMenu(nested, '/a/c').item.label, 'A')
})

test('pencarian menu mencakup label, penjelasan, dan nama kelompok', () => {
  const labels = (text) => searchMenu(nav, text).map(({ item }) => item.label)
  assert.deepEqual(labels('AJAR kelas'), ['Ruang Kelas'])
  assert.deepEqual(labels('ujian'), ['Kartu', 'Obrolan'])
  assert.deepEqual(labels('  '), [])
  assert.deepEqual(labels('tidak ada'), [])
})

test('jumlah menu dan pemberitahuan per kelompok', () => {
  assert.equal(countMenu(nav), 5)
  assert.equal(groupBadge(nav.groups[1], { chat: 4 }), 4)
  assert.equal(groupBadge(nav.groups[0], { chat: 4 }), 0)
})
