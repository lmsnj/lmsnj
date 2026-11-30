import { RotateCcw } from 'lucide-react'
import Button from '../../components/Button'
import { inputClass } from '../../components/TextField'
import { EMPTY_FILTERS, PERIODS } from '../../utils/monitoring'

const fieldClass = `${inputClass} ring-slate-300`

function Select({ label, value, onChange, options, placeholder }) {
  return (
    <label className="text-sm text-slate-600">
      <span className="mb-1 block font-medium">{label}</span>
      <select value={value} onChange={(e) => onChange(e.target.value)} className={fieldClass}>
        <option value="">{placeholder}</option>
        {options.map((option) => (
          <option key={option.value} value={option.value}>
            {option.label}
          </option>
        ))}
      </select>
    </label>
  )
}

// Penyaring semua tab Monitoring: periode (minggu/bulan/semester/rentang), jurusan, kategori, kelas, guru.
export default function MonitoringFilters({ filters, onChange, options, defaultPeriod }) {
  const set = (key) => (value) => onChange({ ...filters, [key]: value })
  const periodValue = filters.period || defaultPeriod || ''
  const classrooms = (options?.classrooms ?? []).filter(
    (c) => !filters.major || c.major === filters.major,
  )
  return (
    <div className="mb-6 rounded-xl bg-white p-4 shadow-sm ring-1 ring-slate-200">
      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
        <label className="text-sm text-slate-600">
          <span className="mb-1 block font-medium">Periode</span>
          <select
            value={periodValue}
            onChange={(e) => set('period')(e.target.value)}
            className={fieldClass}
          >
            {PERIODS.map((period) => (
              <option key={period.value} value={period.value}>
                {period.label}
              </option>
            ))}
          </select>
        </label>
        <Select
          label="Jurusan"
          value={filters.major}
          onChange={(major) => onChange({ ...filters, major, classroom: '' })}
          placeholder="Semua jurusan"
          options={(options?.majors ?? []).map((major) => ({ value: major, label: major }))}
        />
        <Select
          label="Kategori mapel"
          value={filters.category}
          onChange={set('category')}
          placeholder="Semua kategori"
          options={(options?.categories ?? []).map((c) => ({ value: String(c.id), label: c.name }))}
        />
        <Select
          label="Kelas"
          value={filters.classroom}
          onChange={set('classroom')}
          placeholder="Semua kelas"
          options={classrooms.map((c) => ({ value: String(c.id), label: c.name }))}
        />
        <Select
          label="Guru"
          value={filters.teacher}
          onChange={set('teacher')}
          placeholder="Semua guru"
          options={(options?.teachers ?? []).map((t) => ({
            value: String(t.id),
            label: t.full_name,
          }))}
        />
      </div>
      {periodValue === 'rentang' && (
        <div className="mt-3 flex flex-wrap items-end gap-3">
          <label className="text-sm text-slate-600">
            <span className="mb-1 block font-medium">Dari tanggal</span>
            <input
              type="date"
              value={filters.date_from}
              onChange={(e) => set('date_from')(e.target.value)}
              className={fieldClass}
            />
          </label>
          <label className="text-sm text-slate-600">
            <span className="mb-1 block font-medium">Sampai tanggal</span>
            <input
              type="date"
              value={filters.date_to}
              onChange={(e) => set('date_to')(e.target.value)}
              className={fieldClass}
            />
          </label>
        </div>
      )}
      <div className="mt-3 flex justify-end">
        <Button size="sm" variant="ghost" onClick={() => onChange(EMPTY_FILTERS)}>
          <RotateCcw className="size-3.5" aria-hidden="true" /> Atur ulang penyaring
        </Button>
      </div>
    </div>
  )
}
