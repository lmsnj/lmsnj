import assert from 'node:assert/strict'
import { test } from 'node:test'
import {
  MANUAL,
  attendance,
  dateParts,
  dayClasses,
  labGroups,
  labSuggestions,
  majorOf,
  proctorSlots,
  proctorsChanged,
  roomTime,
  sessionClasses,
  sessionTime,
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

test('daftar lab per sesi: kelas unik tanpa mapel, waktu sesi gabungan', () => {
  const room = (id, name, opens, minutes) => ({
    classroom: { id, name },
    students: [{ id }],
    assessment: { opens_at: opens, due_at: '2026-12-17T16:59:00Z', duration_minutes: minutes },
  })
  const session = {
    rooms: [
      room(2, 'X TKJ 1', '2026-12-17T01:00:00Z', 90),
      room(1, 'X DKV 1', '2026-12-17T01:00:00Z', 60),
      room(1, 'X DKV 1', '2026-12-17T01:00:00Z', 60),
    ],
  }
  assert.deepEqual(
    sessionClasses(session).map((c) => c.classroom.name),
    ['X DKV 1', 'X TKJ 1'],
  )
  assert.equal(sessionTime(session), '08.00 – 09.30')
})

test('daftar per sesi dipisah per lab; kelas tanpa lab terakhir', () => {
  const room = (id, name) => ({ classroom: { id, name }, students: [{ id }], assessment: {} })
  const session = {
    rooms: [room(1, 'X DKV 1'), room(2, 'X DKV 2'), room(3, 'X TKJ 1'), room(4, 'X DPB')],
  }
  const groups = labGroups(session, { 1: 'Lab Putra', 2: ' Lab Putri ', 3: 'Lab Putra' })
  assert.deepEqual(
    groups.map((g) => [g.lab, g.classes.map((c) => c.classroom.name)]),
    [
      ['Lab Putra', ['X DKV 1', 'X TKJ 1']],
      ['Lab Putri', ['X DKV 2']],
      ['', ['X DPB']],
    ],
  )
  assert.deepEqual(
    dayClasses([session, { rooms: [room(1, 'X DKV 1')] }]).map((c) => c.name),
    ['X DKV 1', 'X DKV 2', 'X DPB', 'X TKJ 1'],
  )
})

test('jurusan dari nama kelas & saran nama lab', () => {
  assert.equal(majorOf('XI TKJ 1'), 'TKJ')
  assert.equal(majorOf('X APHPi'), 'APHPi')
  assert.deepEqual(
    labSuggestions([{ name: 'X RPL 1' }, { name: 'XI RPL 2' }, { name: 'X DKV 1' }], {
      9: 'Lab Atas ',
    }),
    ['Lab RPL', 'Lab DKV', 'Lab Putra', 'Lab Putri', 'Lab Atas'],
  )
})
