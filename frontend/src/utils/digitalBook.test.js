import assert from 'node:assert/strict'
import test from 'node:test'
import { bookPages, pageSize, snippet, spreadPages, spreadStart, turnPage } from './digitalBook.js'

test('sampul belakang selalu di sisi kiri saat dua halaman', () => {
  for (const count of [1, 2, 7, 8]) {
    const pages = bookPages(count, true)
    assert.equal(pages.at(-1).kind, 'back')
    assert.equal((pages.length - 1) % 2, 1)
    assert.equal(bookPages(count, false).length, count + 3)
  }
})

test('membalik dari sampul sampai akhir melewati semua halaman, lalu kembali', () => {
  for (const double of [true, false]) {
    const total = bookPages(7, double).length
    const seen = []
    let start = 0
    for (;;) {
      seen.push(...spreadPages(start, total, double).filter((page) => page !== null))
      const next = turnPage(start, 1, total, double)
      if (next === start) break
      assert.equal(turnPage(next, -1, total, double), start)
      start = next
    }
    assert.deepEqual(seen, [...Array(total).keys()])
  }
})

test('halaman dalam satu bukaan punya awal yang sama', () => {
  assert.equal(spreadStart(0, true), 0)
  assert.equal(spreadStart(3, true), 3)
  assert.equal(spreadStart(4, true), 3)
  assert.equal(spreadStart(4, false), 4)
})

test('ukuran buku muat di layar', () => {
  const wide = pageSize(1200, 640, true)
  assert.ok(wide.width * 2 <= 1200 && wide.height <= 640)
  assert.deepEqual(pageSize(374, 600, false), { width: 374, height: 600 })
})

test('potongan hasil pencarian', () => {
  assert.deepEqual(snippet('Tekan  Impor Excel, lalu unduh', 'impor'), [
    'Tekan ',
    'Impor',
    ' Excel, lalu unduh',
  ])
  assert.equal(snippet('Tekan Simpan', 'rapor'), null)
  assert.equal(snippet('Tekan Simpan', ' '), null)
})
