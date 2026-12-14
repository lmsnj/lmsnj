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
  recapPrintUrl,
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
  const empty = { search: '', grade: '', subject: '', status: '' }
  assert.equal(filterCollection(collection, { ...empty, grade: 'XI' }).length, 2)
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
  const filters = { search: '', grade: '', subject: '', status: 'absent' }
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

test('teks WhatsApp rekap soal guru', () => {
  const text = collectionShareText(groupByTeacher(collection), info)
  assert.match(text, /^\*REKAP PENGUMPULAN SOAL SAS\*\nSMKS · TA 2026\/2027\nPer 14 Desember 2026/)
  assert.match(text, /✅ Sudah lengkap: 1 guru\n⏳ Belum lengkap: 1 guru/)
  assert.match(text, /1\. Budi — IPA XI TKJ 1 \(belum membuat asesmen\)/)
  assert.match(text, /\*Guru yang SUDAH lengkap:\*\n1\. Siti/)
})

test('teks WhatsApp peserta ujian per kelas', () => {
  const text = participationShareText(participation, absentByStudent(participation), info)
  assert.match(text, /✅ Sudah ikut: 4 dari 8 \(50%\)/)
  assert.match(text, /❌ Belum ikut: 2 siswa/)
  assert.match(text, /\*X RPL 1\*\n1\. Ani — Matematika, IPA\n2\. Bayu — IPA/)
  assert.equal(whatsAppUrl('a b'), 'https://wa.me/?text=a%20b')
})

test('alamat cetak membawa penyaring', () => {
  assert.equal(
    recapPrintUrl('soal', { q: 'SAS' }, { search: '', grade: 'X', subject: '', status: 'pending' }),
    '/cetak/rekap-ujian?jenis=soal&q=SAS&grade=X&status=pending',
  )
})
