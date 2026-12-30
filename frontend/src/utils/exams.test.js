import assert from 'node:assert/strict'
import { test } from 'node:test'
import {
  blankRequirement,
  planRequirementSync,
  requirementPayload,
  requirementToForm,
  changesToRecords,
  toggleAutoRequirement,
  unusedAutoRequirements,
  usedAutoRequirements,
  checkerLabel,
  countEligibility,
  eligibilityStatus,
  eventToForm,
  formatCheckValue,
  formatDateRange,
  formToPayload,
  gradesLabel,
  mergeRequirementCheck,
  paginate,
  requirementSummary,
} from './exams.js'

test('form acara: kosong = null, angka dikirim sebagai angka', () => {
  const form = eventToForm(null, '2026/2027')
  assert.equal(form.academic_year, '2026/2027')
  assert.equal(form.min_attendance, '')
  assert.equal(form.count_excused, true)

  const payload = formToPayload({
    ...form,
    name: 'PAS',
    exam_start: '2026-12-01',
    min_attendance: '75',
  })
  assert.equal(payload.min_attendance, 75)
  assert.equal(payload.min_task_rate, null)
  assert.equal(payload.exam_end, null)
  assert.equal(payload.exam_start, '2026-12-01')

  const edit = eventToForm({ name: 'PTS', min_paid_months: 0, grades: ['X'] })
  assert.equal(edit.min_paid_months, '0')
  assert.equal(formToPayload(edit).min_paid_months, 0)
})

test('ringkasan syarat dan tingkat', () => {
  const event = {
    min_attendance: 80,
    count_excused: false,
    min_task_rate: null,
    min_average: 70,
    min_paid_months: 6,
    require_homeroom_check: true,
  }
  assert.deepEqual(requirementSummary(event, 'bulanan'), [
    'Kehadiran minimal 80%',
    'Rata-rata nilai minimal 70',
    'Pembayaran lunas sampai Desember',
    'Persetujuan wali kelas',
  ])
  assert.equal(gradesLabel([]), 'Semua tingkat')
  assert.equal(gradesLabel(['X', 'XI']), 'Kelas X, XI')
})

test('format nilai syarat', () => {
  assert.equal(formatCheckValue({ key: 'attendance', value: 87.5 }), '87,5%')
  assert.equal(formatCheckValue({ key: 'task_rate', value: null }), 'Belum ada data')
  assert.equal(formatCheckValue({ key: 'average', value: 76.25 }), '76,25')
  assert.equal(formatCheckValue({ key: 'paid_months', value: 0 }), 'Belum bayar')
  assert.equal(formatCheckValue({ key: 'paid_months', value: 9 }, 'triwulan'), 'Triwulan 3')
  assert.equal(formatCheckValue({ key: 'homeroom', value: false }), 'Belum')
})

test('status & hitungan kelayakan', () => {
  const rows = [
    { requirements_met: true, eligible: true },
    { requirements_met: false, eligible: true },
    { requirements_met: false, eligible: false },
  ]
  assert.deepEqual(
    rows.map((r) => eligibilityStatus(r).label),
    ['Memenuhi syarat', 'Dikecualikan', 'Belum memenuhi'],
  )
  assert.deepEqual(countEligibility(rows), { total: 3, met: 1, exempted: 1, notEligible: 1 })
})

test('tanggal & halaman cetak', () => {
  assert.equal(formatDateRange('2026-12-01'), '1 Desember 2026')
  assert.equal(formatDateRange('2026-12-01', '2026-12-07'), '1 Desember 2026 – 7 Desember 2026')
  assert.equal(formatDateRange(null), '-')
  assert.deepEqual(paginate([1, 2, 3, 4, 5], 2), [[1, 2], [3, 4], [5]])
  assert.deepEqual(paginate([]), [])
})

const quran = {
  key: 'req2',
  requirement: 2,
  label: "Kehadiran Pembinaan Al-Qur'an",
  kind: 'number',
  minimum: 90,
  unit: '%',
  value: null,
  not_applicable: false,
  filled: false,
  passed: false,
}
const kos = {
  key: 'req1',
  requirement: 1,
  label: 'Lunas Kos Makan',
  kind: 'check',
  minimum: null,
  unit: '',
  value: false,
  not_applicable: false,
  filled: false,
  passed: false,
}

