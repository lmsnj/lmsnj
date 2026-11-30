import assert from 'node:assert/strict'
import { test } from 'node:test'
import {
  filterParams,
  filterTeachers,
  formatProgress,
  newIndicatorRow,
  statusTone,
  unusedIndicators,
} from './monitoring.js'

test('filterParams membuang isian kosong dan tanggal di luar periode rentang', () => {
  assert.deepEqual(filterParams({ period: 'bulan_ini', date_from: '2026-01-01', major: '' }), {
    period: 'bulan_ini',
  })
  assert.deepEqual(
    filterParams({ period: 'rentang', date_from: '2026-01-01', date_to: '2026-01-31', teacher: 5 }),
    { period: 'rentang', date_from: '2026-01-01', date_to: '2026-01-31', teacher: 5 },
  )
  // Rentang belum lengkap: periode bawaan sekolah.
  assert.deepEqual(filterParams({ period: 'rentang', date_from: '2026-01-01', date_to: '' }), {})
})

test('statusTone: tertinggi hijau, terakhir merah, tanpa status abu-abu', () => {
  assert.match(statusTone(0), /brand/)
  assert.match(statusTone(1), /amber/)
  assert.match(statusTone(2), /red/)
  assert.match(statusTone(1, 2), /red/)
  assert.match(statusTone(null), /slate/)
})

test('formatProgress menampilkan target pecahan', () => {
  assert.equal(formatProgress(3, 4.5), '3 / 4,5')
  assert.equal(formatProgress(0, 0), '0 / –')
})

test('filterTeachers mencari & mengurutkan skor terendah dulu', () => {
  const rows = [
    { full_name: 'Ani', nip: '1', assignments: ['PWEB – XI RPL 1'], score: 80, status: 'Aktif' },
    { full_name: 'Budi', nip: '2', assignments: [], score: null, status: null },
    { full_name: 'Cici', nip: '3', assignments: ['MTK – X TKJ'], score: 20, status: 'Belum' },
  ]
  const names = (list) => list.map((row) => row.full_name)
  assert.deepEqual(names(filterTeachers(rows, { sort: 'score' })), ['Cici', 'Ani', 'Budi'])
  assert.deepEqual(names(filterTeachers(rows, { search: 'rpl' })), ['Ani'])
  assert.deepEqual(names(filterTeachers(rows, { status: 'none' })), ['Budi'])
  assert.deepEqual(names(filterTeachers(rows, { status: 'Belum' })), ['Cici'])
})

test('indikator yang belum dipakai & baris baru', () => {
  const catalog = [
    { code: 'presensi', counted: false },
    { code: 'materi', counted: true, target: 1 },
  ]
  assert.deepEqual(unusedIndicators(catalog, [{ code: 'presensi' }]), [catalog[1]])
  assert.deepEqual(newIndicatorRow(catalog[1]), { code: 'materi', weight: 0, target: 1 })
  assert.deepEqual(newIndicatorRow(catalog[0]), { code: 'presensi', weight: 0 })
})

test('formatJp & officialJpLabel', async () => {
  const { formatJp, officialJpLabel } = await import('./monitoring.js')
  assert.equal(formatJp({ scheduled: 24, recorded: 18, rate: 75 }), '18 / 24 JP (75%)')
  assert.equal(formatJp({ scheduled: 0 }), '–')
  assert.match(
    officialJpLabel({ weekly: 24, weekly_source: 'distribusi', official: 103.2 }),
    /Distribusi JP/,
  )
  assert.equal(officialJpLabel({ weekly: null }), 'JP resmi belum diisi')
})
