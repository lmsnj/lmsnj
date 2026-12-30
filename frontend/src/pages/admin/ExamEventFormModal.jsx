import { ArrowDown, ArrowUp, X } from 'lucide-react'
import { useState } from 'react'
import { examRequirementsApi, examsApi } from '../../api/exams'
import { usersApi } from '../../api/users'
import Button from '../../components/Button'
import FormModal from '../../components/FormModal'
import TextAreaField from '../../components/TextAreaField'
import TextField, { inputClass } from '../../components/TextField'
import useFetch from '../../hooks/useFetch'
import useFormSubmit from '../../hooks/useFormSubmit'
import { getFieldErrors } from '../../utils/errors'
import { RequirementFields } from './ExamRequirementsPanel'
import useSetting from '../../hooks/useSetting'
import { periodOptions } from '../../utils/payments'
import useGrades from '../../hooks/useGrades'
import { currentAcademicYear } from '../../utils/academic'
import {
  blankRequirement,
  eventToForm,
  formToPayload,
  planRequirementSync,
  requirementPayload,
  requirementToForm,
  TEACHER_QUERY,
  toggleAutoRequirement,
  unusedAutoRequirements,
  usedAutoRequirements,
} from '../../utils/exams'

function Checkbox({ label, hint, checked, onChange }) {
  return (
    <label className="flex items-start gap-2 text-sm text-slate-700">
      <input
        type="checkbox"
        checked={checked}
        onChange={(event) => onChange(event.target.checked)}
        className="mt-0.5 size-4 rounded text-brand-600"
      />
      <span>
        {label}
        {hint && <span className="block text-xs text-slate-500">{hint}</span>}
      </span>
    </label>
  )
}

function Section({ title, hint, children }) {
  return (
    <fieldset className="space-y-3 rounded-xl p-4 ring-1 ring-slate-200">
      <legend className="px-1 text-sm font-semibold text-slate-900">{title}</legend>
      {hint && <p className="text-xs text-slate-500">{hint}</p>}
      {children}
    </fieldset>
  )
}

