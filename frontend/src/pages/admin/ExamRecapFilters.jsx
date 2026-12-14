import SelectField from '../../components/SelectField'
import TextField from '../../components/TextField'

/**
 * Panel penyaring Rekap Soal Guru & Rekap Peserta Ujian. `query` = hasil useRecapQuery,
 * `filters` = penyaring di browser (search, grade, subject, status), `statuses` = pilihan status.
 */
export default function ExamRecapFilters({
  query,
  data,
  filters,
  setFilters,
  grades,
  subjects,
  statuses,
  searchLabel,
}) {
  const setFilter = (name) => (event) => setFilters({ ...filters, [name]: event.target.value })
  return (
    <section className="mb-4 grid gap-3 rounded-xl bg-white p-4 shadow-sm ring-1 ring-slate-200 sm:grid-cols-2 lg:grid-cols-3">
      <TextField
        label="Judul asesmen mengandung"
        type="search"
        value={query.keyword}
        onChange={(event) => query.setKeyword(event.target.value)}
        placeholder="mis. SAS"
        hint="Kosong = semua asesmen"
      />
      <SelectField
        label="Tahun ajaran"
        value={query.year || data?.academic_year || ''}
        onChange={(event) => query.setYear(event.target.value)}
        options={(data?.years ?? []).map((y) => ({ value: y, label: y }))}
      />
      <TextField
        label={searchLabel}
        type="search"
        value={filters.search}
        onChange={setFilter('search')}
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
          ...subjects.map((name) => ({ value: name, label: name })),
        ]}
      />
      <SelectField
        label="Status"
        value={filters.status}
        onChange={setFilter('status')}
        options={statuses}
      />
    </section>
  )
}
