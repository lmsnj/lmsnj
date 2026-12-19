import assert from 'node:assert/strict'
import { test } from 'node:test'
import {
  absentByStudent,
  absentCsvRows,
  collectionCsvRows,
  collectionShareText,
  filterCollection,
  filterParticipation,
  filterTeachers,
  groupByTeacher,
  participationShareText,
  participationTotals,
  pendingSubjects,
  recapPrintUrl,
  remedialByClass,
  remedialPrintUrl,
  remedialScheduleText,
  whatsAppUrl,
} from './examRecap.js'

const siti = { id: 1, full_name: 'Siti', nip: '123' }
const budi = { id: 2, full_name: 'Budi', nip: '' }
const xRpl = { id: 10, name: 'X RPL 1', grade: 'X' }
const xiTkj = { id: 11, name: 'XI TKJ 1', grade: 'XI' }
const mtk = { id: 20, name: 'Matematika' }
const ipa = { id: 21, name: 'IPA' }

const collection = [
  {
    teacher: siti,
    subject: mtk,
    classroom: xRpl,
    status: 'ready',
    assessments: [{ title: 'SAS', question_count: 40 }],
  },
  { teacher: siti, subject: mtk, classroom: xiTkj, status: 'ready', assessments: [] },
  { teacher: budi, subject: ipa, classroom: xRpl, status: 'ready', assessments: [] },
  { teacher: budi, subject: ipa, classroom: xiTkj, status: 'missing', assessments: [] },
]

test('kelompok per guru: sudah / sebagian / belum', () => {
  const teachers = groupByTeacher(collection)
  assert.deepEqual(
    teachers.map((t) => [t.teacher.full_name, t.done, t.total, t.state]),
    [
      ['Siti', 2, 2, 'done'],
      ['Budi', 1, 2, 'partial'],
    ],
  )
  assert.equal(groupByTeacher([{ ...collection[3] }])[0].state, 'none')
  assert.deepEqual(
    filterTeachers(teachers, 'pending').map((t) => t.teacher.full_name),
    ['Budi'],
  )
  assert.equal(filterTeachers(teachers, '').length, 2)
})

test('saring pengampu per tingkat & kata', () => {
  const empty = { search: '', grades: [], subject: '', status: '' }
  assert.equal(filterCollection(collection, { ...empty, grades: ['XI'] }).length, 2)
  assert.equal(filterCollection(collection, { ...empty, grades: ['X', 'XI'] }).length, 4)
  assert.equal(filterCollection(collection, { ...empty, search: 'budi' }).length, 2)
  assert.equal(filterCollection(collection, { ...empty, subject: 'IPA' }).length, 2)
})

test('CSV rekap soal satu baris per kelas-mapel', () => {
  const rows = collectionCsvRows(groupByTeacher(collection))
  assert.equal(rows.length, 4)
  assert.deepEqual(rows[0], [
    1,
    'Siti',
    '123',
    'Matematika',
    'X RPL 1',
    'Soal lengkap',
    'SAS (40 soal)',
  ])
  assert.equal(rows[3][5], 'Belum membuat asesmen')
})

const ani = { id: 100, full_name: 'Ani', nis: '1' }
const bayu = { id: 101, full_name: 'Bayu', nis: '2' }
const participation = [
  {
    id: 1,
    title: 'SAS MTK',
    subject: mtk,
    classroom: xRpl,
    student_count: 3,
    submitted: 1,
    in_progress: [bayu],
    absent: [ani],
  },
  {
    id: 2,
    title: 'SAS IPA',
    subject: ipa,
    classroom: xRpl,
    student_count: 3,
    submitted: 1,
    in_progress: [],
    absent: [ani, bayu],
  },
  {
    id: 3,
    title: 'SAS IPA',
    subject: ipa,
    classroom: xiTkj,
    student_count: 2,
    submitted: 2,
    in_progress: [],
    absent: [],
  },
]

test('jumlah keseluruhan peserta', () => {
  assert.deepEqual(participationTotals(participation), {
    seats: 8,
    submitted: 4,
    inProgress: 1,
    absent: 3,
  })
})

test('saring asesmen yang ada siswa belum ikut', () => {
  const filters = { search: '', grades: [], subject: '', status: 'absent' }
  assert.deepEqual(
    filterParticipation(participation, filters).map((r) => r.id),
    [1, 2],
  )
})

