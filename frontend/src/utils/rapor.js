// Fungsi murni modul Rapor & Buku Induk (ada test-nya di rapor.test.js).

export const SEMESTERS = [
  { value: '1', label: 'Ganjil' },
  { value: '2', label: 'Genap' },
]

export function termLabel(term) {
  if (!term) return ''
  return `${term.academic_year} ${term.semester_label ?? (term.semester === 1 ? 'Ganjil' : 'Genap')}`
}

/** Jumlah bobot komponen nilai; rumus sah jika kosong (nilai manual) atau total = 100. */
export function weightsTotal(weights) {
  return (weights ?? []).reduce((sum, item) => sum + (Number(item.weight) || 0), 0)
}

export function weightsValid(weights) {
  return !weights?.length || weightsTotal(weights) === 100
}

export function weightsSummary(weights) {
  if (!weights?.length) return 'Manual'
  return weights.map((item) => `${item.label} ${item.weight}%`).join(' + ')
}

/** Predikat untuk nilai (rentang min..max inklusif); null jika tidak ada yang cocok. */
export function predicateFor(predicates, score) {
  if (score === null || score === undefined || score === '') return null
  const value = Number(score)
  return (predicates ?? []).find((p) => p.min_score <= value && value <= p.max_score) ?? null
}

/** Rentang predikat yang belum tertutup di 0..100, mis. [[0, 9]]. */
export function predicateGaps(predicates) {
  const sorted = [...(predicates ?? [])].sort((a, b) => a.min_score - b.min_score)
  const gaps = []
  let next = 0
  for (const p of sorted) {
    if (p.min_score > next) gaps.push([next, p.min_score - 1])
    next = Math.max(next, p.max_score + 1)
  }
  if (next <= 100) gaps.push([next, 100])
  return gaps
}

/** Daftar semester ke-n (1..2 x jumlah tingkat) untuk pilihan struktur kurikulum. */
export function semesterNumbers(grades) {
  return Array.from({ length: (grades?.length || 3) * 2 }, (_, i) => i + 1)
}

const MONTHS = [
  'Januari',
  'Februari',
  'Maret',
  'April',
  'Mei',
  'Juni',
  'Juli',
  'Agustus',
  'September',
  'Oktober',
  'November',
  'Desember',
]

/** "2026-07-08" -> "8 Juli 2026" (format tanggal dokumen rapor). */
export function formatDay(value) {
  if (!value) return ''
  const [year, month, day] = String(value).slice(0, 10).split('-').map(Number)
  if (!year || !month || !day) return ''
  return `${day} ${MONTHS[month - 1]} ${year}`
}

// Kelompok isian form Buku Induk (24 kolom DATA PESERTA DIDIK, urutan sama dengan backend students.FIELDS).
export const STUDENT_SECTIONS = [
  {
    title: 'Identitas Peserta Didik',
    fields: [
      ['full_name', 'Nama peserta didik'],
      ['nis', 'Nomor induk'],
      ['nisn', 'NISN', 'text', '10 angka'],
      ['birth_place', 'Tempat lahir'],
      ['birth_date', 'Tanggal lahir', 'date'],
      ['gender', 'Jenis kelamin', 'gender'],
      ['religion', 'Agama'],
      ['family_status', 'Status dalam keluarga'],
      ['child_order', 'Anak ke', 'number'],
      ['address', 'Alamat peserta didik', 'textarea'],
      ['phone', 'Nomor telepon rumah'],
    ],
  },
  {
    title: 'Penerimaan',
    fields: [
      ['previous_school', 'Sekolah asal'],
      ['accepted_grade', 'Diterima di kelas'],
      ['accepted_date', 'Diterima pada tanggal', 'date'],
    ],
  },
  {
    title: 'Orang Tua',
    fields: [
      ['father_name', 'Nama ayah'],
      ['mother_name', 'Nama ibu'],
      ['parent_address', 'Alamat orang tua', 'textarea'],
      ['parent_phone', 'Nomor telepon orang tua'],
      ['father_job', 'Pekerjaan ayah'],
      ['mother_job', 'Pekerjaan ibu'],
    ],
  },
  {
    title: 'Wali',
    fields: [
      ['guardian_name', 'Nama wali'],
      ['guardian_address', 'Alamat wali', 'textarea'],
      ['guardian_phone', 'Nomor telepon wali'],
      ['guardian_job', 'Pekerjaan wali'],
    ],
  },
]

