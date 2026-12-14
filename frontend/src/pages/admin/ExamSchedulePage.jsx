import { CalendarClock } from 'lucide-react'
import { useState } from 'react'
import { assessmentsApi } from '../../api/assessments'
import Alert from '../../components/Alert'
import Badge from '../../components/Badge'
import Button from '../../components/Button'
import EmptyState from '../../components/EmptyState'
import PageHeader from '../../components/PageHeader'
import SelectField from '../../components/SelectField'
import Spinner from '../../components/Spinner'
import TextField from '../../components/TextField'
import useFetch from '../../hooks/useFetch'
import useFormSubmit from '../../hooks/useFormSubmit'
import useGrades from '../../hooks/useGrades'
import { ALL } from '../../utils/academic'
import {
  EMPTY_SCHEDULE_FILTERS,
  filterSchedule,
  hasScheduleChange,
  schedulePayload,
  subjectNames,
} from '../../utils/examSchedule'
import { formatDate } from '../../utils/media'
import { fromDatetimeLocal } from '../../utils/tasks'

const EMPTY_FORM = { opens_at: '', due_at: '', duration_minutes: '', clearOpens: false }

/**
 * Jadwal Ujian (admin = panitia): atur jam dibuka, tenggat, dan durasi banyak asesmen sekaligus,
 * mis. semua SAS Matematika kelas X dibuka Senin 07.30. Guru tetap bisa mengubahnya di form asesmen.
 */
