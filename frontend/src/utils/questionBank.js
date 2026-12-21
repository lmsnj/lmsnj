// Fungsi murni Bank Soal panitia (apps/assessments/question_bank.py). Ada test-nya di questionBank.test.js.

// Tingkat kesukaran butir soal (nilai `level` dari server).
export const LEVELS = {
  hard: { label: 'Sulit', color: 'red', bar: 'bg-red-500' },
  medium: { label: 'Sedang', color: 'amber', bar: 'bg-amber-400' },
  easy: { label: 'Mudah', color: 'green', bar: 'bg-brand-500' },
}

// Rekomendasi per soal (apps/assessments/item_analysis.py VERDICT_LABELS).
export const VERDICTS = {
  keep: { label: 'Pakai lagi', color: 'green' },
  revise: { label: 'Perbaiki', color: 'amber' },
  replace: { label: 'Ganti / cek kunci', color: 'red' },
}

// Pilihan penyaring daftar paket (dikirim sebagai `statuses` ke ExamRecapFilters).
export const PACKAGE_STATUSES = [
  { value: '', label: 'Semua paket' },
  { value: 'hard', label: 'Ada soal sulit' },
  { value: 'analyzed', label: 'Sudah dikerjakan siswa' },
  { value: 'unanalyzed', label: 'Belum dikerjakan siswa' },
]

// Tampilan soal di rincian paket.
export const QUESTION_VIEWS = [
  { value: 'all', label: 'Semua soal' },
  { value: 'hard', label: 'Sulit' },
  { value: 'medium', label: 'Sedang' },
  { value: 'easy', label: 'Mudah' },
  { value: 'review', label: 'Perlu diperbaiki / diganti' },
  { value: 'replace', label: 'Ganti / cek kunci' },
]

const LETTERS = 'ABCDEFGHIJ'
export const choiceLetter = (index) => LETTERS[index] ?? String(index + 1)

const text = (value) => (value || '').toLowerCase()

/** Saring paket: kata (judul/mapel/guru/kelas), tingkat (salah satu kelas paket), mapel, status. */
export function filterPackages(packages, filters) {
  const term = text(filters.search).trim()
  return packages.filter((p) => {
    const matchesTerm =
      !term ||
      [p.title, p.subject.name, ...p.teachers, ...p.classrooms.map((c) => c.name)].some((value) =>
        text(value).includes(term),
      )
    const matchesGrade = !filters.grades?.length || p.grades.some((g) => filters.grades.includes(g))
    const matchesSubject = !filters.subject || p.subject.name === filters.subject
    const matchesStatus =
      !filters.status ||
      (filters.status === 'hard' && p.difficulty.hard > 0) ||
      (filters.status === 'analyzed' && p.respondents > 0) ||
      (filters.status === 'unanalyzed' && p.respondents === 0)
    return matchesTerm && matchesGrade && matchesSubject && matchesStatus
  })
}

/** Jumlah semua paket: soal, soal sulit/sedang/mudah. */
export function packageTotals(packages) {
  const totals = { packages: packages.length, questions: 0, hard: 0, medium: 0, easy: 0 }
  for (const p of packages) {
    totals.questions += p.question_count
    totals.hard += p.difficulty.hard
    totals.medium += p.difficulty.medium
    totals.easy += p.difficulty.easy
  }
  return totals
}

/** Soal yang tampil: `view` = all | hard | medium | easy | review (perbaiki/ganti) | replace. */
export function filterQuestions(questions, view) {
  if (!view || view === 'all') return questions
  if (view === 'review') {
    return questions.filter((q) => ['revise', 'replace'].includes(q.analysis.verdict))
  }
  if (view === 'replace') return questions.filter((q) => q.analysis.verdict === 'replace')
  return questions.filter((q) => q.analysis.level === view)
}

/** Urutan: `number` (nomor soal) atau `hardest` (kesukaran terkecil dulu; belum dianalisis di akhir). */
export function sortQuestions(questions, sort) {
  if (sort !== 'hardest') return questions
  return [...questions].sort((a, b) => {
    const pa = a.analysis.p ?? Infinity
    const pb = b.analysis.p ?? Infinity
    return pa - pb || a.number - b.number
  })
}

/** Pilihan ke-i benar? (PG: correct_choice, PG kompleks: correct_choices). */
export function isCorrectChoice(question, index) {
  if (question.kind === 'choice') return question.correct_choice === index
  if (question.kind === 'multiple') return question.correct_choices.includes(index)
  return false
}

/** Persentase bulat (0 jika total 0). */
export const percentOf = (count, total) => (total ? Math.round((count / total) * 100) : 0)

/**
 * Pengecoh yang paling sering dipilih (bahan pembahasan): {index, count} pilihan SALAH dengan pemilih
 * terbanyak, atau null jika tidak ada sebaran / tidak ada yang memilih pilihan salah.
 */
export function topDistractor(question) {
  const counts = question.analysis.choice_counts
  if (!counts) return null
  let best = null
  counts.forEach((count, index) => {
    if (!isCorrectChoice(question, index) && count > 0 && (!best || count > best.count)) {
      best = { index, count }
    }
  })
  return best
}

/** Alamat halaman cetak paket (soal + kunci + analisis), mis. hanya soal sulit untuk dibahas. */
export function bankPrintUrl(id, { view = 'all', sort = 'number', showKey = true } = {}) {
  const params = new URLSearchParams()
  if (view !== 'all') params.set('tampil', view)
  if (sort !== 'number') params.set('urut', sort)
  if (!showKey) params.set('kunci', '0')
  const query = params.toString()
  return `/cetak/bank-soal/${id}${query ? `?${query}` : ''}`
}
