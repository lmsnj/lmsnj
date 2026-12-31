import { FileSpreadsheet, ListChecks, Printer } from 'lucide-react'
import { Fragment, useState } from 'react'
import { gradesApi, legerApi } from '../../../api/rapor'
import Alert from '../../../components/Alert'
import Button from '../../../components/Button'
import SelectField from '../../../components/SelectField'
import Spinner from '../../../components/Spinner'
import useFetch from '../../../hooks/useFetch'
import { getErrorMessage } from '../../../utils/errors'
import { saveBlob } from '../../../utils/media'
import {
  compareCell,
  formatAverage,
  formatDiff,
  LEGER_MODES,
  noGroupsHint,
  termLabel,
} from '../../../utils/rapor'
import ClassSubjectsModal from './ClassSubjectsModal'
import OfficialGradeModal from './OfficialGradeModal'

// Leger semester per rombel (RPT-F01): baca saja; ekspor xlsx bertata letak sama dengan LEGER SMT lama.
// Hanya untuk yang melihat semua mapel rombel (pengelola rapor, Kepala Sekolah/Waka, wali kelasnya).
// Dua versi nilai (RPT-I03): tampilan Resmi / Murni / Berdampingan (selisih + sel berbeda ditandai). Di mode
// Berdampingan, Waka Kurikulum / admin bisa mengklik sel untuk mengubah nilai resmi secara manual.

const loadLeger = ({ class_group, term, versi }) =>
  class_group ? legerApi.get({ class_group, term, versi }) : Promise.resolve(null)

function ModeSwitch({ mode, onChange }) {
  return (
    <div
      role="group"
      aria-label="Tampilan nilai"
      className="inline-flex rounded-lg ring-1 ring-slate-300"
    >
      {Object.entries(LEGER_MODES).map(([value, label]) => (
        <button
          key={value}
          type="button"
          aria-pressed={mode === value}
          onClick={() => onChange(value)}
          className={`px-3 py-1.5 text-sm font-medium first:rounded-l-lg last:rounded-r-lg ${
            mode === value ? 'bg-brand-600 text-white' : 'bg-white text-slate-600 hover:bg-slate-50'
          }`}
        >
          {label}
        </button>
      ))}
    </div>
  )
}

function BothCell({ cell }) {
  const info = compareCell(cell)
  if (info.pure === null && info.official === null) return null
  return (
    <span className="inline-flex flex-col items-center leading-tight">
      <span className="whitespace-nowrap">
        <span className="text-slate-500">{info.pure ?? '-'}</span>
        {info.differs && (
          <>
            <span aria-hidden="true" className="text-slate-400">
              {' → '}
            </span>
            <span className="font-semibold text-slate-900">{info.official ?? '-'}</span>
          </>
        )}
      </span>
      {(info.diff || info.manual) && (
        <span className="text-[10px] text-amber-700">
          {formatDiff(info.diff)}
          {info.manual && ' manual'}
          {info.stale && ' ⚠'}
        </span>
      )}
    </span>
  )
}