export const STUDENT_FIELD_COUNT = STUDENT_SECTIONS.reduce((n, s) => n + s.fields.length, 0)

export const STUDENT_STATUSES = [
  { value: 'aktif', label: 'Aktif' },
  { value: 'mutasi_masuk', label: 'Mutasi masuk' },
  { value: 'mutasi_keluar', label: 'Mutasi keluar' },
  { value: 'lulus', label: 'Lulus' },
  { value: 'keluar', label: 'Keluar' },
]

// Siswa yang meninggalkan sekolah (RPT-B04): tidak tampil di nilai/leger semester sejak tanggal keluar.
// Sama dengan `LEFT_STATUSES` di backend.
export const LEFT_STATUSES = ['mutasi_keluar', 'keluar']

/** Ringkasan hasil impor untuk ditampilkan: "3 dibuat, 1 diperbarui, 2 error". */
export function importSummaryText(summary) {
  if (!summary) return ''
  const parts = [
    [summary.created, 'dibuat'],
    [summary.updated, 'diperbarui'],
    [summary.skipped, 'tidak berubah'],
    [summary.errors, 'error'],
  ]
  return (
    parts
      .filter(([n]) => n)
      .map(([n, label]) => `${n} ${label}`)
      .join(', ') || 'Tidak ada baris data.'
  )
}

/** Isian nilai rapor: '' = kosong (null), selain itu harus bilangan bulat 0-100. */
export function parseScore(text) {
  const value = String(text ?? '').trim()
  if (value === '') return { ok: true, score: null }
  if (!/^\d{1,3}$/.test(value) || Number(value) > 100) return { ok: false, score: null }
  return { ok: true, score: Number(value) }
}

/** Angka rata-rata gaya Indonesia: 83.5 -> "83,50". */
export function formatAverage(value) {
  if (value === null || value === undefined) return ''
  return Number(value).toFixed(2).replace('.', ',')
}

/** Ringkasan tarik nilai LMS untuk pesan di layar. */
export function pullSummaryText(summary) {
  if (!summary.curricula)
    return 'Belum ada nilai yang ditarik: rumus nilai mapel di rombel ini masih kosong. Isi dulu di Pengaturan > Struktur Kurikulum, atau ketik nilainya langsung.'
  const parts = [`${summary.updated} nilai diperbarui dari ${summary.curricula} mapel`]
  if (summary.kept_overridden)
    parts.push(`${summary.kept_overridden} nilai ubahan guru dipertahankan`)
  if (summary.remedial) parts.push(`${summary.remedial} nilai diganti hasil remedial`)
  if (summary.without_account)
    parts.push(`${summary.without_account} siswa belum terhubung ke akun LMS`)
  return `${parts.join('; ')}.`
}

/** Status rapor rombel (RPT-G01). */
export const REPORT_STATES = {
  draft: { label: 'Draf', color: 'gray', lockedText: '' },
  submitted: {
    label: 'Diajukan',
    color: 'amber',
    lockedText: 'Rapor sudah diajukan untuk validasi; minta dikembalikan dulu untuk mengubah.',
  },
  final: {
    label: 'Final (terkunci)',
    color: 'green',
    lockedText: 'Rapor sudah final dan terkunci. Hanya admin yang bisa membukanya kembali.',
  },
}

/** Ringkasan tarik S/I/A dari presensi. */
export function attendanceSummaryText(summary) {
  const parts = [`Ketidakhadiran ${summary.updated} siswa dihitung dari presensi LMS`]
  if (summary.kept_manual) parts.push(`${summary.kept_manual} isian wali kelas dipertahankan`)
  if (summary.remedial) parts.push(`${summary.remedial} nilai diganti hasil remedial`)
  if (summary.without_account)
    parts.push(`${summary.without_account} siswa belum terhubung ke akun LMS`)
  return `${parts.join('; ')}.`
}

/** Hasil validasi otomatis (RPT-H01). */
export const VALIDATION_RESULTS = {
  passed: { label: 'Lolos', color: 'green' },
  warning: { label: 'Ada peringatan', color: 'amber' },
  blocked: { label: 'Harus diperbaiki', color: 'red' },
}

