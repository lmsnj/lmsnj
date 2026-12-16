import assert from 'node:assert/strict'
import { test } from 'node:test'
import {
  MANUAL,
  attendance,
  dateParts,
  proctorSlots,
  proctorsChanged,
  roomTime,
  spellNumber,
  splitColumns,
} from './examDocuments.js'

test('angka terbilang untuk berita acara', () => {
  assert.equal(spellNumber(17), 'tujuh belas')
  assert.equal(spellNumber(11), 'sebelas')
  assert.equal(spellNumber(30), 'tiga puluh')
  assert.equal(spellNumber(115), 'seratus lima belas')
  assert.equal(spellNumber(2026), 'dua ribu dua puluh enam')
  assert.equal(spellNumber(1000), 'seribu')
})

test('bagian tanggal: hari & terbilang', () => {
  const parts = dateParts('2026-12-17')
  assert.equal(parts.weekday, 'Kamis')
  assert.equal(parts.long, '17 Desember 2026')
  assert.deepEqual(parts.words, {
    day: 'tujuh belas',
    month: 'Desember',
    year: 'dua ribu dua puluh enam',
  })
})

test('waktu ruang = jam dibuka sampai durasi, maksimal tenggat', () => {
  const a = {
    opens_at: '2026-12-17T01:00:00Z',
    due_at: '2026-12-17T16:59:00Z',
    duration_minutes: 90,
  }
  assert.equal(roomTime(a), '08.00 – 09.30')
  assert.equal(roomTime({ ...a, due_at: '2026-12-17T02:00:00Z' }), '08.00 – 09.00')
})

test('kehadiran dari status pengerjaan', () => {
  const result = attendance([
    { id: 1, status: 'submitted' },
    { id: 2, status: 'in_progress' },
    { id: 3, status: 'absent' },
  ])
  assert.equal(result.total, 3)
  assert.equal(result.present, 2)
  assert.deepEqual(
    result.absent.map((s) => s.id),
    [3],
  )
})

test('pengawas: bawaan jadwal, diganti, atau ditulis tangan', () => {
  const room = { proctors: [{ id: 1, full_name: 'Bu A', nip: '' }] }
  const teachers = [{ id: 2, full_name: 'Pak B', nip: '99' }]
  assert.deepEqual(proctorSlots(room, undefined, teachers), [room.proctors[0]])
  assert.deepEqual(proctorSlots(room, [2], teachers), [teachers[0]])
  assert.deepEqual(proctorSlots(room, [MANUAL], teachers), [null])
  assert.deepEqual(proctorSlots({ proctors: [] }, undefined, teachers), [null])
  assert.equal(proctorsChanged(room, undefined), false)
  assert.equal(proctorsChanged(room, [1]), false)
  assert.equal(proctorsChanged(room, [2]), true)
  assert.equal(proctorsChanged(room, [1, 2]), true)
})

test('daftar panjang dibagi dua kolom', () => {
  const items = Array.from({ length: 30 }, (_, i) => i)
  const [left, right] = splitColumns(items)
  assert.equal(left.length, 15)
  assert.equal(right.length, 15)
  assert.equal(splitColumns(items.slice(0, 10))[1].length, 0)
})