test('syarat tambahan: label ringkasan & pemeriksa', () => {
  const event = {
    min_attendance: null,
    min_task_rate: null,
    min_average: null,
    min_paid_months: null,
    require_homeroom_check: false,
    requirements: [{ ...quran, minimum: 90 }, kos],
  }
  assert.deepEqual(requirementSummary(event), [
    "Kehadiran Pembinaan Al-Qur'an minimal 90%",
    'Lunas Kos Makan',
  ])
  assert.equal(checkerLabel({ checker: 'users', checker_names: ['Bendahara'] }), 'Bendahara')
  assert.equal(checkerLabel({ checker: 'homeroom' }), 'Wali kelas')
})

test('syarat tambahan: tampilan nilai', () => {
  assert.equal(formatCheckValue(quran), 'Belum diisi')
  assert.equal(formatCheckValue({ ...quran, value: 92.5 }), '92,5%')
  assert.equal(formatCheckValue(kos), 'Belum')
  assert.equal(formatCheckValue({ ...kos, not_applicable: true }), 'Tidak berlaku')
})

test('syarat tambahan: perubahan dihitung ulang sama dengan backend', () => {
  assert.equal(mergeRequirementCheck(quran, { value: '89.9' }).passed, false)
  assert.equal(mergeRequirementCheck(quran, { value: '90' }).passed, true)
  assert.equal(mergeRequirementCheck(quran, { value: '' }).value, null)
  assert.equal(mergeRequirementCheck(kos, { checked: true }).passed, true)
  assert.equal(mergeRequirementCheck(kos, { not_applicable: true }).passed, true)
  assert.equal(mergeRequirementCheck(kos, undefined), kos)
})

test('perubahan -> records API', () => {
  const records = changesToRecords({
    5: { homeroom_checked: true },
    7: { requirements: { 1: { checked: true }, 2: { value: '' } } },
  })
  assert.deepEqual(records, [
    { student: 5, homeroom_checked: true },
    {
      student: 7,
      requirements: [
        { requirement: 1, checked: true },
        { requirement: 2, value: null },
      ],
    },
  ])
})

test('syarat otomatis di form: tambah & hapus', () => {
  let form = eventToForm(null, '2026/2027')
  assert.deepEqual(usedAutoRequirements(form), [])
  assert.equal(unusedAutoRequirements(form).length, 5)
  form = toggleAutoRequirement(form, 'attendance', true)
  form = toggleAutoRequirement(form, 'homeroom', true)
  assert.deepEqual(
    usedAutoRequirements(form).map((r) => r.key),
    ['attendance', 'homeroom'],
  )
  assert.equal(form.min_attendance, '90')
  form = toggleAutoRequirement(form, 'attendance', false)
  assert.equal(formToPayload(form).min_attendance, null)
  assert.equal(formToPayload(form).require_homeroom_check, true)
  form = toggleAutoRequirement(form, 'homeroom', false)
  assert.equal(form.require_homeroom_check, false)
})

test('syarat tambahan di form: rencana simpan', () => {
  const kosApi = {
    id: 1,
    label: 'Lunas Kos',
    description: '',
    kind: 'check',
    minimum: null,
    unit: '',
    allow_not_applicable: true,
    checker: 'users',
    checkers: [7],
    result_count: 3,
  }
  const quranApi = {
    id: 2,
    label: 'Al-Quran',
    description: '',
    kind: 'number',
    minimum: 90,
    unit: '%',
    allow_not_applicable: false,
    checker: 'homeroom',
    checkers: [],
    result_count: 0,
  }
  const original = [kosApi, quranApi]
  const same = original.map(requirementToForm)
  assert.deepEqual(planRequirementSync(original, same), {
    remove: [],
    create: [],
    update: [],
    reorder: false,
  })

  const baru = { ...blankRequirement(), label: ' Diniyah ' }
  const changed = [{ ...same[1], minimum: '85' }, same[0], baru]
  const plan = planRequirementSync(original, changed)
  assert.deepEqual(
    plan.update.map((i) => i.id),
    [2],
  )
  assert.deepEqual(
    plan.create.map((i) => i.label),
    [' Diniyah '],
  )
  assert.equal(plan.reorder, true)
  assert.equal(requirementPayload(baru).label, 'Diniyah')
  assert.equal(requirementPayload(baru).minimum, null)

  assert.deepEqual(planRequirementSync(original, [same[1]]).remove, [1])
  assert.equal(planRequirementSync(original, [same[1]]).reorder, false)
})
