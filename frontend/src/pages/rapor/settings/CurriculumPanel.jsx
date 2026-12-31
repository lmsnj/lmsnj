import { Copy, Plus, Trash2, UserCheck } from 'lucide-react'
import { useState } from 'react'
import { curriculaApi } from '../../../api/rapor'
import Alert from '../../../components/Alert'
import Button from '../../../components/Button'
import CrudPanel from '../../../components/rapor/CrudPanel'
import { inputClass } from '../../../components/TextField'
import useFetch from '../../../hooks/useFetch'
import { getErrorMessage } from '../../../utils/errors'
import { weightsSummary, weightsTotal } from '../../../utils/rapor'
import StructureYearBar from './StructureYearBar'
import SubjectTeachersModal from './SubjectTeachersModal'

// Struktur kurikulum per tahun ajaran x jurusan x semester ke-n (RPT-A07, A09) + rumus bobot nilai dari asesmen LMS (RPT-C01).

const fieldClass = `${inputClass} ring-slate-300`

/** Komponen bobot: [{label, title_contains, weight}]; kosong = nilai diisi manual. */
function WeightsEditor({ value, onChange, error }) {
  const rows = value ?? []
  const update = (index, patch) =>
    onChange(rows.map((row, i) => (i === index ? { ...row, ...patch } : row)))
  const total = weightsTotal(rows)
  return (
    <div>
      <span className="mb-1 block text-sm font-medium text-slate-700">
        Rumus nilai dari asesmen LMS
      </span>
      <p className="mb-2 text-xs text-slate-500">
        Nilai akhir = rata-rata nilai asesmen terbit yang judulnya memuat kata di kolom "Judul
        berisi", dikalikan bobotnya. Kosongkan kata = semua asesmen semester itu. Tanpa komponen =
        nilai diisi manual.
      </p>
      <div className="space-y-2">
        {rows.map((row, index) => (
          <div key={index} className="flex flex-wrap items-center gap-2">
            <input
              aria-label="Label komponen"
              placeholder="Label, mis. SAS"
              value={row.label}
              onChange={(e) => update(index, { label: e.target.value })}
              className={`${fieldClass} max-w-36`}
            />
            <input
              aria-label="Judul asesmen berisi"
              placeholder="Judul berisi..."
              value={row.title_contains}
              onChange={(e) => update(index, { title_contains: e.target.value })}
              className={`${fieldClass} max-w-44`}
            />
            <input
              aria-label="Bobot persen"
              type="number"
              min={1}
              max={100}
              value={row.weight}
              onChange={(e) => update(index, { weight: Number(e.target.value) })}
              className={`${fieldClass} max-w-20`}
            />
            <span className="text-sm text-slate-500">%</span>
            <button
              type="button"
              onClick={() => onChange(rows.filter((_, i) => i !== index))}
              className="rounded-lg p-2 text-slate-400 hover:bg-red-50 hover:text-red-600"
              aria-label="Hapus komponen"
            >
              <Trash2 className="size-4" />
            </button>
          </div>
        ))}
      </div>
      <div className="mt-2 flex items-center gap-3">
        <Button
          size="sm"
          variant="secondary"
          onClick={() =>
            onChange([...rows, { label: '', title_contains: '', weight: rows.length ? 0 : 100 }])
          }
        >
          <Plus className="size-3.5" aria-hidden="true" /> Komponen
        </Button>
        {rows.length > 0 && (
          <span className={`text-sm ${total === 100 ? 'text-ok-700' : 'text-red-600'}`}>
            Total {total}%
          </span>
        )}
      </div>
      {error && <p className="mt-1 text-xs text-red-600">{error}</p>}
    </div>
  )
}

