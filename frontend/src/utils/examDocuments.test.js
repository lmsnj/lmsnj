import assert from 'node:assert/strict'
import { test } from 'node:test'
import {
  MANUAL,
  addMinutes,
  allocateLabs,
  classSheets,
  closedRooms,
  followupRecap,
  followupRows,
  makeupSession,
  roomsBySubject,
  withoutExcluded,
  parseLabs,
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

const people = (n, prefix) =>
  Array.from({ length: n }, (_, i) => ({
    id: `${prefix}${i}`,
    full_name: `${prefix} ${String(i).padStart(2, '0')}`,
  }))
const kelas = (id, name, n) => ({ classroom: { id, name }, students: people(n, name) })
const LABS = parseLabs('Lab RPL=15, Lab DKV=20, Lab TKJ 15')
const summary = (result) =>
  Object.fromEntries(
    result.map((lab) => [
      lab.name,
      [lab.entries.map((e) => `${e.classroom.name}:${e.students.length}`).join(' '), lab.over],
    ]),
  )

test('daftar lab & kapasitas dari teks', () => {
  assert.deepEqual(LABS, [
    { name: 'Lab RPL', capacity: 15 },
    { name: 'Lab DKV', capacity: 20 },
    { name: 'Lab TKJ', capacity: 15 },
  ])
  assert.deepEqual(parseLabs('Lab A; tanpa angka'), [])
  assert.deepEqual(parseLabs('lab rpl 15 Komputer ,lab dkv : 20 komputer , lab tk (15)'), [
    { name: 'lab rpl', capacity: 15 },
    { name: 'lab dkv', capacity: 20 },
    { name: 'lab tk', capacity: 15 },
  ])
})

test('pembagian lab putra per sesi: kelas ke lab jurusannya, sisa dipecah, kelebihan = laptop', () => {
  // Sesi 1: 52 siswa, 50 komputer.
  const s1 = allocateLabs(
    [kelas(1, 'X DKV 1', 11), kelas(2, 'X RPL 1', 16), kelas(3, 'X TKJ 1', 25)],
    LABS,
  )
  assert.deepEqual(summary(s1), {
    'Lab RPL': ['X RPL 1:16', 1],
    'Lab DKV': ['X DKV 1:11 X TKJ 1:9', 0],
    'Lab TKJ': ['X TKJ 1:16', 1],
  })
  // Sesi 2: XI TKJ 1 (34) dipecah ke Lab TKJ, Lab RPL, dan sisa tempat Lab DKV.
  const s2 = allocateLabs([kelas(7, 'XI DKV 1', 18), kelas(8, 'XI TKJ 1', 34)], LABS)
  assert.deepEqual(summary(s2), {
    'Lab RPL': ['XI TKJ 1:15', 0],
    'Lab DKV': ['XI DKV 1:18 XI TKJ 1:2', 0],
    'Lab TKJ': ['XI TKJ 1:17', 2],
  })
  // Sesi 3: 49 siswa, kelas TPTL tanpa lab jurusan masuk utuh ke lab yang paling pas.
  const s3 = allocateLabs(
    [kelas(4, 'X TPTL', 11), kelas(5, 'XI RPL 1', 24), kelas(6, 'XI TPTL', 14)],
    LABS,
  )
  assert.deepEqual(summary(s3), {
    'Lab RPL': ['XI RPL 1:15', 0],
    'Lab DKV': ['X TPTL:11 XI RPL 1:9', 0],
    'Lab TKJ': ['XI TPTL:14', 0],
  })
  // Semua siswa tetap terbagi tepat sekali.
  const ids = s1.flatMap((lab) => lab.entries.flatMap((e) => e.students.map((s) => s.id)))
  assert.equal(new Set(ids).size, 52)
})

test('nama lab singkat tetap dikenali sebagai lab jurusannya ("lab tk" = TKJ)', () => {
  const labs = parseLabs('lab rpl 15, lab dkv 20, lab tk 15')
  const result = allocateLabs([kelas(1, 'XI TKJ 1', 10)], labs)
  assert.equal(result[2].entries[0].students.length, 10)
})

test('tempat dikelompokkan tanpa membedakan huruf besar/kecil', () => {
  const room = (id, name) => ({ classroom: { id, name }, students: [{ id }], assessment: {} })
  const groups = labGroups(
    { rooms: [room(1, 'X DKV 1'), room(2, 'X TKJ 1')] },
    { 1: 'Lab Putra', 2: 'lab  putra ' },
  )
  assert.deepEqual(
    groups.map((g) => [g.key, g.lab, g.classes.length]),
    [['lab putra', 'Lab Putra', 2]],
  )
})

// --- Susulan & remedial ---
const student = (id, full_name, status = 'absent') => ({ id, full_name, status })
const followupRoom = (id, subject, students, classroom = { id: 1, name: 'X RPL 1' }) => ({
  assessment: { id, due_at: '2026-12-20T05:00:00Z', duration_minutes: 90 },
  classroom,
  subject: { id, name: subject },
  students,
})

test('susulan: jam diketik panitia, tenggat yang sudah lewat diperingatkan', () => {
  const session = makeupSession(
    { number: null, time: '', rooms: [followupRoom(1, 'MTK', [student(1, 'Ani')])] },
    { date: '2026-12-28', start: '08:00', end: addMinutes('08:00', 90) },
    new Date('2026-12-28T00:59:00Z'),
  )
  assert.equal(session.rooms[0].assessment.started, false)
  assert.equal(session.time, '08.00')
  assert.equal(sessionTime(session), '08.00 – 09.30')
  assert.equal(closedRooms(session).length, 1)
  session.rooms[0].assessment.real_due_at = '2026-12-28T05:00:00Z'
  assert.equal(closedRooms(session).length, 0)
  assert.equal(addMinutes('23:30', 90), '23:59')
})

test('susulan/remedial: satu baris per siswa walau beberapa mapel, rekap tetap per mapel', () => {
  const rooms = [
    followupRoom(1, 'MTK', [student(2, 'Budi', 'submitted'), student(3, 'Cici')]),
    followupRoom(2, 'PKN', [student(1, 'Ani', 'submitted'), student(2, 'Budi')]),
  ]
  const [entry] = sessionClasses({ rooms })
  assert.deepEqual(
    entry.students.map((s) => s.full_name),
    ['Ani', 'Budi', 'Cici'],
  )
  const sheet = { rooms, entries: [entry] }
  assert.deepEqual(
    followupRows(sheet).map((r) => [r.full_name, r.status, r.subjects, r.missed]),
    [
      ['Ani', 'submitted', ['PKN'], []],
      ['Budi', 'submitted', ['MTK', 'PKN'], ['PKN']],
      ['Cici', 'absent', ['MTK'], ['MTK']],
    ],
  )
  assert.deepEqual(
    followupRecap(sheet).map((r) => [r.subjects, r.counts.total, r.counts.present]),
    [
      ['MTK', 2, 1],
      ['PKN', 2, 1],
    ],
  )
  // Kelas dipecah ke beberapa lab: rekap hanya menghitung siswa di lembar itu.
  const part = { rooms, entries: [{ ...entry, students: [entry.students[0]] }] }
  assert.deepEqual(
    followupRecap(part).map((r) => r.subjects),
    ['PKN'],
  )
})

test('peserta yang tidak dicentang tidak dicetak; ruang & sesi kosong hilang', () => {
  const sessions = [
    {
      rooms: [
        followupRoom(1, 'PKN', [student(1, 'Ani')]),
        followupRoom(2, 'MTK', [student(1, 'Ani')]),
      ],
    },
  ]
  assert.deepEqual(
    roomsBySubject(sessions).map((g) => [g.subject.name, g.keys]),
    [
      ['MTK', ['2-1']],
      ['PKN', ['1-1']],
    ],
  )
  assert.deepEqual(
    withoutExcluded(sessions, ['1-1'])[0].rooms.map((r) => r.subject.name),
    ['MTK'],
  )
  assert.deepEqual(withoutExcluded(sessions, ['1-1', '2-1']), [])
})

test('classSheets: satu lembar per kelas berisi semua mapelnya, siswa tidak ganda', () => {
  const room = (classId, name, subject, ids) => ({
    classroom: { id: classId, name },
    subject: { name: subject },
    assessment: { id: `${classId}${subject}` },
    students: ids.map((id) => ({ id, full_name: `Siswa ${id}`, status: 'absent' })),
  })
  const sheets = classSheets({
    rooms: [
      room(2, 'X RPL 10', 'Matematika', [7]),
      room(1, 'X RPL 2', 'Matematika', [1, 2]),
      room(1, 'X RPL 2', 'Bahasa', [2, 3]),
      room(3, 'X TKJ 1', 'Bahasa', []),
    ],
  })
  assert.deepEqual(
    sheets.map((s) => [s.classroom.name, s.rooms.length, s.entries[0].total]),
    [
      ['X RPL 2', 2, 3],
      ['X RPL 10', 1, 1],
    ],
  )
  assert.deepEqual(followupRows(sheets[0])[1].subjects, ['Matematika', 'Bahasa'])
})
