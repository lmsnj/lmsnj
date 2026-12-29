import assert from 'node:assert/strict'
import * as rapor from './rapor.js'
import { test } from 'node:test'
import {
  isLocalHost,
  copySourceYears,
  copyYearText,
  classGroupMatches,
  incompleteRecipients,
  progressTone,
  remindSummaryText,
  compareCell,
  formatDiff,
  needsInternalWatermark,
  printVersion,
  recomputeSummaryText,
  verificationUrl,
  formatVerificationCode,
  changedGraduationRecords,
  numberGroups,
  fillGraduationRows,
  semesterPairs,
  pklCopySummaryText,
  pklPeriodText,
  formatReportScore,
  pageCss,
  footerCss,
  reportFooterText,
  noGroupsHint,
  mergedMajors,
  syncCountLines,
  issueHref,
  VALIDATION_RESULTS,
  attendanceSummaryText,
  REPORT_STATES,
  formatAverage,
  formatDay,
  parseScore,
  pullSummaryText,
  remedialItemText,
  historySummaryText,
  importSummaryText,
  predicateFor,
  predicateGaps,
  semesterNumbers,
  STUDENT_FIELD_COUNT,
  termLabel,
  weightsSummary,
  weightsValid,
  changedPromotionRecords,
  effectiveTarget,
  promotionCounts,
} from './rapor.js'

const PREDICATES = [
  { name: 'Sangat Baik', min_score: 80, max_score: 100 },
  { name: 'Baik', min_score: 50, max_score: 79 },
  { name: 'Perlu Bimbingan', min_score: 0, max_score: 49 },
]

test('predikat mengikuti rentang inklusif', () => {
  assert.equal(predicateFor(PREDICATES, 80).name, 'Sangat Baik')
  assert.equal(predicateFor(PREDICATES, 79).name, 'Baik')
  assert.equal(predicateFor(PREDICATES, '0').name, 'Perlu Bimbingan')
  assert.equal(predicateFor(PREDICATES, ''), null)
  assert.equal(predicateFor(PREDICATES, null), null)
})

test('celah rentang predikat terdeteksi', () => {
  assert.deepEqual(predicateGaps(PREDICATES), [])
  assert.deepEqual(predicateGaps(PREDICATES.slice(0, 2)), [[0, 49]])
  assert.deepEqual(predicateGaps([]), [[0, 100]])
})

test('bobot: kosong = manual, selain itu total harus 100', () => {
  assert.equal(weightsValid([]), true)
  assert.equal(weightsValid([{ label: 'SAS', weight: 60 }]), false)
  assert.equal(
    weightsValid([
      { label: 'Formatif', weight: 40 },
      { label: 'SAS', weight: '60' },
    ]),
    true,
  )
  assert.equal(weightsSummary([]), 'Manual')
  assert.equal(weightsSummary([{ label: 'SAS', weight: 100 }]), 'SAS 100%')
})

test('label semester & daftar semester ke-n', () => {
  assert.equal(termLabel({ academic_year: '2025/2026', semester: 2 }), '2025/2026 Genap')
  assert.deepEqual(semesterNumbers(['X', 'XI', 'XII']), [1, 2, 3, 4, 5, 6])
})

test('tanggal dokumen berformat Indonesia', () => {
  assert.equal(formatDay('2026-07-08'), '8 Juli 2026')
  assert.equal(formatDay('2009-05-12T00:00:00'), '12 Mei 2009')
  assert.equal(formatDay(null), '')
})

test('form buku induk memuat 24 kolom', () => {
  assert.equal(STUDENT_FIELD_COUNT, 24)
})

test('ringkasan impor', () => {
  assert.equal(
    importSummaryText({ created: 1, updated: 0, skipped: 2, errors: 7 }),
    '1 dibuat, 2 tidak berubah, 7 error',
  )
  assert.equal(
    importSummaryText({ created: 0, updated: 0, skipped: 0, errors: 0 }),
    'Tidak ada baris data.',
  )
})

test('isian nilai rapor', () => {
  assert.deepEqual(parseScore(''), { ok: true, score: null })
  assert.deepEqual(parseScore(' 85 '), { ok: true, score: 85 })
  assert.equal(parseScore('101').ok, false)
  assert.equal(parseScore('8,5').ok, false)
  assert.equal(formatAverage(83.5), '83,50')
  assert.equal(formatAverage(null), '')
  assert.equal(
    pullSummaryText({ updated: 2, curricula: 1, kept_overridden: 1, without_account: 0 }),
    '2 nilai diperbarui dari 1 mapel; 1 nilai ubahan guru dipertahankan.',
  )
})