/** Alamat layar perbaikan dari `link` masalah validasi: { tab, bagian?, student? } -> "?tab=...&bagian=...&siswa=...".
 * Buku Induk halaman tersendiri: "/buku-induk?ubah=<siswa>" langsung membuka formulirnya. */
export function issueHref(link) {
  if (link.tab === 'buku-induk')
    return link.student ? `/buku-induk?ubah=${link.student}` : '/buku-induk'
  const params = new URLSearchParams({ tab: link.tab })
  if (link.bagian) params.set('bagian', link.bagian)
  if (link.student) params.set('siswa', link.student)
  return `?${params.toString()}`
}

/** Ringkasan hasil "Ambil dari LMS" (angka nol tidak ditampilkan). */
const SYNC_COUNTS = [
  ['programs', 'program keahlian baru'],
  ['class_groups', 'rombel baru'],
  ['linked_groups', 'rombel lama dihubungkan/dilengkapi'],
  ['students', 'siswa baru di buku induk'],
  ['linked_students', 'siswa buku induk dihubungkan ke akun LMS'],
  ['filled_nis', 'nomor induk dilengkapi dari LMS'],
  ['members', 'anggota rombel ditambahkan'],
  ['moved', 'siswa pindah rombel (ikut kelas LMS)'],
  ['removed', 'anggota dikeluarkan'],
  ['curricula', 'mapel ditambahkan ke struktur kurikulum'],
]

export function syncCountLines(counts) {
  return SYNC_COUNTS.filter(([key]) => counts?.[key]).map(
    ([key, label]) => `${counts[key]} ${label}`,
  )
}

/** Jurusan LMS yang diberi kode sama = digabung: { kode: [jurusan, ...] } untuk yang lebih dari satu. */
export function mergedMajors(majors, codes) {
  const groups = {}
  for (const m of majors ?? []) {
    const code = (codes[m.major] ?? m.code).trim().toUpperCase()
    if (code) (groups[code] ??= []).push(m.major)
  }
  return Object.fromEntries(Object.entries(groups).filter(([, list]) => list.length > 1))
}

/** Petunjuk bila semester terpilih tidak punya rombel yang bisa dibuka (data dari /rapor/grades/class-groups/). */
// Keterangan nilai yang berbeda dari hasil tarik LMS (diubah di tabel atau lewat Form Nilai Guru).
export function overriddenText(cell) {
  const label = cell.source === 'form' ? 'Dari Form Nilai Guru' : 'Diubah manual'
  return cell.lms_score === null ? label : `${label}, nilai LMS ${cell.lms_score}`
}

// Keterangan guru satu baris "Guru per Mapel": { text, warning }.
export function subjectTeacherText(row) {
  const names = [...row.teachers, ...row.lms_teachers.map((name) => `${name} (kelas LMS)`)]
  const missing = row.missing ? `${row.missing} kelas belum ada guru` : ''
  return { text: names.join(', '), warning: missing }
}

// Rincian satu baris hasil Form Nilai Guru bila ada nilai guru lain / nilai yang diketik di tabel ('' = tidak ada).
export function formScoreNote(row, averaged) {
  const others = row.others.map((o) => `${o.teacher} ${o.score}`).join(', ')
  const notes = []
  if (others) notes.push(averaged ? `rata-rata: Anda ${row.own}, ${others}` : `mengganti ${others}`)
  if (row.typed)
    notes.push(
      `mengganti nilai di tabel ${row.typed.score}${row.typed.by ? ` (${row.typed.by})` : ''}`,
    )
  return notes.join('; ')
}

// Aturan pengolahan Form Nilai Guru dalam satu kalimat.
export function gradeFormRuleText(rules) {
  const sts = rules.sts_required ? '' : ' STS boleh kosong.'
  return `Nilai akhir = ${rules.formative}% formatif + ${rules.sts}% STS + ${rules.sas}% SAS, paling tinggi ${rules.max_score}.${sts}`
}

export function noGroupsHint(data) {
  if (!data?.term || data.class_groups?.length) return ''
  const term = data.terms.find((t) => t.id === data.term)
  const year = term?.academic_year
  const others = (data.group_years ?? []).filter((y) => y !== year)
  if (!(data.group_years ?? []).includes(year) && others.length) {
    const hasTerm = data.terms.some((t) => others.includes(t.academic_year))
    return (
      `Belum ada rombel di tahun ajaran ${year}. Rombel ada di ${others.join(', ')}: ` +
      (hasTerm
        ? 'pilih semester tahun itu di atas.'
        : 'tambahkan semesternya di Pengaturan > Tahun Ajaran & Semester (atau jalankan Ambil dari LMS lagi).')
    )
  }
  if (!others.length && !(data.group_years ?? []).length)
    return 'Belum ada rombel. Buat lewat Pengaturan > Rombel > Ambil dari LMS.'
  return ''
}

