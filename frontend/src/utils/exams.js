// Fungsi murni acara ujian & kartu ujian (ada test-nya di exams.test.js).
import { FULL_YEAR, periodLabel } from './payments.js'

// Batas syarat di form acara. Kosong = syarat tidak dipakai. Nama field = field ExamEvent di backend.
export const REQUIREMENT_FIELDS = [
  { name: 'min_attendance', label: 'Kehadiran minimal (%)', max: 100 },
  { name: 'min_task_rate', label: 'Tugas terkumpul minimal (%)', max: 100 },
  { name: 'min_average', label: 'Rata-rata nilai minimal', max: 100 },
  { name: 'min_paid_months', label: 'Lunas pembayaran sampai', max: FULL_YEAR },
]

/**
 * Syarat otomatis di form acara, ditampilkan sebagai daftar yang bisa ditambah/dihapus.
 * `field` = field ExamEvent (batas angka) atau `require_homeroom_check` (centang wali kelas);
 * `initial` = isian awal saat syarat ditambahkan (admin bisa langsung mengubahnya).
 */
export const AUTO_REQUIREMENTS = [
  {
    key: 'attendance',
    field: 'min_attendance',
    label: 'Kehadiran (presensi)',
    unit: '%',
    max: 100,
    initial: '90',
    hint: 'Dari presensi pertemuan dalam periode hitung.',
  },
  {
    key: 'task_rate',
    field: 'min_task_rate',
    label: 'Tugas terkumpul',
    unit: '%',
    max: 100,
    initial: '75',
    hint: 'Tugas terbit yang tenggatnya sudah lewat dalam periode hitung.',
  },
  {
    key: 'average',
    field: 'min_average',
    label: 'Rata-rata nilai',
    unit: '',
    max: 100,
    initial: '75',
    hint: 'Sama dengan rata-rata di laporan nilai kelas.',
  },
  {
    key: 'paid_months',
    field: 'min_paid_months',
    label: 'Lunas pembayaran sampai',
    unit: '',
    max: FULL_YEAR, // disimpan dalam bulan; pilihannya mengikuti periode tagihan sekolah
    initial: String(FULL_YEAR),
    hint: 'Dari menu Status Pembayaran.',
  },
  {
    key: 'homeroom',
    field: 'require_homeroom_check',
    label: 'Persetujuan wali kelas',
    unit: '',
    max: null,
    initial: true,
    hint: 'Wali kelas mencentang siswa yang boleh ikut ujian.',
  },
]

const isUsed = (form, requirement) =>
  requirement.max === null ? Boolean(form[requirement.field]) : form[requirement.field] !== ''

/** Syarat otomatis yang sedang dipakai di form, sesuai urutan AUTO_REQUIREMENTS. */
export const usedAutoRequirements = (form) => AUTO_REQUIREMENTS.filter((r) => isUsed(form, r))

/** Syarat otomatis yang belum dipakai (pilihan "Tambah syarat"). */
export const unusedAutoRequirements = (form) => AUTO_REQUIREMENTS.filter((r) => !isUsed(form, r))

/** Form setelah syarat ditambah (isian awal) atau dihapus (kosong = tidak dipakai). */
export function toggleAutoRequirement(form, key, use) {
  const requirement = AUTO_REQUIREMENTS.find((r) => r.key === key)
  const off = requirement.max === null ? false : ''
  return { ...form, [requirement.field]: use ? requirement.initial : off }
}

const TEXT_FIELDS = ['name', 'academic_year', 'card_note', 'signer_title', 'signer_name']
const DATE_FIELDS = ['exam_start', 'exam_end', 'period_start', 'period_end']

/** Isi form dari acara yang ada (atau acara baru). Angka & tanggal kosong = ''. */
export function eventToForm(event, academicYear) {
  const form = {
    grades: event?.grades ?? [],
    count_excused: event?.count_excused ?? true,
    require_homeroom_check: event?.require_homeroom_check ?? false,
  }
  for (const field of TEXT_FIELDS) form[field] = event?.[field] ?? ''
  if (!event) form.academic_year = academicYear
  for (const field of [...DATE_FIELDS, ...REQUIREMENT_FIELDS.map((f) => f.name)]) {
    form[field] = event?.[field] ?? ''
  }
  for (const { name } of REQUIREMENT_FIELDS)
    form[name] = form[name] === '' ? '' : String(form[name])
  return form
}

