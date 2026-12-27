import assert from 'node:assert/strict'
import { test } from 'node:test'
import {
  essayAnswerClass,
  formatPercent,
  hasMath,
  insertSnippet,
  remedialWaiting,
  resultDisplay,
  resultsFilename,
  studentAssessmentStatus,
} from './assessments.js'

const result = (status, extra = {}) => ({
  status,
  passing_score: 75,
  final_score: null,
  best_score: null,
  remedial_used: 0,
  remedial_left: 0,
  passed_by_remedial: false,
  ...extra,
})

test('tampilan hasil akhir per status', () => {
  assert.equal(resultDisplay(null), null)
  assert.equal(resultDisplay(result('none')), null)
  assert.equal(resultDisplay(result('pending')).label, 'Menunggu penilaian guru')
  assert.equal(resultDisplay(result('passed')).label, 'Tuntas')
  const byRemedial = resultDisplay(result('passed', { passed_by_remedial: true, best_score: 90 }))
  assert.equal(byRemedial.label, 'Tuntas (remedial)')
  assert.match(byRemedial.message, /dicatat sesuai KKM \(75\)/)
  const remedial = resultDisplay(result('remedial', { remedial_left: 2 }))
  assert.equal(remedial.color, 'amber')
  assert.match(remedial.message, /Sisa kesempatan remedial: 2 kali/)
  assert.match(resultDisplay(result('failed', { remedial_used: 1 })).message, /sudah habis/)
  assert.equal(resultDisplay(result('graded')).label, 'Sudah dinilai')
})

test('status di kartu siswa memakai hasil akhir', () => {
  const base = { is_past_due: false, max_score: 10 }
  assert.equal(studentAssessmentStatus({ ...base, my_attempt: null }).label, 'Belum dikerjakan')
  assert.equal(
    studentAssessmentStatus({ ...base, my_attempt: { status: 'in_progress', number: 2 } }).label,
    'Sedang remedial',
  )
  const remedial = studentAssessmentStatus({
    ...base,
    my_attempt: { status: 'graded', score: 5 },
    my_result: result('remedial', { final_score: 50, remedial_left: 1 }),
  })
  assert.deepEqual(remedial, { label: 'Remedial · 50', color: 'amber' })
  const noKkm = studentAssessmentStatus({
    ...base,
    my_attempt: { status: 'graded', score: 8 },
    my_result: result('graded', { final_score: 80 }),
  })
  assert.equal(noKkm.label, 'Nilai 8/10')
  assert.equal(formatPercent(87.5), '87,5')
})

test('resultsFilename membuang karakter terlarang nama file', () => {
  assert.equal(
    resultsFilename({ title: 'Kuis 1: HTML/CSS?', classroom_name: 'XI RPL 1' }, 'xlsx'),
    'Nilai Asesmen Kuis 1 HTMLCSS - XI RPL 1.xlsx',
  )
})

test('jawaban esai berhuruf Arab diberi huruf lebih besar', () => {
  assert.equal(
    essayAnswerClass('ذَهَبَ أَحْمَدُ إِلَى الْمَدْرَسَةِ'),
    'text-[1.3em] leading-loose',
  )
  assert.equal(essayAnswerClass('Ahmad pergi ke sekolah'), '')
  assert.equal(essayAnswerClass(''), '')
  assert.equal(essayAnswerClass(undefined), '')
})

test('hasMath mengenali rumus di jawaban esai', () => {
  assert.equal(hasMath('Hasilnya $x^2 + 1$.'), true)
  assert.equal(hasMath('$$\frac{1}{2}$$'), true)
  assert.equal(hasMath('Harga $5 dan $10'), false)
  assert.equal(hasMath('Tanpa rumus'), false)
  assert.equal(hasMath(''), false)
})

test('insertSnippet menyisipkan rumus di posisi kursor dengan spasi pemisah', () => {
  assert.deepEqual(insertSnippet('', 0, 0, '$x$'), { text: '$x$', caret: 3 })
  assert.deepEqual(insertSnippet('Jadi=', 5, 5, '$x$'), { text: 'Jadi= $x$', caret: 9 })
  assert.deepEqual(insertSnippet('a b', 1, 1, '$x$'), { text: 'a $x$ b', caret: 5 })
  assert.deepEqual(insertSnippet('a XX b', 2, 4, '$y$'), { text: 'a $y$ b', caret: 5 })
})

test('remedialWaiting: remedial berjadwal belum dibuka', () => {
  const now = Date.parse('2026-12-20T08:00:00+07:00')
  const later = result('remedial', {
    remedial_left: 1,
    remedial_opens_at: '2026-12-26T07:00:00+07:00',
  })
  assert.equal(remedialWaiting(later, now), true)
  assert.equal(remedialWaiting(later, Date.parse('2026-12-26T07:00:00+07:00')), false)
  assert.equal(remedialWaiting(result('remedial', { remedial_opens_at: null }), now), false)
  assert.equal(
    remedialWaiting(result('failed', { remedial_opens_at: later.remedial_opens_at }), now),
    false,
  )
  // resultDisplay memakai jam sekarang: jadwalnya harus selalu di masa depan.
  const future = { ...later, remedial_opens_at: '2999-01-01T07:00:00+07:00' }
  assert.match(resultDisplay(future).title, /jadwal/)
})