/** Ukuran kertas cetak (mm). */
export const PAPER_SIZES = { A4: [210, 297], F4: [215, 330] }

/** CSS @page dari template cetak: ukuran kertas + margin (mm). Ditempel di halaman cetak. */
export function pageCss(template) {
  const [width, height] = PAPER_SIZES[template?.paper_size] ?? PAPER_SIZES.A4
  const m = template?.margins ?? { top: 15, right: 15, bottom: 15, left: 20 }
  return `@page { size: ${width}mm ${height}mm; margin: ${m.top}mm ${m.right}mm ${m.bottom}mm ${m.left}mm; }`
}

/** Teks footer rapor: nama siswa, semester, dan tahun pelajaran (RPT-G06). */
export function reportFooterText(data, student) {
  const { semester, academic_year: year } = data.term
  return [
    student.full_name,
    `Semester ${data.semester_number} (${semester === 1 ? 'Ganjil' : 'Genap'})`,
    `Tahun Pelajaran ${year}`,
  ].join('  |  ')
}

/** Nama halaman CSS satu siswa (properti `page`), agar footer tiap siswa berbeda. */
export const studentPageName = (id) => `siswa-${id}`

// Teks bebas di dalam string CSS: tanda kutip, garis miring terbalik, dan "<" tidak boleh memutus CSS.
const cssString = (text) =>
  `"${String(text).replace(/["\\<\n\r]/g, (char) => `\\${char.charCodeAt(0).toString(16)} `)}"`

/**
 * CSS footer cetak di SETIAP lembar: teks di kiri, "Halaman : N" di kanan (sama dengan Excel rapor sekolah).
 * Penghitung halaman dibuat per siswa karena counter(page) bawaan terus berlanjut saat mencetak satu rombel.
 * `items` = [{ id, text }].
 */
export function footerCss(items, template) {
  const bottom = Math.max(template?.margins?.bottom ?? 15, 10) // footer butuh tempat minimal 10 mm
  const box = 'font: 8pt Arial, Helvetica, sans-serif; color: #000; vertical-align: middle;'
  return items
    .map(({ id, text }) => {
      const counter = `halaman-${id}`
      return (
        `@page ${studentPageName(id)} { margin-bottom: ${bottom}mm; counter-increment: ${counter}; ` +
        `@bottom-left { content: ${cssString(text)}; ${box} width: 82%; text-align: left; } ` +
        `@bottom-right { content: "Halaman : " counter(${counter}); ${box} width: 18%; text-align: right; } }`
      )
    })
    .join('\n')
}

/** Nilai di rapor: bilangan bulat apa adanya, desimal dengan koma (85,5); kosong = "-". */
export function formatReportScore(value) {
  if (value === null || value === undefined || value === '') return '-'
  const number = Number(value)
  return Number.isInteger(number) ? String(number) : String(number).replace('.', ',')
}

// Impor rapor lama (Tahap 2d): ringkasan hitungan dari /api/rapor/history-import/.
const HISTORY_COUNTS = [
  ['grades_created', 'nilai baru'],
  ['grades_updated', 'nilai diperbarui'],
  ['grades_unchanged', 'nilai sama'],
  ['grades_kept', 'nilai lama dipertahankan'],
  ['descriptions', 'kalimat bank deskripsi'],
  ['curricula', 'mapel kurikulum baru'],
  ['records', 'data wali kelas'],
  ['extras', 'ekskul siswa'],
]

export function historySummaryText(counts) {
  if (!counts) return ''
  return (
    HISTORY_COUNTS.filter(([key]) => counts[key])
      .map(([key, label]) => `${counts[key]} ${label}`)
      .join(', ') || 'Tidak ada data yang diimpor.'
  )
}

// Status sheet LEGER: imported | skipped | error -> [warna Badge, label].
export const HISTORY_SHEET_STATUS = {
  imported: ['green', 'Diimpor'],
  skipped: ['gray', 'Dilewati'],
  error: ['red', 'Error'],
}

