import assert from 'node:assert/strict'
import { test } from 'node:test'
import {
  countSubjectsByCategory,
  filterNavByFeatures,
  filterSubjectRows,
  moveId,
  formatHistoryValue,
  formatSettingValue,
  sameValue,
  sourceLabel,
  totalWeight,
} from './settings.js'

test('teks ringkas nilai pengaturan per jenis isian', () => {
  assert.equal(formatSettingValue({ kind: 'int', unit: 'menit' }, 5), '5 menit')
  assert.equal(formatSettingValue({ kind: 'int' }, 75), '75')
  assert.equal(formatSettingValue({ kind: 'bool' }, false), 'Tidak')
  const choice = { kind: 'choice', options: [{ value: 'A5', label: 'Kertas A5' }] }
  assert.equal(formatSettingValue(choice, 'A5'), 'Kertas A5')
  assert.equal(formatSettingValue(choice, 'B4'), 'B4')
  const multi = {
    kind: 'multi',
    options: [
      { value: 'a', label: 'Satu' },
      { value: 'b', label: 'Dua' },
    ],
  }
  assert.equal(formatSettingValue(multi, ['a', 'b']), 'Satu, Dua')
  assert.equal(
    formatSettingValue({ kind: 'bands' }, [
      { label: 'A', min: 90 },
      { label: 'B', min: 0 },
    ]),
    'A ≥ 90, B ≥ 0',
  )
  assert.equal(
    formatSettingValue({ kind: 'weights' }, [{ label: 'Tugas', weight: 100 }]),
    'Tugas 100%',
  )
  const fields = {
    kind: 'fields',
    fields: [
      { name: 'max_px', label: 'Sisi', unit: 'px' },
      { name: 'quality', label: 'Kualitas', unit: '%' },
    ],
  }
  assert.equal(
    formatSettingValue(fields, { max_px: 1600, quality: 70 }),
    'Sisi 1600 px, Kualitas 70 %',
  )
  assert.equal(formatSettingValue({ kind: 'int' }, null), '-')
})

test('asal nilai yang berlaku', () => {
  assert.equal(sourceLabel('default', 'school'), 'Bawaan sistem')
  assert.equal(sourceLabel('school', 'school'), 'Diubah di sini')
  assert.equal(sourceLabel('school', 'subject'), 'Pengaturan sekolah')
})

test('perbandingan nilai dan jumlah bobot', () => {
  assert.ok(sameValue([{ label: 'A', min: 1 }], [{ label: 'A', min: 1 }]))
  assert.ok(!sameValue(75, 70))
  assert.equal(totalWeight([{ weight: 30 }, { weight: '20' }, { weight: '' }]), 50)
  assert.equal(totalWeight(null), 0)
})

test('menu fitur yang mati tidak tampil', () => {
  const nav = {
    groups: [
      { id: 'a', items: [{ label: 'Kelas' }, { label: 'Kuis QR', feature: 'kuis_qr' }] },
      { id: 'b', items: [{ label: 'Presentasi', feature: 'presentasi' }] },
    ],
  }
  const labels = (result) => result.groups.map((group) => group.items.map((item) => item.label))
  // Kelompok yang kosong ikut hilang.
  assert.deepEqual(labels(filterNavByFeatures(nav, { kuis_qr: false })), [['Kelas']])
  assert.deepEqual(labels(filterNavByFeatures(nav, { kuis_qr: true, presentasi: true })), [
    ['Kelas', 'Kuis QR'],
    ['Presentasi'],
  ])
  // Belum dimuat = fitur dianggap mati.
  assert.deepEqual(labels(filterNavByFeatures(nav, null)), [['Kelas']])
})

test('menu berizin khusus hanya tampil jika fitur menyala DAN akses diberikan', () => {
  const item = { label: 'Monitoring', feature: 'monitoring', access: 'monitoring' }
  const nav = { groups: [{ id: 'pantau', items: [item] }] }
  assert.equal(filterNavByFeatures(nav, { monitoring: true }).groups.length, 0)
  assert.equal(
    filterNavByFeatures(nav, { monitoring: false }, { monitoring: true }).groups.length,
    0,
  )
  assert.equal(
    filterNavByFeatures(nav, { monitoring: true }, { monitoring: true }).groups.length,
    1,
  )
})

test('teks nilai di riwayat', () => {
  assert.equal(formatHistoryValue(null), 'Bawaan')
  assert.equal(formatHistoryValue(true), 'Ya')
  assert.equal(formatHistoryValue(75), '75')
  assert.equal(formatHistoryValue(['a', 'b']), 'a, b')
  assert.equal(formatHistoryValue([{ label: 'A', min: 90 }]), 'A ≥ 90')
  assert.equal(formatHistoryValue([{ label: 'Tugas', weight: 30 }]), 'Tugas 30%')
  assert.equal(formatHistoryValue([{ code: 'presensi', weight: 40 }]), 'presensi 40%')
  assert.equal(formatHistoryValue({ max_px: 1600, quality: 70 }), 'max_px: 1600, quality: 70')
})

test('penyaring mapel per kategori', () => {
  const rows = [
    { subject: 1, name: 'Matematika', code: 'MTK', category: 1 },
    { subject: 2, name: 'Pemrograman Dasar', code: 'PD', category: 2 },
    { subject: 3, name: 'Bahasa Arab', code: 'BAR', category: null },
  ]
  assert.equal(filterSubjectRows(rows).length, 3)
  assert.deepEqual(
    filterSubjectRows(rows, { category: 'none' }).map((r) => r.subject),
    [3],
  )
  assert.deepEqual(
    filterSubjectRows(rows, { category: '2' }).map((r) => r.subject),
    [2],
  )
  assert.deepEqual(
    filterSubjectRows(rows, { search: 'mtk' }).map((r) => r.subject),
    [1],
  )
  assert.deepEqual(countSubjectsByCategory(rows), { none: 1, 1: 1, 2: 1 })
  assert.equal(
    formatSettingValue({ kind: 'mode', options: [{ value: 'lab', label: 'Lab' }] }, 'lab'),
    'Lab',
  )
})

test('pindah urutan', () => {
  assert.deepEqual(moveId([1, 2, 3], 3, -1), [1, 3, 2])
  assert.deepEqual(moveId([1, 2, 3], 1, -1), [1, 2, 3])
  assert.deepEqual(moveId([1, 2, 3], 3, 1), [1, 2, 3])
})
