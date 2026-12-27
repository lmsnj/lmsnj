import { useState } from 'react'
import { studentsApi } from '../../../api/rapor'
import { usersApi } from '../../../api/users'
import FormModal from '../../../components/FormModal'
import SelectField from '../../../components/SelectField'
import TextAreaField from '../../../components/TextAreaField'
import TextField from '../../../components/TextField'
import useDebounce from '../../../hooks/useDebounce'
import useFetch from '../../../hooks/useFetch'
import useFormSubmit from '../../../hooks/useFormSubmit'
import { LEFT_STATUSES, STUDENT_SECTIONS, STUDENT_STATUSES } from '../../../utils/rapor'
import StudentPhotoCard from './StudentPhotoCard'

// Form 24 kolom DATA PESERTA DIDIK + akun siswa LMS (RPT-B01). Aturan isian dicek backend
// (NISN 10 angka & unik, nomor induk unik, tanggal, nomor telepon).

const GENDERS = [
  { value: '', label: '-' },
  { value: 'L', label: 'Laki-laki' },
  { value: 'P', label: 'Perempuan' },
]
const EMPTY = Object.fromEntries(
  STUDENT_SECTIONS.flatMap((s) => s.fields.map(([name]) => [name, ''])),
)
const loadAccounts = ({ search }) =>
  usersApi.list({ role: 'student', search, page_size: 20 }).then((data) => data.results ?? data)

function AccountPicker({ value, valueLabel, onChange, error }) {
  const [search, setSearch] = useState('')
  const term = useDebounce(search)
  const accounts = useFetch(loadAccounts, { search: term })
  const options = [
    { value: '', label: 'Belum terhubung' },
    ...(value ? [{ value: String(value), label: valueLabel || `Akun #${value}` }] : []),
    ...(accounts.data ?? [])
      .filter((u) => u.id !== value)
      .map((u) => ({ value: String(u.id), label: `${u.full_name} (${u.username})` })),
  ]
  return (
    <div className="grid gap-2 sm:grid-cols-2">
      <TextField
        label="Cari akun siswa LMS"
        placeholder="Nama / username / NIS"
        value={search}
        onChange={(e) => setSearch(e.target.value)}
      />
      <SelectField
        label="Akun siswa"
        value={value ? String(value) : ''}
        onChange={(e) => onChange(e.target.value ? Number(e.target.value) : null)}
        options={options}
        error={error}
      />
    </div>
  )
}

export default function StudentFormModal({ student, onClose, onSaved, onPhotoChange }) {
  const [form, setForm] = useState(() =>
    student
      ? Object.fromEntries(Object.entries({ ...EMPTY, ...student }).map(([k, v]) => [k, v ?? '']))
      : { ...EMPTY, status: 'aktif', entry_year: '', user: null },
  )
  const set = (name, value) => setForm((current) => ({ ...current, [name]: value }))

  const { submit, submitting, errors, generalError } = useFormSubmit(async () => {
    const data = {
      ...form,
      user: form.user || null,
      entry_year: form.entry_year || null,
      left_date: form.left_date || null,
    }
    delete data.history
    delete data.has_photo
    const saved = student
      ? await studentsApi.update(student.id, data)
      : await studentsApi.create(data)
    onSaved(saved, student ? 'Data siswa disimpan.' : 'Siswa ditambahkan ke buku induk.')
  })

  const renderField = ([name, label, type, hint]) => {
    const props = {
      label,
      hint,
      error: errors[name],
      value: form[name] ?? '',
      onChange: (e) => set(name, e.target.value),
    }
    if (type === 'textarea')
      return <TextAreaField key={name} {...props} rows={2} className="sm:col-span-2" />
    if (type === 'gender') return <SelectField key={name} {...props} options={GENDERS} />
    return (
      <TextField
        key={name}
        {...props}
        type={type ?? 'text'}
        min={type === 'number' ? 1 : undefined}
      />
    )
  }

  return (
    <FormModal
      size="lg"
      title={student ? `Ubah ${student.full_name}` : 'Tambah Siswa'}
      onClose={onClose}
      onSubmit={submit}
      submitting={submitting}
      error={generalError}
    >
      {student && <StudentPhotoCard student={student} onChange={onPhotoChange} />}
      {STUDENT_SECTIONS.map((section) => (
        <fieldset key={section.title} className="min-w-0">
          <legend className="mb-2 text-sm font-semibold text-brand-800">{section.title}</legend>
          <div className="grid gap-3 sm:grid-cols-2">{section.fields.map(renderField)}</div>
        </fieldset>
      ))}
      <fieldset className="min-w-0">
        <legend className="mb-2 text-sm font-semibold text-brand-800">Akun & Status</legend>
        <div className="space-y-3">
          <AccountPicker
            value={form.user}
            valueLabel={student?.user_name}
            onChange={(value) => set('user', value)}
            error={errors.user}
          />
          <div className="grid gap-3 sm:grid-cols-2">
            <TextField
              label="Tahun masuk (angkatan)"
              type="number"
              value={form.entry_year ?? ''}
              error={errors.entry_year}
              onChange={(e) => set('entry_year', e.target.value)}
            />
            <SelectField
              label="Status"
              value={form.status}
              onChange={(e) => set('status', e.target.value)}
              options={STUDENT_STATUSES}
            />
          </div>
          {LEFT_STATUSES.includes(form.status) && (
            <div className="grid gap-3 sm:grid-cols-2">
              <TextField
                label="Tanggal keluar"
                type="date"
                hint="Kosong = hari ini. Sejak semester ini siswa tidak tampil di nilai & leger."
                value={form.left_date ?? ''}
                error={errors.left_date}
                onChange={(e) => set('left_date', e.target.value)}
              />
              <TextField
                label="Keterangan"
                placeholder="Alasan / sekolah tujuan"
                value={form.left_note ?? ''}
                error={errors.left_note}
                onChange={(e) => set('left_note', e.target.value)}
              />
            </div>
          )}
        </div>
      </fieldset>
    </FormModal>
  )
}