// Status hasil asesmen LMS (assessments/results.py) untuk daftar remedial rapor (RPT-H05): [warna Badge, label].
export const LMS_RESULT_STATUS = {
  none: ['gray', 'Belum mengerjakan'],
  pending: ['amber', 'Menunggu penilaian'],
  graded: ['blue', 'Dinilai (tanpa KKM)'],
  passed: ['green', 'Tuntas'],
  remedial: ['amber', 'Bisa remedial'],
  failed: ['red', 'Belum tuntas'],
}

/** Keterangan satu asesmen LMS di daftar remedial, mis. "40 → 75 · remedial 1x · sisa 1". */
export function remedialItemText(item) {
  const parts = []
  const fmt = (v) => (v === null || v === undefined ? '–' : String(Math.round(v * 100) / 100))
  parts.push(
    item.remedial_used
      ? `${fmt(item.first_score)} → ${fmt(item.final_score)}`
      : fmt(item.first_score),
  )
  if (item.passing_score !== null && item.passing_score !== undefined)
    parts.push(`KKM ${item.passing_score}`)
  if (item.remedial_used) parts.push(`remedial ${item.remedial_used}x`)
  if (item.remedial_left) parts.push(`sisa ${item.remedial_left}`)
  return parts.join(' · ')
}

// PKL (Tahap 3a): ringkasan "Salin rata-rata PKL ke nilai rapor".
export function pklCopySummaryText(summary) {
  const parts = [
    [summary.copied, 'nilai disalin'],
    [summary.unchanged, 'sudah sama'],
    [summary.kept, 'dipertahankan (diisi dari sumber lain)'],
    [summary.empty, 'siswa tanpa nilai PKL'],
  ]
    .filter(([count]) => count)
    .map(([count, label]) => `${count} ${label}`)
  return parts.length ? `${parts.join(', ')}.` : 'Tidak ada yang disalin.'
}

/** "5 Jan 2026 – 31 Mar 2026" dari tanggal ISO; salah satu kosong = yang ada saja. */
export function pklPeriodText(startsOn, endsOn) {
  const format = (value) =>
    value
      ? new Date(`${value}T00:00:00`).toLocaleDateString('id-ID', {
          day: 'numeric',
          month: 'short',
          year: 'numeric',
        })
      : ''
  return [format(startsOn), format(endsOn)].filter(Boolean).join(' – ')
}

/** Status kelulusan (RPT-D05). Kosong = belum ditetapkan. */
export const GRADUATION_STATUSES = {
  lulus: { label: 'Lulus', color: 'green' },
  tidak_lulus: { label: 'Tidak Lulus', color: 'red' },
}

/** Isian lembar kelulusan yang dikirim ke server untuk satu siswa. */
export const GRADUATION_FIELDS = [
  'status',
  'graduation_date',
  'issued_on',
  'certificate_number',
  'transcript_number',
  'letter_number',
]

/**
 * Baris yang berubah dibanding data awal: [{ student, ...isian berubah }]. `allowed` = isian yang boleh dikirim
 * (wali kelas hanya status). Tanggal & teks kosong dikirim sebagai string kosong.
 */
export function changedGraduationRecords(original, edited, allowed = GRADUATION_FIELDS) {
  const before = Object.fromEntries(original.map((row) => [row.id, row]))
  const records = []
  for (const row of edited) {
    const old = before[row.id] ?? {}
    const record = { student: row.id }
    for (const field of allowed) {
      if ((row[field] ?? '') !== (old[field] ?? '')) record[field] = row[field] ?? ''
    }
    if (Object.keys(record).length > 1) records.push(record)
  }
  return records
}

/**
 * Isi sekaligus: salin isian `values` yang terisi ke semua baris; `onlyEmpty` = hanya baris yang isiannya kosong.
 */
export function fillGraduationRows(rows, values, onlyEmpty = true) {
  const filled = Object.entries(values).filter(([, value]) => value !== '' && value != null)
  return rows.map((row) => {
    const next = { ...row }
    for (const [field, value] of filled) {
      if (!onlyEmpty || !next[field]) next[field] = value
    }
    return next
  })
}