test('tarik nilai tanpa rumus bobot dijelaskan, bukan dianggap berhasil', () => {
  assert.match(pullSummaryText({ updated: 0, curricula: 0 }), /rumus nilai .* masih kosong/)
})

test('ringkasan tarik presensi', () => {
  assert.equal(
    attendanceSummaryText({ updated: 3, kept_manual: 1, without_account: 2 }),
    'Ketidakhadiran 3 siswa dihitung dari presensi LMS; 1 isian wali kelas dipertahankan; 2 siswa belum terhubung ke akun LMS.',
  )
  assert.equal(REPORT_STATES.final.color, 'green')
})

test('tautan perbaikan validasi', () => {
  assert.equal(issueHref({ tab: 'nilai' }), '?tab=nilai')
  assert.equal(issueHref({ tab: 'buku-induk', student: 7 }), '/buku-induk?ubah=7')
  assert.equal(issueHref({ tab: 'buku-induk' }), '/buku-induk')
  assert.equal(
    issueHref({ tab: 'pengaturan', bagian: 'semester' }),
    '?tab=pengaturan&bagian=semester',
  )
  assert.equal(VALIDATION_RESULTS.blocked.label, 'Harus diperbaiki')
})

test('ringkasan Ambil dari LMS & jurusan yang digabung', () => {
  assert.deepEqual(syncCountLines({ programs: 2, class_groups: 0, students: 5 }), [
    '2 program keahlian baru',
    '5 siswa baru di buku induk',
  ])
  const majors = [
    { major: 'RPL', code: 'RPL' },
    { major: 'REKAYASA PERANGKAT LUNAK', code: 'RPL' },
    { major: 'TKJ', code: 'TKJ' },
  ]
  assert.deepEqual(mergedMajors(majors, {}), { RPL: ['RPL', 'REKAYASA PERANGKAT LUNAK'] })
  assert.deepEqual(mergedMajors(majors, { RPL: 'rpl2' }), {})
})

test('petunjuk semester tanpa rombel', () => {
  const terms = [
    { id: 1, academic_year: '2025/2026' },
    { id: 2, academic_year: '2026/2027' },
  ]
  const base = { term: 1, terms, class_groups: [], group_years: ['2026/2027'] }
  assert.match(noGroupsHint(base), /Rombel ada di 2026\/2027: pilih semester/)
  assert.match(noGroupsHint({ ...base, terms: [terms[0]] }), /tambahkan semesternya/)
  assert.equal(noGroupsHint({ ...base, term: 2 }), '')
  assert.equal(noGroupsHint({ ...base, class_groups: [{ id: 1 }] }), '')
  assert.match(noGroupsHint({ ...base, group_years: [] }), /Ambil dari LMS/)
})

test('cetak rapor: @page & format nilai', () => {
  assert.equal(
    pageCss({ paper_size: 'F4', margins: { top: 10, right: 12, bottom: 10, left: 20 } }),
    '@page { size: 215mm 330mm; margin: 10mm 12mm 10mm 20mm; }',
  )
  assert.match(pageCss(null), /210mm 297mm/)
  assert.equal(formatReportScore(88), '88')
  assert.equal(formatReportScore('85.50'), '85,5')
  assert.equal(formatReportScore(null), '-')
})

