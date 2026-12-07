import { useState } from 'react'
import { reportsApi } from '../api/reports'
import Alert from '../components/Alert'
import { StatCard, StatGrid } from '../components/Dashboard'
import EmptyState from '../components/EmptyState'
import FileDownloadButton from '../components/FileDownloadButton'
import SelectField from '../components/SelectField'
import Spinner from '../components/Spinner'
import TextField from '../components/TextField'
import useFetch from '../hooks/useFetch'
import { matchGroup, recapCellClass, recapCellText } from '../utils/assessmentRecap'
import { formatScore } from '../utils/tasks'

function Loading() {
  return (
    <div className="py-10 text-center text-brand-600">
      <Spinner />
    </div>
  )
}

function Legend() {
  return (
    <p className="mb-3 text-xs text-slate-500">
      Nilai akhir skala 100 (lulus remedial dicatat sesuai KKM, ditandai R).{' '}
      <span className="font-semibold text-brand-700">Hijau</span> = tuntas,{' '}
      <span className="font-semibold text-amber-700">kuning</span> = remedial / esai belum dinilai,{' '}
      <span className="font-semibold text-red-600">merah</span> = belum tuntas, “-” = belum
      mengerjakan. Rata-rata hanya dari nilai yang sudah ada.
    </p>
  )
}