/** Data yang dikirim ke API: isian kosong = null (syarat tidak dipakai / tanggal tidak diisi). */
export function formToPayload(form) {
  const payload = { ...form }
  for (const field of DATE_FIELDS) payload[field] = form[field] || null
  for (const { name } of REQUIREMENT_FIELDS) {
    payload[name] = form[name] === '' ? null : Number(form[name])
  }
  return payload
}

export const gradesLabel = (grades) =>
  grades?.length ? `Kelas ${grades.join(', ')}` : 'Semua tingkat'

/** Daftar syarat yang dipakai acara dalam kalimat pendek. `period` = pengaturan `pembayaran.periode`. */
export function requirementSummary(event, period) {
  const items = []
  if (event.min_attendance !== null) {
    const excused = event.count_excused ? ' (sakit & izin dihitung hadir)' : ''
    items.push(`Kehadiran minimal ${event.min_attendance}%${excused}`)
  }
  if (event.min_task_rate !== null) items.push(`Tugas terkumpul minimal ${event.min_task_rate}%`)
  if (event.min_average !== null) items.push(`Rata-rata nilai minimal ${event.min_average}`)
  if (event.min_paid_months !== null) {
    items.push(`Pembayaran lunas sampai ${periodLabel(event.min_paid_months, period)}`)
  }
  if (event.require_homeroom_check) items.push('Persetujuan wali kelas')
  for (const requirement of event.requirements ?? []) items.push(requirementLabel(requirement))
  return items
}

export const REQUIREMENT_KINDS = [
  { value: 'check', label: 'Centang (sudah / belum)' },
  { value: 'number', label: 'Angka dengan batas minimal' },
]

export const REQUIREMENT_CHECKERS = [
  { value: 'admin', label: 'Admin sekolah' },
  { value: 'homeroom', label: 'Wali kelas' },
  { value: 'users', label: 'Petugas tertentu (pilih guru)' },
]

/** "Kehadiran Pembinaan Al-Qur'an minimal 90%" atau "Lunas Kos Makan". */
export function requirementLabel(requirement) {
  if (requirement.kind !== 'number' || requirement.minimum === null) return requirement.label
  return `${requirement.label} minimal ${formatNumber(requirement.minimum)}${requirement.unit || ''}`
}

/** Siapa pemeriksa syarat tambahan, untuk ditampilkan. */
export function checkerLabel(requirement) {
  if (requirement.checker === 'homeroom') return 'Wali kelas'
  if (requirement.checker === 'users') return requirement.checker_names?.join(', ') || 'Petugas'
  return 'Admin'
}

/**
 * Isian syarat tambahan setelah digabung dengan perubahan yang belum disimpan.
 * Aturan lolos SAMA dengan backend exams/services.py::requirement_check.
 */
export function mergeRequirementCheck(check, change) {
  if (!change) return check
  const merged = { ...check, ...change, filled: true }
  if (check.kind === 'number') {
    const value = change.value === undefined ? check.value : change.value
    merged.value = value === '' || value === null ? null : Number(value)
  } else if (change.checked !== undefined) {
    merged.value = change.checked
  }
  merged.not_applicable = change.not_applicable ?? check.not_applicable
  if (merged.not_applicable) merged.passed = true
  else if (check.kind === 'number')
    merged.passed =
      merged.value !== null && (check.minimum === null || merged.value >= check.minimum)
  else merged.passed = Boolean(merged.value)
  return merged
}

/** Perubahan per siswa ({field, requirements: {id: isian}}) -> records untuk API. */
export function changesToRecords(changes) {
  return Object.entries(changes).map(([student, { requirements, ...fields }]) => {
    const record = { student: Number(student), ...fields }
    if (requirements) {
      record.requirements = Object.entries(requirements).map(([id, entry]) => {
        const item = { requirement: Number(id), ...entry }
        if (item.value === '') item.value = null
        return item
      })
    }
    return record
  })
}

const formatNumber = (value) => String(value).replace('.', ',')

/** Nilai satu syarat siswa untuk ditampilkan di tabel. `period` = pengaturan `pembayaran.periode`. */
export function formatCheckValue(check, period) {
  if (check.requirement) {
    if (check.not_applicable) return 'Tidak berlaku'
    if (check.kind === 'number') {
      return check.value === null
        ? 'Belum diisi'
        : `${formatNumber(check.value)}${check.unit || ''}`
    }
    return check.value ? 'Sudah' : 'Belum'
  }
  if (check.key === 'homeroom') return check.value ? 'Disetujui' : 'Belum'
  if (check.value === null || check.value === undefined) return 'Belum ada data'
  if (check.key === 'paid_months') return periodLabel(check.value, period)
  if (check.key === 'average') return formatNumber(check.value)
  return `${formatNumber(check.value)}%`
}