test('daftar per siswa untuk ujian susulan', () => {
  const students = absentByStudent(participation)
  assert.deepEqual(
    students.map((s) => [s.student.full_name, s.missed.map((m) => m.title)]),
    [
      ['Ani', ['SAS MTK', 'SAS IPA']],
      ['Bayu', ['SAS IPA']],
    ],
  )
  assert.deepEqual(absentCsvRows(students)[2], [3, 'X RPL 1', '2', 'Bayu', 'IPA', 'SAS IPA'])
})

const info = { q: 'sas', year: '2026/2027', school: 'SMKS', now: new Date(2026, 11, 14, 10, 30) }

test('teks WhatsApp rekap soal guru ringkas per tingkat', () => {
  const text = collectionShareText(groupByTeacher(collection), info)
  assert.equal(
    text,
    [
      '*Rekap Pengumpulan Soal SAS*',
      'SMKS',
      '_Data sementara, 14 Desember 2026 pukul 10.30_',
      '',
      '*Soal Sudah Lengkap:*',
      '✅ Kelas X: 2 Mapel',
      '✅ Kelas XI: 1 Mapel',
      '✅ *Total: 3 Mapel*',
      '',
      '*Soal Belum Lengkap:*',
      '❌ Kelas X: 0 Mapel',
      '❌ Kelas XI: 1 Mapel',
      '❌ *Total: 1 Mapel*',
      '',
      '*Guru yang Belum Lengkap (1):*',
      '1. Budi — IPA',
    ].join('\n'),
  )
  const rows = [
    { subject: ipa, classroom: xRpl, status: 'missing' },
    { subject: mtk, classroom: xRpl, status: 'ready' },
    { subject: ipa, classroom: xiTkj, status: 'no_key' },
    { subject: mtk, classroom: xiTkj, status: 'empty' },
  ]
  assert.equal(pendingSubjects(rows), 'IPA, Matematika')
})

test('teks WhatsApp peserta ujian per tingkat (dihitung per siswa)', () => {
  const text = participationShareText(participation, absentByStudent(participation), info)
  assert.match(
    text,
    /\*Sudah Ikut Semua Ujian:\*\n✅ Kelas X: 1 Siswa\n✅ Kelas XI: 2 Siswa\n✅ \*Total: 3 Siswa\*/,
  )
  assert.match(
    text,
    /\*Belum Ikut Ujian:\*\n❌ Kelas X: 2 Siswa\n❌ Kelas XI: 0 Siswa\n❌ \*Total: 2 Siswa\*/,
  )
  assert.equal(whatsAppUrl('a b'), 'https://wa.me/?text=a%20b')
})

test('urutan tingkat romawi', () => {
  const rows = ['IX', 'VII', 'VIII'].map((grade, id) => ({
    id,
    classroom: { id, name: grade, grade },
    student_count: 1,
    absent: [],
  }))
  assert.match(
    participationShareText(rows, [], info),
    /Kelas VII: 1 Siswa\n✅ Kelas VIII: 1 Siswa\n✅ Kelas IX/,
  )
})

test('alamat cetak membawa penyaring', () => {
  assert.equal(
    recapPrintUrl(
      'soal',
      { q: 'SAS' },
      { search: '', grades: ['X', 'XI'], subject: '', status: 'pending' },
    ),
    '/cetak/rekap-ujian?jenis=soal&q=SAS&grades=X%2CXI&status=pending',
  )
})

test('remedialByClass: per kelas, hanya tingkat yang dicentang', () => {
  const row = (id, name, grade, classId) => ({
    student: { id, full_name: name },
    classroom: { id: classId, name: `${grade} RPL ${classId}`, grade },
    items: [],
  })
  const rows = [row(1, 'Ani', 'XI', 10), row(2, 'Budi', 'X', 2), row(3, 'Cici', 'X', 2)]
  const groups = remedialByClass(rows)
  assert.deepEqual(
    groups.map((g) => [g.classroom.name, g.students.length]),
    [
      ['X RPL 2', 2],
      ['XI RPL 10', 1],
    ],
  )
  assert.deepEqual(
    remedialByClass(rows, ['XI']).map((g) => g.classroom.name),
    ['XI RPL 10'],
  )
})

test('remedialScheduleText & remedialPrintUrl', () => {
  const text = remedialScheduleText({
    opens_at: '2026-12-26T07:30:00+07:00',
    due_at: '2026-12-26T13:30:00+07:00',
  })
  assert.match(text, /26 Desember 2026/)
  assert.match(text, /07[.:]30–13[.:]30/)
  assert.equal(remedialScheduleText(null), '')
  assert.equal(
    remedialPrintUrl({ q: 'SAS', year: '2026/2027' }, { grades: ['X', 'XI'] }),
    '/cetak/daftar-remedial?q=SAS&year=2026%2F2027&grades=X%2CXI',
  )
})