/** Kelompokkan semester 1..n per tahun ajaran (2 semester per tahun): [[1, 2], [3, 4], [5, 6]]. */
export function semesterPairs(count) {
  const pairs = []
  for (let n = 1; n <= count; n += 2) pairs.push(n + 1 <= count ? [n, n + 1] : [n])
  return pairs
}

/** Nomor urut mapel berlanjut antarkelompok (1..n seperti transkrip lama): kelompok dengan `subjects[].number`. */
export function numberGroups(groups) {
  let number = 0
  return groups.map((group) => ({
    ...group,
    subjects: group.subjects.map((subject) => ({ ...subject, number: (number += 1) })),
  }))
}

// --- Kenaikan kelas (Tahap 3 langkah 3c) ---

export const PROMOTION_STATUSES = {
  naik: { label: 'Naik', tone: 'text-green-700' },
  tidak_naik: { label: 'Tidak Naik', tone: 'text-red-700' },
}

// Baris yang berubah dibanding data server -> records PUT /rapor/promotion/ (hanya field yang berubah).
export function changedPromotionRecords(original, rows) {
  const before = new Map(original.map((r) => [r.id, r]))
  const records = []
  for (const row of rows) {
    const old = before.get(row.id)
    if (!old) continue
    const record = { student: row.id }
    if (row.status !== old.status) record.status = row.status
    if (String(row.target_group ?? '') !== String(old.target_group ?? ''))
      record.target_group = row.target_group ? Number(row.target_group) : null
    if (row.note !== old.note) record.note = row.note
    if (Object.keys(record).length > 1) records.push(record)
  }
  return records
}

// Rombel tujuan yang ditampilkan: pilihan sendiri, selain itu saran server (hanya jika keputusan sudah diisi).
export const effectiveTarget = (row) =>
  row.target_group || (row.status ? row.suggested_target : null) || null

// Ringkasan jumlah per keputusan & saran untuk kepala lembar.
export function promotionCounts(rows) {
  const counts = { naik: 0, tidak_naik: 0, undecided: 0, review: 0 }
  for (const row of rows) {
    if (row.status) counts[row.status] += 1
    else counts.undecided += 1
    if (row.suggestion === 'ditinjau') counts.review += 1
  }
  return counts
}

// Alamat halaman verifikasi publik yang dimuat di QR dokumen (RPT-G04/H10). `origin` = alamat LMS yang sedang
// dibuka (subdomain sekolah), jadi QR membuka halaman verifikasi di sekolah itu.
export function verificationUrl(code, origin) {
  return `${origin.replace(/\/+$/, '')}/verifikasi/${String(code).replace(/[^A-Za-z0-9]/g, '')}`
}

// Rapikan kode yang diketik dari kertas: huruf besar, tanpa spasi/tanda hubung, lalu dikelompokkan per 4.
export function formatVerificationCode(value) {
  const clean = String(value ?? '')
    .toUpperCase()
    .replace(/[^A-Z0-9]/g, '')
  return clean.match(/.{1,4}/g)?.join('-') ?? ''
}

// Cara mencetak kop dokumen kelulusan (sama dengan printing.LETTERHEAD_MODES di backend).
export const LETTERHEAD_MODES = {
  print: 'Kop dicetak',
  paper: 'Kertas sudah berkop',
  none: 'Tanpa kop',
}

// --- Dua versi nilai (RPT-I01..I05) ---

// Versi nilai dokumen cetak. "resmi" = rapor untuk dinas & siswa; "murni" = nilai asli untuk internal sekolah.
export const PRINT_VERSIONS = {
  resmi: 'Resmi (dinas)',
  murni: 'Murni (internal)',
}
export const INTERNAL_WATERMARK = 'DOKUMEN INTERNAL – BUKAN RAPOR RESMI'

// ?versi= dari alamat halaman cetak; selain "murni" dianggap resmi (bawaan).
export function printVersion(value) {
  return value === 'murni' ? 'murni' : 'resmi'
}

// Dokumen cetak versi murni WAJIB bertanda air "dokumen internal" (dan tanpa QR verifikasi dari backend).
export function needsInternalWatermark(data) {
  return data?.version === 'murni'
}

// Tampilan leger: murni / resmi / berdampingan.
export const LEGER_MODES = {
  resmi: 'Resmi',
  murni: 'Murni',
  both: 'Berdampingan',
}