export default function CurriculumPanel({
  canEdit: allowed,
  options,
  programs,
  subjectGroups,
  semesters,
}) {
  const [filter, setFilter] = useState({
    academic_year: '',
    program: '',
    semester_number: '1',
  })
  const [version, setVersion] = useState(0) // naik setelah salin tahun: tabel dimuat ulang
  const [copyFrom, setCopyFrom] = useState('')
  const [assigning, setAssigning] = useState(false)
  const program = filter.program || (programs?.[0] ? String(programs[0].id) : '')
  const years = useFetch(curriculaApi.years, { ...filter, program })
  const year = filter.academic_year || years.data?.default || ''
  const params = { program, semester_number: filter.semester_number, academic_year: year }
  // selama pilihan baru dimuat, tombol ubah disembunyikan (status kunci belum diketahui)
  const canEdit = allowed && Boolean(year) && !years.loading && !years.data?.locked_by.length

  const copy = async (reload, notify) => {
    try {
      const { copied } = await curriculaApi.copySemester({
        program,
        academic_year: year,
        from_semester: Number(copyFrom),
        to_semester: Number(filter.semester_number),
      })
      reload()
      notify(`${copied} mapel disalin.`)
    } catch (err) {
      notify(getErrorMessage(err))
    }
  }

  const subjectOptions = [
    { value: '', label: 'Pilih mapel...' },
    ...(options?.subjects ?? []).map((s) => ({
      value: String(s.id),
      label: `${s.name} (${s.code})`,
    })),
  ]
  const groupOptions = [
    { value: '', label: 'Pilih kelompok...' },
    ...(subjectGroups ?? []).map((g) => ({ value: String(g.id), label: g.name })),
  ]
  const teacherOptions = [
    { value: '', label: 'Ikut guru pengampu di kelas LMS' },
    ...(options?.teachers ?? []).map((t) => ({ value: String(t.id), label: t.full_name })),
  ]

  return (
    <div className="space-y-3">
      <StructureYearBar
        info={years.data}
        filter={filter}
        onFilter={setFilter}
        program={program}
        programs={programs}
        semesters={semesters}
        canEdit={allowed}
        onCopied={() => {
          years.reload()
          setVersion((v) => v + 1)
        }}
      />
      <Alert type="error">{years.error}</Alert>
      {allowed && (
        <Button size="sm" variant="secondary" onClick={() => setAssigning(true)}>
          <UserCheck className="size-4" aria-hidden="true" /> Guru per Mapel (semua jurusan)
        </Button>
      )}
      {assigning && (
        <SubjectTeachersModal
          teachers={options?.teachers ?? []}
          onClose={() => setAssigning(false)}
          onSaved={() => setVersion((v) => v + 1)}
        />
      )}
      {!program ? (
        <p className="rounded-xl bg-white p-6 text-center text-sm text-slate-500 ring-1 ring-slate-200">
          Tambahkan program keahlian terlebih dahulu.
        </p>
      ) : !year ? (
        years.data && (
          <p className="rounded-xl bg-white p-6 text-center text-sm text-slate-500 ring-1 ring-slate-200">
            Tambahkan tahun ajaran terlebih dahulu (bagian Tahun Ajaran &amp; Semester).
          </p>
        )
      ) : (
        <CrudPanel
          key={`${year}-${program}-${filter.semester_number}-${version}`}
          title={`Struktur Kurikulum ${year}`}
          description="Berlaku untuk semua kelas jurusan ini. Mapel yang hanya tidak diajarkan di satu kelas dikeluarkan lewat Leger > Atur Mapel."
          api={curriculaApi}
          params={params}
          canEdit={canEdit}
          emptyForm={{
            program,
            academic_year: year,
            semester_number: Number(filter.semester_number),
            subject: '',
            subject_group: '',
            leger_code: '',
            order: 0,
            teacher: '',
            weights: [],
          }}
          toForm={(row) => ({
            ...row,
            subject: String(row.subject),
            subject_group: String(row.subject_group),
            teacher: row.teacher ? String(row.teacher) : '',
          })}
          deleteMessage={(row) => `${row.subject_name} dihapus dari struktur semester ini.`}
          fields={[
            { name: 'subject', label: 'Mapel', type: 'select', options: subjectOptions },
            {
              name: 'subject_group',
              label: 'Kelompok mapel',
              type: 'select',
              options: groupOptions,
            },
            {
              name: 'leger_code',
              label: 'Singkatan di leger',
              hint: 'Judul kolom mapel di leger.',
            },
            { name: 'order', label: 'Urutan dalam kelompok', type: 'number', min: 0 },
            {
              name: 'teacher',
              label: 'Guru pengampu',
              hint: 'Dipakai untuk kelas yang belum punya pengampu mapel ini di LMS.',
              type: 'select',
              nullable: true,
              options: teacherOptions,
            },
            {
              name: 'weights',
              type: 'custom',
              render: (form, setValue, errors) => (
                <WeightsEditor
                  value={form.weights}
                  onChange={(value) => setValue('weights', value)}
                  error={errors.weights}
                />
              ),
            },
          ]}
          headerActions={(reload, notify) =>
            canEdit ? (
              <div className="flex items-center gap-2">
                <select
                  aria-label="Salin dari semester"
                  value={copyFrom}
                  onChange={(e) => setCopyFrom(e.target.value)}
                  className={`${fieldClass} max-w-44`}
                >
                  <option value="">Salin dari semester...</option>
                  {semesters
                    .filter((n) => String(n) !== filter.semester_number)
                    .map((n) => (
                      <option key={n} value={n}>
                        Semester {n}
                      </option>
                    ))}
                </select>
                <Button
                  size="sm"
                  variant="secondary"
                  disabled={!copyFrom}
                  onClick={() => copy(reload, notify)}
                >
                  <Copy className="size-3.5" aria-hidden="true" /> Salin
                </Button>
              </div>
            ) : null
          }
          columns={[
            { header: 'Kelompok', cell: (row) => row.subject_group_name },
            { header: 'Urutan', cell: (row) => row.order },
            {
              header: 'Mapel',
              cell: (row) => <span className="font-medium">{row.subject_name}</span>,
            },
            { header: 'Leger', cell: (row) => row.leger_code || '-' },
            { header: 'Guru', cell: (row) => row.teacher_name || 'Ikut kelas LMS' },
            { header: 'Rumus nilai', cell: (row) => weightsSummary(row.weights) },
          ]}
        />
      )}
    </div>
  )
}
