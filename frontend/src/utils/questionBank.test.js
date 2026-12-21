import assert from 'node:assert/strict'
import { test } from 'node:test'
import {
  bankPrintUrl,
  choiceLetter,
  filterPackages,
  filterQuestions,
  isCorrectChoice,
  packageTotals,
  percentOf,
  sortQuestions,
  topDistractor,
} from './questionBank.js'

const pkg = (id, extra = {}) => ({
  id,
  title: 'SAS Informatika',
  subject: { id: 1, name: 'Informatika' },
  teachers: ['Mahfud'],
  classrooms: [{ id: 1, name: 'X RPL 1', grade: 'X' }],
  grades: ['X'],
  question_count: 25,
  respondents: 30,
  difficulty: { easy: 10, medium: 10, hard: 5, unanalyzed: 0 },
  ...extra,
})

test('filterPackages menyaring kata, tingkat, mapel, dan status', () => {
  const packages = [
    pkg(1),
    pkg(2, {
      title: 'SAS KIK',
      subject: { id: 2, name: 'KIK' },
      teachers: ['Hernawati'],
      classrooms: [{ id: 2, name: 'XI TKJ 1', grade: 'XI' }],
      grades: ['XI'],
      respondents: 0,
      difficulty: { easy: 0, medium: 0, hard: 0, unanalyzed: 25 },
    }),
  ]
  const base = { search: '', grades: [], subject: '', status: '' }
  assert.deepEqual(
    filterPackages(packages, base).map((p) => p.id),
    [1, 2],
  )
  assert.deepEqual(
    filterPackages(packages, { ...base, search: 'herna' }).map((p) => p.id),
    [2],
  )
  assert.deepEqual(
    filterPackages(packages, { ...base, search: 'rpl' }).map((p) => p.id),
    [1],
  )
  assert.deepEqual(
    filterPackages(packages, { ...base, grades: ['XI'] }).map((p) => p.id),
    [2],
  )
  assert.deepEqual(
    filterPackages(packages, { ...base, subject: 'KIK' }).map((p) => p.id),
    [2],
  )
  assert.deepEqual(
    filterPackages(packages, { ...base, status: 'hard' }).map((p) => p.id),
    [1],
  )
  assert.deepEqual(
    filterPackages(packages, { ...base, status: 'unanalyzed' }).map((p) => p.id),
    [2],
  )
  assert.deepEqual(
    filterPackages(packages, { ...base, status: 'analyzed' }).map((p) => p.id),
    [1],
  )
})

test('packageTotals menjumlahkan soal per tingkat', () => {
  assert.deepEqual(packageTotals([pkg(1), pkg(2)]), {
    packages: 2,
    questions: 50,
    hard: 10,
    medium: 20,
    easy: 20,
  })
})

const q = (number, p, level, extra = {}) => ({
  number,
  kind: 'choice',
  correct_choice: 0,
  correct_choices: [],
  analysis: { p, level, low_discrimination: false, choice_counts: null },
  ...extra,
})

test('filterQuestions dan sortQuestions', () => {
  const questions = [
    q(1, 80, 'easy'),
    q(2, 20, 'hard'),
    q(3, null, null),
    q(4, 50, 'medium', { analysis: { p: 50, level: 'medium', verdict: 'replace' } }),
    q(5, 60, 'medium', { analysis: { p: 60, level: 'medium', verdict: 'revise' } }),
  ]
  assert.deepEqual(
    filterQuestions(questions, 'hard').map((x) => x.number),
    [2],
  )
  assert.deepEqual(
    filterQuestions(questions, 'review').map((x) => x.number),
    [4, 5],
  )
  assert.deepEqual(
    filterQuestions(questions, 'replace').map((x) => x.number),
    [4],
  )
  assert.equal(filterQuestions(questions, 'all').length, 5)
  assert.deepEqual(
    sortQuestions(questions, 'hardest').map((x) => x.number),
    [2, 4, 5, 1, 3],
  )
  assert.deepEqual(
    sortQuestions(questions, 'number').map((x) => x.number),
    [1, 2, 3, 4, 5],
  )
})

test('kunci, pengecoh terbanyak, persentase, huruf', () => {
  const pg = q(1, 25, 'hard', {
    analysis: { p: 25, level: 'hard', choice_counts: [3, 1, 7, 0] },
  })
  assert.equal(isCorrectChoice(pg, 0), true)
  assert.equal(isCorrectChoice(pg, 2), false)
  assert.deepEqual(topDistractor(pg), { index: 2, count: 7 })
  const multi = { kind: 'multiple', correct_choices: [0, 2], analysis: { choice_counts: null } }
  assert.equal(isCorrectChoice(multi, 2), true)
  assert.equal(topDistractor(multi), null)
  const allCorrect = q(2, 100, 'easy', { analysis: { choice_counts: [5, 0, 0] } })
  assert.equal(topDistractor(allCorrect), null)
  assert.equal(percentOf(7, 12), 58)
  assert.equal(percentOf(1, 0), 0)
  assert.equal(choiceLetter(4), 'E')
})

test('bankPrintUrl', () => {
  assert.equal(bankPrintUrl(5), '/cetak/bank-soal/5')
  assert.equal(
    bankPrintUrl(5, { view: 'hard', sort: 'hardest', showKey: false }),
    '/cetak/bank-soal/5?tampil=hard&urut=hardest&kunci=0',
  )
})
