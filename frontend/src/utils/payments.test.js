import assert from 'node:assert/strict'
import test from 'node:test'
import { dueMonths, periodLabel, periodOptions } from './payments.js'

test('nama pelunasan mengikuti periode sekolah', () => {
  assert.equal(periodLabel(0, 'bulanan'), 'Belum bayar')
  assert.equal(periodLabel(6, 'bulanan'), 'Desember')
  assert.equal(periodLabel(6, 'triwulan'), 'Triwulan 2')
  assert.equal(periodLabel(4, 'caturwulan'), 'Caturwulan 1')
  assert.equal(periodLabel(6, 'semester'), 'Semester 1')
  assert.equal(periodLabel(12, 'tahunan'), 'Setahun')
  assert.equal(periodLabel(6, undefined), 'Triwulan 2')
})

test('pilihan periode; catatan dari periode lama tetap terlihat', () => {
  assert.equal(periodOptions('bulanan').length, 13)
  assert.deepEqual(
    periodOptions('semester').map((option) => option.label),
    ['Belum bayar', 'Semester 1 (s.d. Desember)', 'Semester 2 (s.d. Juni)'],
  )
  assert.deepEqual(
    periodOptions('semester', 7).map((option) => option.value),
    [0, 6, 7, 12],
  )
  assert.equal(periodOptions('semester', 7)[2].label, 'Januari')
})

test('bulan yang seharusnya sudah lunas', () => {
  const december = new Date(2026, 11, 31)
  assert.equal(dueMonths('2026/2027', 'bulanan', december), 6)
  assert.equal(dueMonths('2026/2027', 'bulanan', new Date(2027, 0, 1)), 7)
  assert.equal(dueMonths('2026/2027', 'triwulan', new Date(2027, 0, 1)), 9)
  assert.equal(dueMonths('2026/2027', 'tahunan', december), 12)
  assert.equal(dueMonths('2025/2026', 'bulanan', december), 12) // tahun ajaran sudah lewat
  assert.equal(dueMonths('2027/2028', 'bulanan', december), 1) // belum mulai
})