/** Status kartu satu siswa: layak karena syarat, layak karena dikecualikan, atau belum layak. */
export function eligibilityStatus(row) {
  if (row.requirements_met) return { label: 'Memenuhi syarat', color: 'green' }
  if (row.eligible) return { label: 'Dikecualikan', color: 'blue' }
  return { label: 'Belum memenuhi', color: 'red' }
}

export function countEligibility(rows) {
  const counts = { total: rows.length, met: 0, exempted: 0, notEligible: 0 }
  for (const row of rows) {
    if (row.requirements_met) counts.met += 1
    else if (row.eligible) counts.exempted += 1
    else counts.notEligible += 1
  }
  return counts
}

/** Tanggal "YYYY-MM-DD" dibaca sebagai tanggal lokal (bukan UTC) agar tidak mundur sehari. */
const parseDate = (value) => new Date(`${value}T00:00:00`)
const formatDay = (value) =>
  new Intl.DateTimeFormat('id-ID', { dateStyle: 'long' }).format(parseDate(value))

/** "1 Desember 2026" atau "1 Desember 2026 – 7 Desember 2026". */
export function formatDateRange(start, end) {
  if (!start) return '-'
  if (!end || end === start) return formatDay(start)
  return `${formatDay(start)} – ${formatDay(end)}`
}

/** Pecah kartu per halaman cetak (bawaan 8 kartu per lembar A4). */
export function paginate(items, size = 8) {
  const pages = []
  for (let index = 0; index < items.length; index += size) {
    pages.push(items.slice(index, index + size))
  }
  return pages
}

// ---------------------------------------------------------------- syarat tambahan di form acara

const REQUIREMENT_KEYS = [
  'label',
  'description',
  'kind',
  'minimum',
  'unit',
  'allow_not_applicable',
  'checker',
  'checkers',
]

/** Daftar guru untuk pilihan petugas syarat tambahan. */
export const TEACHER_QUERY = {
  role: 'teacher',
  is_active: true,
  page_size: 500,
  ordering: 'full_name',
}

let nextLocalKey = 0
/** Syarat tambahan baru (belum tersimpan) untuk form. `_key` = kunci lokal React. */
export function blankRequirement() {
  nextLocalKey += 1
  return {
    _key: `baru-${nextLocalKey}`,
    label: '',
    description: '',
    kind: 'check',
    minimum: '',
    unit: '',
    allow_not_applicable: false,
    checker: 'admin',
    checkers: [],
    result_count: 0,
  }
}

/** Syarat tambahan dari API -> isian form (angka kosong = ''). */
export const requirementToForm = (requirement) => ({
  ...requirement,
  _key: `id-${requirement.id}`,
  description: requirement.description ?? '',
  minimum: requirement.minimum ?? '',
  unit: requirement.unit ?? '',
  checkers: requirement.checkers ?? [],
})

/** Isian form -> data yang dikirim ke API. */
export function requirementPayload(item) {
  const payload = Object.fromEntries(REQUIREMENT_KEYS.map((key) => [key, item[key]]))
  payload.label = payload.label.trim()
  payload.minimum = item.kind === 'number' && item.minimum !== '' ? item.minimum : null
  if (item.checker !== 'users') payload.checkers = []
  return payload
}

/**
 * Langkah menyimpan syarat tambahan: `original` = daftar dari API saat form dibuka,
 * `items` = isian form sekarang (urutan = urutan tampil). Hanya yang berubah yang dikirim.
 */
export function planRequirementSync(original, items) {
  const before = Object.fromEntries(original.map((r) => [r.id, r]))
  const remove = original.filter((r) => !items.some((item) => item.id === r.id)).map((r) => r.id)
  const create = items.filter((item) => !item.id)
  const update = items.filter((item) => {
    if (!item.id || !before[item.id]) return false
    const a = requirementPayload(item)
    const b = requirementPayload(requirementToForm(before[item.id]))
    return JSON.stringify(a) !== JSON.stringify(b)
  })
  const kept = original.filter((r) => !remove.includes(r.id)).map((r) => r.id)
  const reorder =
    create.length > 0 ||
    items
      .filter((i) => i.id)
      .map((i) => i.id)
      .join() !== kept.join()
  return { remove, create, update, reorder }
}