/** Rekap asesmen satu kelas: baris = siswa, kolom = setiap asesmen terbit (per mapel). */
export function ClassAssessmentRecap({ classroomId }) {
  const recap = useFetch(reportsApi.classroomAssessments, classroomId)
  if (recap.error) return <Alert type="error">{recap.error}</Alert>
  if (!recap.data) return <Loading />
  const { classroom, subjects, rows, summary, class_average } = recap.data
  const columns = subjects.flatMap((s) => s.assessments.map((a) => ({ subject: s, assessment: a })))
  const counts = Object.values(summary)
  const total = (key) => counts.reduce((sum, c) => sum + c[key], 0)

  return (
    <>
      <StatGrid>
        <StatCard label="Rata-rata kelas" value={formatScore(class_average)} tone="brand" />
        <StatCard label="Asesmen terbit" value={columns.length} hint={`${subjects.length} mapel`} />
        <StatCard
          label="Belum tuntas / remedial"
          value={total('failed') + total('remedial')}
          tone={total('failed') + total('remedial') ? 'red' : 'default'}
          hint="jumlah nilai di bawah KKM"
        />
        <StatCard
          label="Belum mengerjakan"
          value={total('not_submitted')}
          tone={total('not_submitted') ? 'amber' : 'default'}
          hint="jumlah siswa x asesmen"
        />
      </StatGrid>

      <div className="mb-3 flex flex-wrap items-center justify-between gap-3">
        <p className="text-sm text-slate-600">
          Wali kelas: <strong>{classroom.homeroom_teacher_name ?? '-'}</strong>
        </p>
        <FileDownloadButton
          fetchBlob={() => reportsApi.classroomAssessmentsXlsx(classroom.id)}
          filename={`Rekap Asesmen ${classroom.name}.xlsx`}
        >
          Unduh Excel
        </FileDownloadButton>
      </div>
      <Legend />

      {columns.length === 0 ? (
        <EmptyState title="Belum ada asesmen terbit di kelas ini" />
      ) : (
        <div className="overflow-x-auto rounded-xl bg-white shadow-sm ring-1 ring-slate-200">
          <table className="min-w-full divide-y divide-slate-200 text-sm">
            <thead className="bg-slate-50 text-xs font-semibold text-slate-500">
              <tr>
                <th rowSpan={2} className="sticky left-0 bg-slate-50 px-4 py-2 text-left">
                  Nama
                </th>
                {subjects.map((s) => (
                  <th
                    key={s.id}
                    colSpan={s.assessments.length + 1}
                    className="border-l border-slate-200 px-3 py-2 text-center"
                    title={s.name}
                  >
                    {s.code} · {s.name}
                  </th>
                ))}
                <th rowSpan={2} className="border-l border-slate-200 px-4 py-2 text-center">
                  Rata-rata
                </th>
              </tr>
              <tr>
                {subjects.map((s) => [
                  ...s.assessments.map((a, index) => (
                    <th
                      key={a.id}
                      className={`max-w-32 px-3 py-2 text-center font-normal ${index === 0 ? 'border-l border-slate-200' : ''}`}
                      title={`${a.title}${a.passing_score ? ` · KKM ${a.passing_score}` : ''}`}
                    >
                      <span className="line-clamp-2">{a.title}</span>
                      <span className="block text-slate-400">
                        {a.passing_score ? `KKM ${a.passing_score}` : 'tanpa KKM'}
                      </span>
                    </th>
                  )),
                  <th key={`avg-${s.id}`} className="px-3 py-2 text-center">
                    Rata-rata
                  </th>,
                ])}
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {rows.map((row) => (
                <tr key={row.student.id} className="hover:bg-slate-50">
                  <td className="sticky left-0 bg-white px-4 py-2 font-medium whitespace-nowrap text-slate-900">
                    {row.student.full_name}
                    {row.student.nis && (
                      <span className="block text-xs font-normal text-slate-500">
                        NIS {row.student.nis}
                      </span>
                    )}
                  </td>
                  {subjects.map((s) => [
                    ...s.assessments.map((a, index) => {
                      const cell = row.results[a.id]
                      return (
                        <td
                          key={a.id}
                          title={cell?.label}
                          className={`px-3 py-2 text-center ${recapCellClass(cell?.status)} ${index === 0 ? 'border-l border-slate-100' : ''}`}
                        >
                          {recapCellText(cell, formatScore)}
                          {cell?.passed_by_remedial && <sup className="ml-0.5">R</sup>}
                        </td>
                      )
                    }),
                    <td
                      key={`avg-${s.id}`}
                      className="bg-slate-50/60 px-3 py-2 text-center font-medium"
                    >
                      {formatScore(row.averages[s.id])}
                    </td>,
                  ])}
                  <td className="border-l border-slate-100 px-4 py-2 text-center font-semibold">
                    {formatScore(row.overall)}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </>
  )
}

function GroupDetail({ id }) {
  const recap = useFetch(reportsApi.assessmentGroup, id)
  const [open, setOpen] = useState(null) // id asesmen kelas yang daftar siswanya dibuka
  if (recap.error) return <Alert type="error">{recap.error}</Alert>
  if (!recap.data) return <Loading />
  const { title, subject_name, academic_year, classrooms, summary } = recap.data

  return (
    <>
      <StatGrid>
        <StatCard label="Rata-rata semua kelas" value={formatScore(summary.average)} tone="brand" />
        <StatCard
          label="Mengumpulkan"
          value={`${summary.submitted}/${summary.students}`}
          hint={`${classrooms.length} kelas`}
        />
        <StatCard label="Tuntas" value={summary.passed} tone="brand" />
        <StatCard
          label="Remedial / belum tuntas"
          value={summary.remedial + summary.failed}
          tone={summary.remedial + summary.failed ? 'red' : 'default'}
        />
      </StatGrid>
      <div className="mb-3 flex flex-wrap items-center justify-between gap-3">
        <p className="text-sm text-slate-600">
          <strong>{title}</strong> · {subject_name} · {academic_year}
        </p>
        <FileDownloadButton
          fetchBlob={() => reportsApi.assessmentGroupXlsx(id)}
          filename={`Rekap ${subject_name} - ${title}.xlsx`}
        >
          Unduh Excel
        </FileDownloadButton>
      </div>
      <div className="overflow-x-auto rounded-xl bg-white shadow-sm ring-1 ring-slate-200">
        <table className="min-w-full divide-y divide-slate-200 text-sm">
          <thead className="bg-slate-50 text-xs font-semibold text-slate-500">
            <tr>
              <th className="px-4 py-3 text-left">Kelas</th>
              <th className="px-3 py-3 text-center">KKM</th>
              <th className="px-3 py-3 text-center">Mengumpulkan</th>
              <th className="px-3 py-3 text-center">Tuntas</th>
              <th className="px-3 py-3 text-center">Remedial</th>
              <th className="px-3 py-3 text-center">Belum Tuntas</th>
              <th className="px-3 py-3 text-center">Esai Belum Dinilai</th>
              <th className="px-3 py-3 text-center">Rata-rata</th>
              <th className="px-3 py-3" />
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {classrooms.map((c) => {
              const s = c.summary
              const expanded = open === c.assessment
              return [
                <tr key={c.assessment} className="hover:bg-slate-50">
                  <td className="px-4 py-2 font-medium text-slate-900">{c.classroom.name}</td>
                  <td className="px-3 py-2 text-center">{c.passing_score ?? '-'}</td>
                  <td className="px-3 py-2 text-center">
                    {s.submitted}/{s.students}
                  </td>
                  <td className="px-3 py-2 text-center text-brand-700">{s.passed}</td>
                  <td className="px-3 py-2 text-center text-amber-700">{s.remedial}</td>
                  <td className="px-3 py-2 text-center text-red-600">{s.failed}</td>
                  <td className="px-3 py-2 text-center">{s.pending}</td>
                  <td className="px-3 py-2 text-center font-semibold">{formatScore(s.average)}</td>
                  <td className="px-3 py-2 text-right">
                    <button
                      type="button"
                      className="text-sm font-medium whitespace-nowrap text-brand-700 hover:underline"
                      aria-expanded={expanded}
                      onClick={() => setOpen(expanded ? null : c.assessment)}
                    >
                      {expanded ? 'Tutup' : 'Lihat siswa'}
                    </button>
                  </td>
                </tr>,
                expanded && (
                  <tr key={`${c.assessment}-students`}>
                    <td colSpan={9} className="bg-slate-50 px-4 py-3">
                      <ul className="grid gap-1 sm:grid-cols-2 lg:grid-cols-3">
                        {c.students.map((row) => (
                          <li
                            key={row.student.id}
                            className="flex items-center justify-between gap-2 rounded-lg bg-white px-3 py-1.5 ring-1 ring-slate-200"
                          >
                            <span className="truncate">{row.student.full_name}</span>
                            <span
                              className={`shrink-0 ${recapCellClass(row.status)}`}
                              title={row.label}
                            >
                              {recapCellText(row, formatScore)}
                              {row.passed_by_remedial && <sup className="ml-0.5">R</sup>}
                            </span>
                          </li>
                        ))}
                      </ul>
                    </td>
                  </tr>
                ),
              ]
            })}
          </tbody>
        </table>
      </div>
    </>
  )
}

/** Satu asesmen di semua kelas yang memakainya (hasil "Salin ke Kelas Lain"). Khusus admin. */
export function AssessmentGroupRecap() {
  const groups = useFetch(reportsApi.assessmentGroups)
  const [query, setQuery] = useState('')
  const [chosen, setChosen] = useState('')
  if (groups.error) return <Alert type="error">{groups.error}</Alert>
  if (!groups.data) return <Loading />
  if (groups.data.length === 0) {
    return (
      <EmptyState title="Belum ada asesmen terbit">
        Asesmen muncul di sini setelah guru menerbitkannya.
      </EmptyState>
    )
  }
  const shown = groups.data.filter((g) => matchGroup(g, query))
  const options = [
    { value: '', label: `- Pilih asesmen (${shown.length}) -` },
    ...shown.map((g) => ({
      value: g.assessment,
      label: `${g.title} · ${g.subject_name} · ${g.classrooms.length} kelas (${g.academic_year})`,
    })),
  ]

  return (
    <>
      <p className="mb-3 text-sm text-slate-600">
        Asesmen dengan mapel, judul, dan tahun ajaran yang sama di beberapa kelas (mis. hasil “Salin
        ke Kelas Lain”) digabung menjadi satu rekap.
      </p>
      <div className="mb-4 grid gap-3 sm:grid-cols-[minmax(0,16rem)_minmax(0,1fr)]">
        <TextField
          type="search"
          placeholder="Cari judul, mapel, kelas..."
          value={query}
          onChange={(event) => setQuery(event.target.value)}
          aria-label="Cari asesmen"
        />
        <SelectField
          value={chosen}
          onChange={(event) => setChosen(event.target.value)}
          options={options}
          aria-label="Pilih asesmen"
        />
      </div>
      {chosen ? (
        <GroupDetail key={chosen} id={chosen} />
      ) : (
        <EmptyState title="Pilih asesmen untuk melihat rekap semua kelasnya" />
      )}
    </>
  )
}