test('footer rapor: nama, semester, tahun pelajaran, halaman per siswa', () => {
  const data = { semester_number: 3, term: { semester: 1, academic_year: '2026/2027' } }
  assert.equal(
    reportFooterText(data, { full_name: 'Ani' }),
    'Ani  |  Semester 3 (Ganjil)  |  Tahun Pelajaran 2026/2027',
  )
  const css = footerCss([{ id: 7, text: 'A"b\\</style>' }], { margins: { bottom: 5 } })
  assert.match(css, /@page siswa-7 \{ margin-bottom: 10mm; counter-increment: halaman-7;/)
  assert.ok(css.includes('content: "A\\22 b\\5c \\3c /style>"'))
  assert.match(css, /"Halaman : " counter\(halaman-7\)/)
})

test('ringkasan impor rapor lama', () => {
  assert.equal(
    historySummaryText({ grades_created: 52, grades_kept: 1, descriptions: 51, records: 0 }),
    '52 nilai baru, 1 nilai lama dipertahankan, 51 kalimat bank deskripsi',
  )
  assert.equal(historySummaryText({ grades_created: 0 }), 'Tidak ada data yang diimpor.')
  assert.equal(historySummaryText(null), '')
})

test('daftar remedial', () => {
  assert.equal(
    pullSummaryText({
      updated: 2,
      curricula: 1,
      kept_overridden: 0,
      without_account: 0,
      remedial: 1,
    }),
    '2 nilai diperbarui dari 1 mapel; 1 nilai diganti hasil remedial.',
  )
  assert.equal(
    remedialItemText({
      first_score: 40,
      final_score: 75,
      passing_score: 75,
      remedial_used: 1,
      remedial_left: 0,
    }),
    '40 → 75 · KKM 75 · remedial 1x',
  )
  assert.equal(
    remedialItemText({
      first_score: 42.5,
      final_score: 42.5,
      passing_score: null,
      remedial_used: 0,
      remedial_left: 2,
    }),
    '42.5 · sisa 2',
  )
})

test('pklCopySummaryText merangkum hasil salin PKL', () => {
  assert.equal(
    pklCopySummaryText({ copied: 2, unchanged: 0, kept: 1, empty: 0 }),
    '2 nilai disalin, 1 dipertahankan (diisi dari sumber lain).',
  )
  assert.equal(
    pklCopySummaryText({ copied: 0, unchanged: 0, kept: 0, empty: 0 }),
    'Tidak ada yang disalin.',
  )
})

test('pklPeriodText menampilkan rentang tanggal PKL', () => {
  assert.match(pklPeriodText('2026-01-05', '2026-03-31'), /^5 Jan 2026 – 31 Mar 2026$/)
  assert.match(pklPeriodText('2026-01-05', null), /^5 Jan 2026$/)
  assert.equal(pklPeriodText(null, null), '')
})

test('changedGraduationRecords hanya mengirim isian yang berubah dan boleh dikirim', () => {
  const original = [
    { id: 1, status: '', certificate_number: '' },
    { id: 2, status: 'lulus', certificate_number: 'A' },
  ]
  const edited = [
    { id: 1, status: 'lulus', certificate_number: 'B' },
    { id: 2, status: 'lulus', certificate_number: 'A' },
  ]
  assert.deepEqual(changedGraduationRecords(original, edited), [
    { student: 1, status: 'lulus', certificate_number: 'B' },
  ])
  assert.deepEqual(changedGraduationRecords(original, edited, ['status']), [
    { student: 1, status: 'lulus' },
  ])
})

test('fillGraduationRows mengisi yang kosong saja kecuali diminta menimpa', () => {
  const rows = [
    { id: 1, status: '', graduation_date: '2028-05-01' },
    { id: 2, status: 'tidak_lulus', graduation_date: '' },
  ]
  const values = { status: 'lulus', graduation_date: '2028-05-04', issued_on: '' }
  assert.deepEqual(fillGraduationRows(rows, values), [
    { id: 1, status: 'lulus', graduation_date: '2028-05-01' },
    { id: 2, status: 'tidak_lulus', graduation_date: '2028-05-04' },
  ])
  assert.equal(fillGraduationRows(rows, values, false)[1].status, 'lulus')
})

test('semesterPairs mengelompokkan semester per tahun ajaran', () => {
  assert.deepEqual(semesterPairs(6), [
    [1, 2],
    [3, 4],
    [5, 6],
  ])
  assert.deepEqual(semesterPairs(3), [[1, 2], [3]])
})

test('numberGroups menomori mapel berlanjut antarkelompok', () => {
  const groups = numberGroups([
    { id: 1, subjects: [{ id: 'a' }, { id: 'b' }] },
    { id: 2, subjects: [{ id: 'c' }] },
  ])
  assert.deepEqual(
    groups.flatMap((g) => g.subjects.map((s) => s.number)),
    [1, 2, 3],
  )
})

test('changedPromotionRecords hanya mengirim field yang berubah', () => {
  const original = [
    { id: 1, status: '', target_group: null, note: '' },
    { id: 2, status: 'naik', target_group: 5, note: '' },
  ]
  const rows = [
    { id: 1, status: 'tidak_naik', target_group: '', note: 'Rapat' },
    { id: 2, status: 'naik', target_group: '7', note: '' },
  ]
  assert.deepEqual(changedPromotionRecords(original, rows), [
    { student: 1, status: 'tidak_naik', note: 'Rapat' },
    { student: 2, target_group: 7 },
  ])
  assert.deepEqual(changedPromotionRecords(original, original), [])
})

test('effectiveTarget & promotionCounts', () => {
  assert.equal(effectiveTarget({ status: '', target_group: null, suggested_target: 3 }), null)
  assert.equal(effectiveTarget({ status: 'naik', target_group: null, suggested_target: 3 }), 3)
  assert.equal(effectiveTarget({ status: 'naik', target_group: 9, suggested_target: 3 }), 9)
  assert.deepEqual(
    promotionCounts([
      { status: 'naik', suggestion: 'naik' },
      { status: '', suggestion: 'ditinjau' },
      { status: 'tidak_naik', suggestion: 'ditinjau' },
    ]),
    { naik: 1, tidak_naik: 1, undecided: 1, review: 2 },
  )
})

test('verificationUrl memakai alamat sekolah dan kode tanpa tanda hubung', () => {
  assert.equal(
    verificationUrl('ABCD-EFGH-JKLM', 'https://smknj.sigmateknologi.my.id/'),
    'https://smknj.sigmateknologi.my.id/verifikasi/ABCDEFGHJKLM',
  )
})

test('formatVerificationCode merapikan kode yang diketik', () => {
  assert.equal(formatVerificationCode(' abcd efgh-jklm '), 'ABCD-EFGH-JKLM')
  assert.equal(formatVerificationCode('ab'), 'AB')
  assert.equal(formatVerificationCode(''), '')
})

test('printVersion: bawaan resmi, hanya "murni" yang internal', () => {
  assert.equal(printVersion(null), 'resmi')
  assert.equal(printVersion('resmi'), 'resmi')
  assert.equal(printVersion('dinas'), 'resmi')
  assert.equal(printVersion('murni'), 'murni')
})

test('cetak versi murni selalu bertanda air; versi resmi tidak', () => {
  assert.equal(needsInternalWatermark({ version: 'murni' }), true)
  assert.equal(needsInternalWatermark({ version: 'resmi' }), false)
  assert.equal(needsInternalWatermark({}), false)
  assert.equal(needsInternalWatermark(null), false)
})

test('compareCell & formatDiff untuk leger berdampingan', () => {
  const cell = compareCell({ pure_score: 46, official_score: 75, official_source: 'rule' })
  assert.deepEqual(cell, {
    pure: 46,
    official: 75,
    diff: 29,
    differs: true,
    manual: false,
    stale: false,
  })
  assert.equal(formatDiff(cell.diff), '+29')
  assert.equal(compareCell({ pure_score: 83, official_score: 83 }).differs, false)
  assert.equal(formatDiff(0), '')
  assert.equal(formatDiff(-3), '-3')
  const manual = compareCell({
    pure_score: 60,
    official_score: 78,
    official_source: 'manual',
    official_stale: true,
  })
  assert.equal(manual.manual && manual.stale, true)
  assert.equal(compareCell({ pure_score: null, official_score: null }).diff, null)
})

test('recomputeSummaryText', () => {
  assert.equal(recomputeSummaryText({ updated: 3, manual: 0, locked: 0 }), '3 nilai resmi berubah.')
  assert.match(
    recomputeSummaryText({ updated: 0, manual: 1, locked: 2 }),
    /1 nilai manual tetap, 2 di rombel/,
  )
})

test('progressTone', () => {
  assert.equal(progressTone(100), 'green')
  assert.equal(progressTone(50), 'amber')
  assert.equal(progressTone(49), 'red')
})

test('classGroupMatches menyaring rombel dasbor', () => {
  const done = { grades: { percent: 100 }, homeroom: { percent: 100 }, state: 'draft' }
  const half = { grades: { percent: 60 }, homeroom: { percent: 100 }, state: 'draft' }
  const final = { ...done, state: 'final' }
  assert.deepEqual(
    [done, half, final].map((r) => classGroupMatches(r, 'incomplete')),
    [false, true, false],
  )
  assert.deepEqual(
    [done, half, final].map((r) => classGroupMatches(r, 'ready')),
    [true, false, false],
  )
  assert.equal(classGroupMatches(final, 'final'), true)
  assert.equal(classGroupMatches(half, 'all'), true)
})

test('incompleteRecipients: guru belum lengkap + wali kelas belum lengkap, tanpa "Belum ada guru"', () => {
  const data = {
    teachers: [
      { id: null, filled: 0, expected: 5 },
      { id: 1, filled: 5, expected: 5 },
      { id: 2, filled: 3, expected: 5 },
    ],
    class_groups: [
      { homeroom_teacher: { id: 3 }, homeroom: { filled: 1, expected: 6 } },
      { homeroom_teacher: { id: 2 }, homeroom: { filled: 0, expected: 6 } },
      { homeroom_teacher: null, homeroom: { filled: 0, expected: 6 } },
      { homeroom_teacher: { id: 4 }, homeroom: { filled: 6, expected: 6 } },
    ],
  }
  assert.deepEqual(incompleteRecipients(data).sort(), [2, 3])
  assert.deepEqual(incompleteRecipients(null), [])
})

test('remindSummaryText', () => {
  assert.equal(
    remindSummaryText({ sent: 2, skipped: [] }),
    '2 pengingat terkirim lewat Ruang Obrolan.',
  )
  assert.match(
    remindSummaryText({ sent: 0, skipped: [{ name: 'Bu Siti', reason: 'sudah lengkap' }] }),
    /dilewati: Bu Siti \(sudah lengkap\)/,
  )
})

test('copySourceYears: tahun lain yang punya struktur', () => {
  const years = [
    { academic_year: '2027/2028', curricula: 0 },
    { academic_year: '2026/2027', curricula: 5 },
    { academic_year: '2025/2026', curricula: 3 },
  ]
  assert.deepEqual(copySourceYears(years, '2027/2028'), ['2026/2027', '2025/2026'])
  assert.deepEqual(copySourceYears(years, '2026/2027'), ['2025/2026'])
  assert.deepEqual(copySourceYears(undefined, ''), [])
})

test('copyYearText', () => {
  const text = (curricula, descriptions, locked) =>
    copyYearText({ curricula, descriptions, locked }, 'A', 'B')
  assert.equal(text(2, 6, 0), '2 mapel dan 6 kalimat disalin dari A ke B.')
  assert.match(text(2, 6, 1), /1 jurusan-semester dilewati/)
  assert.equal(text(0, 0, 0), 'Isi A sudah ada semua di B.')
  assert.match(text(0, 0, 3), /^Tidak ada yang disalin\. 3 jurusan-semester/)
})

test('isLocalHost', () => {
  for (const host of ['localhost', 'smknj.localhost', '127.0.0.1', '192.168.1.5', '172.20.0.2'])
    assert.equal(isLocalHost(host), true, host)
  for (const host of ['smknj.sigmateknologi.my.id', '172.40.0.1', 'localhost.com'])
    assert.equal(isLocalHost(host), false, host)
})

test('Form Nilai Guru: keterangan nilai, aturan, dan guru per mapel', () => {
  assert.equal(
    rapor.overriddenText({ source: 'form', lms_score: 100 }),
    'Dari Form Nilai Guru, nilai LMS 100',
  )
  assert.equal(rapor.overriddenText({ source: 'form', lms_score: null }), 'Dari Form Nilai Guru')
  const rules = { formative: 30, sts: 30, sas: 40, max_score: 98, sts_required: true }
  assert.match(rapor.gradeFormRuleText(rules), /paling tinggi 98\.$/)
  assert.match(rapor.gradeFormRuleText({ ...rules, sts_required: false }), /STS boleh kosong/)
  const row = { own: 78, others: [{ teacher: 'Siti', score: 82 }], typed: null }
  assert.equal(rapor.formScoreNote(row, true), 'rata-rata: Anda 78, Siti 82')
  assert.equal(rapor.formScoreNote(row, false), 'mengganti Siti 82')
  assert.equal(
    rapor.formScoreNote({ own: 78, others: [], typed: { score: 90, by: 'Siti' } }, true),
    'mengganti nilai di tabel 90 (Siti)',
  )
  assert.equal(rapor.formScoreNote({ own: 78, others: [], typed: null }, true), '')
  assert.deepEqual(rapor.subjectTeacherText({ teachers: ['A'], lms_teachers: ['B'], missing: 2 }), {
    text: 'A, B (kelas LMS)',
    warning: '2 kelas belum ada guru',
  })
})