export default function ExamSchedulePage() {
  const assessments = useFetch(assessmentsApi.list, { ...ALL, ordering: 'due_at' })
  const { grades } = useGrades()
  const [filters, setFilters] = useState(EMPTY_SCHEDULE_FILTERS)
  const [selected, setSelected] = useState(() => new Set())
  const [form, setForm] = useState(EMPTY_FORM)
  const [message, setMessage] = useState('')

  const all = assessments.data?.results ?? []
  const shown = filterSchedule(all, filters)
  const allShownSelected = shown.length > 0 && shown.every((a) => selected.has(a.id))

  const setFilter = (name) => (event) => setFilters({ ...filters, [name]: event.target.value })
  const toggle = (id) => {
    const next = new Set(selected)
    if (next.has(id)) next.delete(id)
    else next.add(id)
    setSelected(next)
  }
  const toggleShown = () => {
    const next = new Set(selected)
    shown.forEach((a) => (allShownSelected ? next.delete(a.id) : next.add(a.id)))
    setSelected(next)
  }

  const { submit, submitting, errors, generalError } = useFormSubmit(async () => {
    setMessage('')
    const result = await assessmentsApi.schedule(
      schedulePayload([...selected], form, fromDatetimeLocal),
    )
    setMessage(`Jadwal ${result.updated} asesmen berhasil disimpan.`)
    setForm(EMPTY_FORM)
    assessments.reload()
  })
  const handleChange = (event) => {
    const { name, value, type, checked } = event.target
    setForm({ ...form, [name]: type === 'checkbox' ? checked : value })
  }

  return (
    <>
      <PageHeader
        title="Jadwal Ujian"
        description="Atur kapan asesmen (mis. SAS) mulai bisa dikerjakan siswa, tenggat, dan durasinya untuk banyak kelas sekaligus. Siswa baru bisa menekan Mulai setelah jam dibuka."
      />
      <Alert type="error">{assessments.error}</Alert>

      <section className="mb-4 grid gap-3 rounded-xl bg-white p-4 shadow-sm ring-1 ring-slate-200 sm:grid-cols-2 lg:grid-cols-4">
        <TextField
          label="Cari judul / kelas"
          type="search"
          value={filters.search}
          onChange={setFilter('search')}
          placeholder="mis. SAS"
        />
        <SelectField
          label="Tingkat"
          value={filters.grade}
          onChange={setFilter('grade')}
          options={[
            { value: '', label: 'Semua tingkat' },
            ...grades.map((g) => ({ value: g, label: g })),
          ]}
        />
        <SelectField
          label="Mata pelajaran"
          value={filters.subject}
          onChange={setFilter('subject')}
          options={[
            { value: '', label: 'Semua mapel' },
            ...subjectNames(all).map((name) => ({ value: name, label: name })),
          ]}
        />
        <SelectField
          label="Status"
          value={filters.status}
          onChange={setFilter('status')}
          options={[
            { value: '', label: 'Draf & terbit' },
            { value: 'draft', label: 'Draf' },
            { value: 'published', label: 'Terbit' },
          ]}
        />
      </section>

      <form
        onSubmit={submit}
        className="mb-4 space-y-3 rounded-xl bg-brand-50 p-4 ring-1 ring-brand-100"
      >
        <h2 className="flex items-center gap-2 font-semibold text-brand-900">
          <CalendarClock className="size-5" aria-hidden="true" />
          Atur jadwal untuk {selected.size} asesmen terpilih
        </h2>
        <div className="grid gap-3 sm:grid-cols-3">
          <TextField
            label="Dibuka mulai"
            name="opens_at"
            type="datetime-local"
            value={form.opens_at}
            onChange={handleChange}
            error={errors.opens_at}
            disabled={form.clearOpens}
          />
          <TextField
            label="Tenggat"
            name="due_at"
            type="datetime-local"
            value={form.due_at}
            onChange={handleChange}
            error={errors.due_at}
          />
          <TextField
            label="Durasi (menit)"
            name="duration_minutes"
            type="number"
            min={5}
            max={300}
            value={form.duration_minutes}
            onChange={handleChange}
            error={errors.duration_minutes}
          />
        </div>
        <label className="flex items-center gap-2 text-sm text-slate-700">
          <input
            type="checkbox"
            name="clearOpens"
            checked={form.clearOpens}
            onChange={handleChange}
            className="size-4 rounded border-slate-300"
          />
          Hapus jam dibuka (siswa langsung bisa mengerjakan begitu asesmen terbit)
        </label>
        <p className="text-xs text-slate-600">
          Isian yang dikosongkan tidak diubah. Mengubah durasi juga berlaku bagi siswa yang sedang
          mengerjakan.
        </p>
        <Alert type="error">{generalError || errors.detail || errors.assessments}</Alert>
        <Alert type="success">{message}</Alert>
        <Button
          type="submit"
          loading={submitting}
          disabled={!selected.size || !hasScheduleChange(form)}
        >
          Terapkan ke {selected.size} asesmen
        </Button>
      </form>

      {assessments.loading && !assessments.data ? (
        <div className="py-10 text-center text-brand-600">
          <Spinner />
        </div>
      ) : shown.length ? (
        <div className="overflow-x-auto rounded-xl bg-white shadow-sm ring-1 ring-slate-200">
          <table className="w-full text-left text-sm">
            <thead className="bg-slate-50 text-xs uppercase text-slate-500">
              <tr>
                <th className="px-3 py-2">
                  <input
                    type="checkbox"
                    checked={allShownSelected}
                    onChange={toggleShown}
                    aria-label="Pilih semua yang tampil"
                    className="size-4 rounded border-slate-300"
                  />
                </th>
                <th className="px-3 py-2">Asesmen</th>
                <th className="px-3 py-2">Kelas</th>
                <th className="px-3 py-2">Status</th>
                <th className="px-3 py-2">Dibuka mulai</th>
                <th className="px-3 py-2">Tenggat</th>
                <th className="px-3 py-2">Durasi</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {shown.map((a) => (
                <tr key={a.id} className={selected.has(a.id) ? 'bg-brand-50/50' : ''}>
                  <td className="px-3 py-2">
                    <input
                      type="checkbox"
                      checked={selected.has(a.id)}
                      onChange={() => toggle(a.id)}
                      aria-label={`Pilih ${a.title} ${a.classroom_name}`}
                      className="size-4 rounded border-slate-300"
                    />
                  </td>
                  <td className="px-3 py-2">
                    <span className="block font-medium text-slate-900">{a.title}</span>
                    <span className="text-xs text-slate-500">
                      {a.subject_name} · {a.question_count} soal
                    </span>
                  </td>
                  <td className="whitespace-nowrap px-3 py-2">{a.classroom_name}</td>
                  <td className="px-3 py-2">
                    <Badge color={a.is_published ? 'green' : 'gray'}>
                      {a.is_published ? 'Terbit' : 'Draf'}
                    </Badge>
                  </td>
                  <td className="whitespace-nowrap px-3 py-2">
                    {a.opens_at ? (
                      formatDate(a.opens_at)
                    ) : (
                      <span className="text-slate-400">Langsung</span>
                    )}
                  </td>
                  <td className="whitespace-nowrap px-3 py-2">{formatDate(a.due_at)}</td>
                  <td className="whitespace-nowrap px-3 py-2">
                    {a.duration_minutes ? `${a.duration_minutes} menit` : '-'}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : (
        <EmptyState title={all.length ? 'Tidak ada asesmen yang cocok' : 'Belum ada asesmen'}>
          <p className="mt-1 text-sm text-slate-500">
            Asesmen dibuat guru mapel di menu Sumatif Akhir Semester (SAS).
          </p>
        </EmptyState>
      )}
    </>
  )
}