// Tambah/ubah acara ujian beserta syarat kartu ujiannya (khusus admin).
export default function ExamEventFormModal({ event, onClose, onSaved }) {
  const { grades } = useGrades()
  const paymentPeriod = useSetting('pembayaran.periode')
  const [form, setForm] = useState(() => eventToForm(event, currentAcademicYear()))
  // Syarat tambahan (diisi petugas): daftar dari API saat form dibuka + isian form sekarang.
  const loaded = useFetch(
    (id) => (id ? examRequirementsApi.list(id) : Promise.resolve([])),
    event?.id ?? null,
  )
  const [original, setOriginal] = useState(null)
  const [custom, setCustom] = useState([])
  const [customErrors, setCustomErrors] = useState({})
  const teachers = useFetch(usersApi.list, TEACHER_QUERY)
  // Isi daftar sekali saat data pertama tiba (pola "ubah state saat render" dari dokumentasi React).
  if (loaded.data && original === null) {
    setOriginal(loaded.data)
    setCustom(loaded.data.map(requirementToForm))
  }

  // Simpan syarat tambahan setelah acara tersimpan: hapus, ubah, tambah, lalu urutan.
  const syncRequirements = async (eventId) => {
    const plan = planRequirementSync(original ?? [], custom)
    const failed = {}
    for (const id of plan.remove) await examRequirementsApi.remove(id)
    const items = [...custom]
    for (const [index, item] of items.entries()) {
      const isNew = plan.create.includes(item)
      if (!isNew && !plan.update.includes(item)) continue
      try {
        const saved = isNew
          ? await examRequirementsApi.create({ ...requirementPayload(item), event: eventId })
          : await examRequirementsApi.update(item.id, requirementPayload(item))
        items[index] = { ...requirementToForm(saved), _key: item._key }
      } catch (err) {
        failed[item._key] = getFieldErrors(err)
      }
    }
    if (plan.reorder && Object.keys(failed).length === 0) {
      await examRequirementsApi.reorder(
        eventId,
        items.map((item) => item.id),
      )
    }
    // Yang sudah tersimpan dicatat agar simpan ulang tidak membuat syarat ganda.
    setOriginal(items.filter((item) => item.id))
    setCustom(items)
    setCustomErrors(failed)
    if (Object.keys(failed).length) {
      const detail =
        'Acara tersimpan, tetapi ada syarat tambahan yang perlu diperbaiki (lihat tanda merah).'
      throw { response: { data: { detail } } }
    }
  }

  const { submit, submitting, errors, generalError } = useFormSubmit(async () => {
    const payload = formToPayload(form)
    const saved = event ? await examsApi.update(event.id, payload) : await examsApi.create(payload)
    await syncRequirements(saved.id)
    onSaved(saved, Boolean(event))
  })
  const changeCustom = (key, next) =>
    setCustom(custom.map((item) => (item._key === key ? next : item)))
  const removeCustom = (item) => {
    const question = `Hapus syarat "${item.label || 'baru'}"? ${item.result_count} isian siswa ikut terhapus saat disimpan.`
    if (item.result_count > 0 && !window.confirm(question)) return
    setCustom(custom.filter((other) => other._key !== item._key))
  }
  const moveCustom = (index, step) => {
    const next = [...custom]
    ;[next[index], next[index + step]] = [next[index + step], next[index]]
    setCustom(next)
  }
  const addRequirement = (value) => {
    if (value === 'custom') setCustom([...custom, blankRequirement()])
    else if (value) setForm(toggleAutoRequirement(form, value, true))
  }

  const set = (name, value) => setForm({ ...form, [name]: value })
  const used = usedAutoRequirements(form)
  const unused = unusedAutoRequirements(form)
  const handleChange = (e) => set(e.target.name, e.target.value)
  const toggleGrade = (grade) =>
    set(
      'grades',
      form.grades.includes(grade)
        ? form.grades.filter((g) => g !== grade)
        : [...form.grades, grade],
    )

  return (
    <FormModal
      title={event ? 'Ubah Acara Ujian' : 'Tambah Acara Ujian'}
      onClose={onClose}
      onSubmit={submit}
      submitting={submitting}
      error={generalError}
    >
      <TextField
        label="Nama acara"
        name="name"
        value={form.name}
        onChange={handleChange}
        error={errors.name}
        placeholder="Penilaian Akhir Semester Ganjil 2026/2027"
        required
      />
      <div className="grid gap-4 sm:grid-cols-3">
        <TextField
          label="Tahun ajaran"
          name="academic_year"
          value={form.academic_year}
          onChange={handleChange}
          error={errors.academic_year}
          placeholder="2026/2027"
          required
        />
        <TextField
          label="Mulai ujian"
          type="date"
          name="exam_start"
          value={form.exam_start}
          onChange={handleChange}
          error={errors.exam_start}
          required
        />
        <TextField
          label="Selesai ujian"
          type="date"
          name="exam_end"
          value={form.exam_end}
          onChange={handleChange}
          error={errors.exam_end}
        />
      </div>

      <div>
        <p className="mb-1 text-sm font-medium text-slate-700">Tingkat yang ikut</p>
        <div className="flex flex-wrap gap-2">
          {grades.map((grade) => (
            <label
              key={grade}
              className={`cursor-pointer rounded-lg px-3 py-1.5 text-sm font-medium ring-1 ${
                form.grades.includes(grade)
                  ? 'bg-brand-600 text-white ring-brand-600'
                  : 'bg-white text-slate-700 ring-slate-300 hover:bg-slate-50'
              }`}
            >
              <input
                type="checkbox"
                className="sr-only"
                checked={form.grades.includes(grade)}
                onChange={() => toggleGrade(grade)}
              />
              Kelas {grade}
            </label>
          ))}
        </div>
        {errors.grades ? (
          <p className="mt-1 text-xs text-red-600">{errors.grades}</p>
        ) : (
          <p className="mt-1 text-xs text-slate-500">Tidak memilih = semua tingkat ikut.</p>
        )}
      </div>

      <Section
        title="Syarat kartu ujian"
        hint="Tambah hanya syarat yang dipakai. Syarat otomatis dihitung dari data LMS (data yang belum ada dianggap memenuhi); syarat yang diisi petugas dianggap belum memenuhi sampai diisi."
      >
        {used.length === 0 && custom.length === 0 && (
          <p className="text-sm text-slate-500">Belum ada syarat: semua siswa mendapat kartu.</p>
        )}
        {used.length > 0 && (
          <p className="text-xs font-semibold tracking-wide text-slate-500 uppercase">
            Otomatis (dari data LMS)
          </p>
        )}
        <ul className="space-y-3">
          {used.map((requirement) => (
            <li key={requirement.key} className="rounded-lg bg-slate-50 p-3 ring-1 ring-slate-200">
              <div className="flex items-start gap-3">
                <div className="min-w-0 flex-1">
                  <p className="text-sm font-medium text-slate-900">{requirement.label}</p>
                  <p className="text-xs text-slate-500">{requirement.hint}</p>
                </div>
                {requirement.key === 'paid_months' && (
                  <select
                    aria-label={requirement.label}
                    value={form[requirement.field]}
                    onChange={(e) => set(requirement.field, e.target.value)}
                    className={`${inputClass} w-auto ring-slate-300`}
                  >
                    {periodOptions(paymentPeriod, Number(form[requirement.field]))
                      .filter((o) => o.value > 0 || form[requirement.field] === '0')
                      .map((option) => (
                        <option key={option.value} value={option.value}>
                          {option.label}
                        </option>
                      ))}
                  </select>
                )}
                {requirement.max !== null && requirement.key !== 'paid_months' && (
                  <label className="flex items-center gap-1.5 text-sm text-slate-600">
                    min.
                    <input
                      type="number"
                      min={0}
                      max={requirement.max}
                      required
                      aria-label={`Batas minimal ${requirement.label}`}
                      value={form[requirement.field]}
                      onChange={(e) => set(requirement.field, e.target.value)}
                      className={`${inputClass} w-20 ${errors[requirement.field] ? 'ring-red-400' : 'ring-slate-300'}`}
                    />
                    {requirement.unit}
                  </label>
                )}
                <Button
                  variant="ghost"
                  size="sm"
                  onClick={() => setForm(toggleAutoRequirement(form, requirement.key, false))}
                  title="Hapus syarat"
                >
                  <X className="size-4" aria-hidden="true" />
                  <span className="sr-only">Hapus syarat {requirement.label}</span>
                </Button>
              </div>
              {errors[requirement.field] && (
                <p className="mt-1 text-xs text-red-600">{errors[requirement.field]}</p>
              )}
              {requirement.key === 'attendance' && (
                <div className="mt-2">
                  <Checkbox
                    label="Sakit dan Izin dihitung hadir"
                    checked={form.count_excused}
                    onChange={(value) => set('count_excused', value)}
                  />
                </div>
              )}
            </li>
          ))}
        </ul>
        {custom.length > 0 && (
          <p className="text-xs font-semibold tracking-wide text-slate-500 uppercase">
            Diisi petugas / wali kelas
          </p>
        )}
        {loaded.loading && event && original === null && (
          <p className="text-sm text-slate-500">Memuat syarat tambahan…</p>
        )}
        <ul className="space-y-3">
          {custom.map((item, index) => (
            <li key={item._key} className="rounded-lg bg-amber-50/60 p-3 ring-1 ring-amber-200">
              <div className="mb-2 flex items-center justify-between gap-2">
                <p className="text-sm font-medium text-slate-900">
                  {item.label.trim() || 'Syarat baru'}
                  {item.result_count > 0 && (
                    <span className="ml-2 text-xs font-normal text-slate-500">
                      {item.result_count} isian siswa
                    </span>
                  )}
                </p>
                <div className="flex items-center">
                  <Button
                    variant="ghost"
                    size="sm"
                    disabled={index === 0}
                    onClick={() => moveCustom(index, -1)}
                    title="Naikkan"
                  >
                    <ArrowUp className="size-4" aria-hidden="true" />
                    <span className="sr-only">Naikkan</span>
                  </Button>
                  <Button
                    variant="ghost"
                    size="sm"
                    disabled={index === custom.length - 1}
                    onClick={() => moveCustom(index, 1)}
                    title="Turunkan"
                  >
                    <ArrowDown className="size-4" aria-hidden="true" />
                    <span className="sr-only">Turunkan</span>
                  </Button>
                  <Button
                    variant="ghost"
                    size="sm"
                    onClick={() => removeCustom(item)}
                    title="Hapus syarat"
                  >
                    <X className="size-4" aria-hidden="true" />
                    <span className="sr-only">Hapus syarat {item.label}</span>
                  </Button>
                </div>
              </div>
              <RequirementFields
                form={item}
                onChange={(next) => changeCustom(item._key, next)}
                errors={customErrors[item._key]}
                teachers={teachers.data?.results ?? []}
                loadingTeachers={teachers.loading && !teachers.data}
              />
            </li>
          ))}
        </ul>
        <select
          aria-label="Tambah syarat"
          value=""
          onChange={(e) => addRequirement(e.target.value)}
          className={`${inputClass} ring-slate-300 sm:max-w-sm`}
        >
          <option value="">+ Tambah syarat…</option>
          <option value="custom">Syarat lain, diisi petugas (centang / angka)</option>
          {unused.length > 0 && (
            <optgroup label="Syarat otomatis">
              {unused.map((requirement) => (
                <option key={requirement.key} value={requirement.key}>
                  {requirement.label}
                </option>
              ))}
            </optgroup>
          )}
        </select>
      </Section>

      <Section
        title="Periode hitung (opsional)"
        hint="Presensi dan tugas yang dihitung hanya dalam rentang ini. Kosong = sepanjang tahun ajaran."
      >
        <div className="grid gap-4 sm:grid-cols-2">
          <TextField
            label="Dari tanggal"
            type="date"
            name="period_start"
            value={form.period_start}
            onChange={handleChange}
            error={errors.period_start}
          />
          <TextField
            label="Sampai tanggal"
            type="date"
            name="period_end"
            value={form.period_end}
            onChange={handleChange}
            error={errors.period_end}
          />
        </div>
      </Section>

      <Section title="Isi kartu">
        <div className="grid gap-4 sm:grid-cols-2">
          <TextField
            label="Jabatan penanda tangan"
            name="signer_title"
            value={form.signer_title}
            onChange={handleChange}
            error={errors.signer_title}
            placeholder="Kepala Sekolah"
          />
          <TextField
            label="Nama penanda tangan"
            name="signer_name"
            value={form.signer_name}
            onChange={handleChange}
            error={errors.signer_name}
          />
        </div>
        <TextAreaField
          label="Catatan di kartu"
          name="card_note"
          rows={2}
          value={form.card_note}
          onChange={handleChange}
          error={errors.card_note}
          placeholder="Kartu wajib dibawa selama ujian berlangsung."
        />
      </Section>
    </FormModal>
  )
}
