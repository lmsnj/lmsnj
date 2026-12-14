import SelectField from '../../components/SelectField'
import TextField from '../../components/TextField'

/**
 * Panel penyaring Rekap Soal Guru & Rekap Peserta Ujian. `query` = hasil useRecapQuery,
 * `filters` = penyaring di browser (search, grades, subject, status), `statuses` = pilihan status.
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
      <fieldset>
        <legend className="mb-1 block text-sm font-medium text-slate-700">
          Tingkat yang ikut ujian
        </legend>
        <div className="flex flex-wrap gap-2">
          {grades.map((g) => {
            const checked = filters.grades.includes(g)
            return (
              <label
                key={g}
                className={`flex cursor-pointer items-center gap-1.5 rounded-lg px-3 py-2 text-sm ring-1 ${
                  checked
                    ? 'bg-brand-50 font-semibold text-brand-800 ring-brand-300'
                    : 'text-slate-600 ring-slate-300'
                }`}
              >
                <input
                  type="checkbox"
                  checked={checked}
                  onChange={() =>
                    setFilters({
                      ...filters,
                      grades: checked
                        ? filters.grades.filter((x) => x !== g)
                        : [...filters.grades, g],
                    })
                  }
                  className="size-4 rounded border-slate-300 text-brand-600"
                />
                Kelas {g}
              </label>
            )
          })}
        </div>
        <p className="mt-1 text-xs text-slate-500">
          {filters.grades.length
            ? 'Tingkat lain (mis. sedang prakerin) tidak dihitung. Pilihan diingat.'
            : 'Tidak ada yang dicentang = semua tingkat.'}
        </p>
      </fieldset>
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