export default function LegerTab({ access }) {
  const [mode, setMode] = useState('resmi')
  const [editing, setEditing] = useState(null)
  const [choosing, setChoosing] = useState(false)
  const canOverride = Boolean(access?.curriculum)
  const [selection, setSelection] = useState({ term: '', class_group: '' })
  const groups = useFetch(gradesApi.classGroups, selection.term ? { term: selection.term } : null)
  const options = (groups.data?.class_groups ?? []).filter((g) => g.access === 'all')
  const classGroup = selection.class_group || String(options[0]?.id ?? '')
  const term = selection.term || String(groups.data?.term ?? '')
  const versi = mode === 'murni' ? 'murni' : 'resmi'
  const leger = useFetch(loadLeger, { class_group: classGroup, term, versi })
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const data = leger.data
  const curricula = (data?.groups ?? []).flatMap((g) => g.curricula)

  // Ekspor e-Rapor/Dapodik selalu nilai resmi; salinan murni diberi nama & judul "internal".
  const download = async (exportVersion) => {
    setBusy(exportVersion)
    setError('')
    try {
      const blob = await legerApi.export({ class_group: classGroup, term, versi: exportVersion })
      const url = URL.createObjectURL(blob)
      const suffix = exportVersion === 'murni' ? '_MURNI_INTERNAL' : ''
      saveBlob(url, `LEGER_SMT_${data.semester_number}_${data.class_group.name}${suffix}.xlsx`)
      URL.revokeObjectURL(url)
    } catch (err) {
      setError(getErrorMessage(err))
    } finally {
      setBusy(false)
    }
  }

  if (groups.error) return <Alert type="error">{groups.error}</Alert>
  if (!groups.data)
    return (
      <div className="py-16 text-center text-brand-600">
        <Spinner className="size-8" />
      </div>
    )
  if (!groups.data.terms.length)
    return (
      <Alert type="warning">
        Belum ada tahun ajaran & semester (Pengaturan &gt; Tahun Ajaran & Semester).
      </Alert>
    )

  return (
    <section className="space-y-4">
      <Alert type="info">{noGroupsHint(groups.data)}</Alert>
      <div className="flex flex-wrap items-end gap-3 rounded-xl bg-white p-4 shadow-sm ring-1 ring-slate-200">
        <SelectField
          label="Semester"
          value={term}
          onChange={(e) => setSelection({ term: e.target.value, class_group: '' })}
          options={groups.data.terms.map((t) => ({
            value: String(t.id),
            label: `${termLabel(t)}${t.is_active ? ' (aktif)' : ''}`,
          }))}
        />
        <SelectField
          label="Rombel"
          value={classGroup}
          onChange={(e) => setSelection({ term, class_group: e.target.value })}
          options={
            options.length
              ? options.map((g) => ({ value: String(g.id), label: g.name }))
              : [{ value: '', label: 'Tidak ada rombel untuk Anda' }]
          }
        />
        <div>
          <p className="mb-1 text-sm font-medium text-slate-700">Tampilan nilai</p>
          <ModeSwitch mode={mode} onChange={setMode} />
        </div>
        {data && (
          <div className="flex flex-wrap gap-2">
            <Button
              onClick={() => download('resmi')}
              loading={busy === 'resmi'}
              disabled={!data.students.length}
              title="Untuk e-Rapor/Dapodik: selalu nilai rapor resmi"
            >
              <FileSpreadsheet className="size-4" aria-hidden="true" /> Ekspor Excel (Resmi)
            </Button>
            <Button
              variant="secondary"
              onClick={() => download('murni')}
              loading={busy === 'murni'}
              disabled={!data.students.length}
            >
              <FileSpreadsheet className="size-4" aria-hidden="true" /> Ekspor Murni (internal)
            </Button>
            <Button
              variant="secondary"
              disabled={!data.students.length}
              onClick={() =>
                window.open(
                  `/cetak/leger/${classGroup}?${new URLSearchParams({
                    term,
                    ...(mode === 'murni' ? { versi: 'murni' } : {}),
                  })}`,
                  '_blank',
                )
              }
            >
              <Printer className="size-4" aria-hidden="true" /> Cetak Leger
            </Button>
            {canOverride && (
              <Button
                variant="secondary"
                onClick={() => setChoosing(true)}
                title="Keluarkan mapel yang tidak diajarkan di kelas ini"
              >
                <ListChecks className="size-4" aria-hidden="true" /> Atur Mapel
              </Button>
            )}
          </div>
        )}
      </div>
      <Alert type="error">{error || leger.error}</Alert>
      {choosing && (
        <ClassSubjectsModal
          classGroup={classGroup}
          term={term}
          onClose={() => setChoosing(false)}
          onSaved={() => {
            setChoosing(false)
            leger.reload()
          }}
        />
      )}
      {!options.length && (
        <Alert type="info">
          Leger hanya dapat dibuka wali kelas rombel itu dan pengelola rapor.
        </Alert>
      )}
      {leger.loading && !data ? (
        <div className="py-10 text-center text-brand-600">
          <Spinner className="size-6" />
        </div>
      ) : !data ? null : !curricula.length ? (
        <Alert type="info">
          Struktur kurikulum semester {data.semester_number} masih kosong (Pengaturan &gt; Struktur
          Kurikulum).
        </Alert>
      ) : (
        <div className="rounded-xl bg-white p-3 shadow-sm ring-1 ring-slate-200 sm:p-4">
          <p className="mb-3 text-sm text-slate-500">
            Leger {data.class_group.name} · Fase {data.class_group.phase || '-'} · Semester{' '}
            {data.semester_number} ({termLabel(data.term)}). Arahkan kursor ke nilai untuk melihat
            capaian kompetensi.
            {mode === 'both' &&
              ` Format sel: murni → resmi; sel kuning = nilai berbeda, ⚠ = nilai murni berubah sejak nilai resmi diubah manual.${
                canOverride ? ' Klik sel untuk mengubah nilai resmi.' : ''
              }`}
          </p>
          <div className="max-h-[75vh] overflow-auto [scrollbar-width:thin]">
            <table className="min-w-full border-collapse text-sm">
              <thead className="sticky top-0 z-20 bg-slate-50 text-xs text-slate-600 shadow-[0_1px_0_var(--color-slate-200)]">
                <tr>
                  <th rowSpan={2} className="border border-slate-200 px-2 py-1.5">
                    No
                  </th>
                  <th
                    rowSpan={2}
                    className="sticky left-0 z-10 border border-slate-200 bg-slate-50 px-2 py-1.5 text-left"
                  >
                    Nama Lengkap
                  </th>
                  {data.groups.map((g) => (
                    <th
                      key={g.id}
                      colSpan={g.curricula.length}
                      className="border border-slate-200 px-2 py-1.5"
                    >
                      {g.name}
                    </th>
                  ))}
                  <th rowSpan={2} className="border border-slate-200 px-2 py-1.5">
                    Rata-rata
                  </th>
                  <th rowSpan={2} className="border border-slate-200 px-2 py-1.5 text-left">
                    Kokurikuler
                  </th>
                </tr>
                <tr>
                  {data.groups.map((g) => (
                    <Fragment key={g.id}>
                      {g.curricula.map((c) => (
                        <th
                          key={c.id}
                          title={c.subject_name}
                          className="border border-slate-200 px-2 py-1.5 align-top"
                        >
                          {c.code}
                          <span className="mx-auto mt-0.5 block w-24 text-[11px] leading-tight font-normal text-slate-500">
                            {c.subject_name}
                          </span>
                        </th>
                      ))}
                    </Fragment>
                  ))}
                </tr>
              </thead>
              <tbody>
                {data.students.length === 0 && (
                  <tr>
                    <td
                      colSpan={curricula.length + 4}
                      className="px-2 py-8 text-center text-slate-500"
                    >
                      Rombel ini belum punya anggota.
                    </td>
                  </tr>
                )}
                {data.students.map((s) => (
                  <tr key={s.id}>
                    <td className="border border-slate-200 px-2 py-1 text-center text-slate-500">
                      {s.number}
                    </td>
                    <td className="sticky left-0 z-10 min-w-44 border border-slate-200 bg-white px-2 py-1 font-medium text-slate-800">
                      {s.full_name}
                    </td>
                    {curricula.map((c) => {
                      const cell = s.cells[String(c.id)]
                      if (mode !== 'both')
                        return (
                          <td
                            key={c.id}
                            title={cell.description || cell.predicate}
                            className="border border-slate-200 px-2 py-1 text-center"
                          >
                            {cell.score ?? ''}
                          </td>
                        )
                      const info = compareCell(cell)
                      const clickable = canOverride && info.pure !== null
                      return (
                        <td
                          key={c.id}
                          title={
                            cell.official_source === 'manual'
                              ? `Nilai resmi diubah manual: ${cell.official_reason}`
                              : cell.description || cell.predicate
                          }
                          className={`border border-slate-200 px-1 py-1 text-center ${
                            info.stale ? 'bg-red-50' : info.differs ? 'bg-amber-50' : ''
                          }`}
                        >
                          {clickable ? (
                            <button
                              type="button"
                              className="w-full rounded hover:bg-amber-100"
                              aria-label={`Ubah nilai resmi ${c.subject_name} ${s.full_name}`}
                              onClick={() => setEditing({ student: s, curriculum: c, cell })}
                            >
                              <BothCell cell={cell} />
                            </button>
                          ) : (
                            <BothCell cell={cell} />
                          )}
                        </td>
                      )
                    })}
                    <td className="border border-slate-200 px-2 py-1 text-center font-semibold whitespace-nowrap">
                      {mode === 'both'
                        ? s.pure_average === s.official_average
                          ? formatAverage(s.official_average)
                          : `${formatAverage(s.pure_average)} → ${formatAverage(s.official_average)}`
                        : formatAverage(s.average)}
                    </td>
                    <td
                      title={s.co_curricular}
                      className="max-w-56 truncate border border-slate-200 px-2 py-1 text-slate-600"
                    >
                      {s.co_curricular_predicate}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
      {editing && (
        <OfficialGradeModal
          classGroup={data.class_group.id}
          term={data.term.id}
          student={editing.student}
          curriculum={editing.curriculum}
          cell={editing.cell}
          onClose={() => setEditing(null)}
          onSaved={() => {
            setEditing(null)
            leger.reload()
          }}
        />
      )}
    </section>
  )
}