// Isi satu sel leger berdampingan: { pure, official, diff, differs, manual, stale }.
export function compareCell(cell) {
  const pure = cell?.pure_score ?? null
  const official = cell?.official_score ?? null
  const diff = pure === null || official === null ? null : official - pure
  return {
    pure,
    official,
    diff,
    differs: pure !== official,
    manual: cell?.official_source === 'manual',
    stale: Boolean(cell?.official_stale),
  }
}

export function formatDiff(diff) {
  if (diff === null || diff === 0) return ''
  return diff > 0 ? `+${diff}` : String(diff)
}

// Parameter bawaan tiap jenis aturan konversi (formulir Aturan Konversi Nilai).
export const CONVERSION_DEFAULTS = {
  same: {},
  min_threshold: { threshold: 75, replacement: 75 },
  scale: { from_min: 0, from_max: 100, to_min: 70, to_max: 100 },
  round: { mode: 'nearest', step: 1 },
}

export function recomputeSummaryText(summary) {
  if (!summary) return ''
  const parts = [`${summary.updated} nilai resmi berubah`]
  if (summary.manual) parts.push(`${summary.manual} nilai manual tetap`)
  if (summary.locked)
    parts.push(
      `${summary.locked} di rombel Diajukan/Final belum diubah (diterapkan saat dibuka kembali)`,
    )
  return parts.join(', ') + '.'
}

// --- Dasbor Progres Rapor (RPT-J01..J03) ---

/** Warna bilah kemajuan: merah < 50%, kuning < 100%, hijau = lengkap. */
export function progressTone(percent) {
  if (percent >= 100) return 'green'
  return percent >= 50 ? 'amber' : 'red'
}

export const PROGRESS_FILTERS = {
  all: 'Semua',
  incomplete: 'Belum lengkap',
  ready: 'Siap diajukan',
  final: 'Final',
}

/** Rombel "siap" = nilai & data wali kelas lengkap tetapi belum diajukan. */
export function classGroupMatches(row, filter) {
  const complete = row.grades.percent >= 100 && row.homeroom.percent >= 100
  if (filter === 'incomplete') return !complete
  if (filter === 'ready') return complete && row.state === 'draft'
  if (filter === 'final') return row.state === 'final'
  return true
}

/** Id penerima pengingat yang masih punya kekurangan: guru mapel belum lengkap + wali kelas yang datanya belum lengkap. */
export function incompleteRecipients(data) {
  const ids = new Set()
  for (const t of data?.teachers ?? []) if (t.id && t.filled < t.expected) ids.add(t.id)
  for (const g of data?.class_groups ?? [])
    if (g.homeroom_teacher && g.homeroom.filled < g.homeroom.expected)
      ids.add(g.homeroom_teacher.id)
  return [...ids]
}

export function remindSummaryText(result) {
  if (!result) return ''
  const parts = [`${result.sent} pengingat terkirim lewat Ruang Obrolan`]
  if (result.skipped?.length)
    parts.push(`dilewati: ${result.skipped.map((s) => `${s.name} (${s.reason})`).join(', ')}`)
  return parts.join('; ') + '.'
}

/** Tahun lain yang punya struktur kurikulum, terbaru dulu (pilihan "Salin dari tahun lain"). */
export function copySourceYears(years, current) {
  return (years ?? [])
    .filter((y) => y.curricula > 0 && y.academic_year !== current)
    .map((y) => y.academic_year)
}

export function copyYearText({ curricula, descriptions, locked }, from, to) {
  const skipped = locked ? ` ${locked} jurusan-semester dilewati karena rapornya sudah Final.` : ''
  if (!curricula && !descriptions)
    return locked ? `Tidak ada yang disalin.${skipped}` : `Isi ${from} sudah ada semua di ${to}.`
  return `${curricula} mapel dan ${descriptions} kalimat disalin dari ${from} ke ${to}.${skipped}`
}

// Rapor yang disimpan siswa sendiri (RPT-B09): salinan, bukan rapor asli bertanda tangan.
export const COPY_WATERMARK = 'SALINAN DIGITAL'

/** Alamat yang hanya dikenal komputer / jaringan ini, jadi QR-nya tidak bisa dibuka orang lain. */
export function isLocalHost(hostname) {
  return (
    /(^|\.)localhost$/.test(hostname) ||
    /^(127|10|192\.168|172\.(1[6-9]|2\d|3[01]))\./.test(hostname)
  )
}
