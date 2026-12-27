import { Copy, Download, Pencil, Printer, Upload } from 'lucide-react'
import { useState } from 'react'
import { pklApi } from '../../../api/rapor'
import Alert from '../../../components/Alert'
import Button from '../../../components/Button'
import SelectField from '../../../components/SelectField'
import TabHero, { HeroAction, HeroSelect } from '../../../components/rapor/TabHero'
import Spinner from '../../../components/Spinner'
import Tooltip from '../../../components/Tooltip'
import useFetch from '../../../hooks/useFetch'
import { getErrorMessage } from '../../../utils/errors'
import { pklProgress } from '../../../utils/analysis'
import { saveBlob } from '../../../utils/media'
import {
  formatAverage,
  formatReportScore,
  pklCopySummaryText,
  pklPeriodText,
  REPORT_STATES,
  termLabel,
} from '../../../utils/rapor'
import PklImportModal from './PklImportModal'
import PklStudentModal from './PklStudentModal'

// Praktik Kerja Lapangan per rombel (RPT-E01..E03): tempat, tanggal, instruktur, pembimbing, nilai per TP,
// rata-rata, S/I/A, catatan. Wali kelas & admin mengisi semua; guru pembimbing menilai siswa bimbingannya.

const loadSheet = ({ class_group, term }) =>
  class_group ? pklApi.sheet({ class_group, term }) : Promise.resolve(null)

export default function PklTab() {
  const [selection, setSelection] = useState({ term: '', class_group: '' })
  const groups = useFetch(pklApi.classGroups, selection.term ? { term: selection.term } : null)
  const options = groups.data?.class_groups ?? []
  const classGroup = selection.class_group || String(options[0]?.id ?? '')
  const term = selection.term || String(groups.data?.term ?? '')
  const sheet = useFetch(loadSheet, { class_group: classGroup, term })
  const [message, setMessage] = useState({ type: 'success', text: '' })
  const [editing, setEditing] = useState(null)
  const [importing, setImporting] = useState(false)
  const [curriculum, setCurriculum] = useState('')
  const [busy, setBusy] = useState('')
  const data = sheet.data

  const act = async (name, work) => {
    setBusy(name)
    try {
      await work()
    } catch (err) {
      setMessage({ type: 'error', text: getErrorMessage(err) })
    } finally {
      setBusy('')
    }
  }

  const save = async (records) => {
    await pklApi.save({ class_group: classGroup, term, records })
    setMessage({ type: 'success', text: 'Data PKL tersimpan.' })
    setEditing(null)
    sheet.reload()
  }

  const download = () =>
    act('export', async () => {
      const blob = await pklApi.export({ class_group: classGroup, term })
      const url = URL.createObjectURL(blob)
      saveBlob(url, `LEGER_PKL_${data.class_group.name}.xlsx`)
      URL.revokeObjectURL(url)
    })

  const copy = () =>
    act('copy', async () => {
      const summary = await pklApi.copy({ class_group: classGroup, term, curriculum })
      setMessage({ type: 'success', text: `Salin ke nilai rapor: ${pklCopySummaryText(summary)}` })
    })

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

  const state = REPORT_STATES[data?.state] ?? REPORT_STATES.draft
  const objectives = data?.objectives ?? []
  const progress = pklProgress(data?.students ?? [], objectives)
  const ofStudents = `dari ${data?.students.length ?? 0} siswa`

  return (
    <section className="space-y-4">
      <TabHero
        title={data ? `PKL ${data.class_group.name}` : 'Praktik Kerja Lapangan'}
        subtitle={data && `Semester ${data.semester_number} · ${state.label}`}
        selects={
          <>
            <HeroSelect
              label="Semester"
              value={term}
              onChange={(e) => setSelection({ term: e.target.value, class_group: '' })}
              options={groups.data.terms.map((t) => ({
                value: String(t.id),
                label: `${termLabel(t)}${t.is_active ? ' (aktif)' : ''}`,
              }))}
            />
            <HeroSelect
              label="Rombel"
              value={classGroup}
              onChange={(e) => setSelection({ term, class_group: e.target.value })}
              options={
                options.length
                  ? options.map((g) => ({ value: String(g.id), label: g.name }))
                  : [{ value: '', label: 'Tidak ada rombel untuk Anda' }]
              }
            />
          </>
        }
        stats={
          data
            ? [
                { label: 'Tempat PKL', value: progress.placed, note: ofStudents },
                { label: 'Punya pembimbing', value: progress.mentored, note: ofStudents },
                { label: 'Sudah dinilai', value: progress.graded, note: ofStudents },
              ]
            : []
        }
        actions={
          data && (
            <>
              <HeroAction
                icon={Printer}
                disabled={!data.students.length}
                onClick={() =>
                  window.open(`/cetak/rapor-pkl/${classGroup}?${new URLSearchParams({ term })}`)
                }
              >
                Cetak Rapor PKL
              </HeroAction>
              {!data.mentor_only && (
                <HeroAction icon={Download} onClick={download} busy={busy === 'export'}>
                  Unduh Leger PKL
                </HeroAction>
              )}
              {data.full_edit && (
                <HeroAction icon={Upload} onClick={() => setImporting(true)}>
                  Impor Excel
                </HeroAction>
              )}
            </>
          )
        }
      />
      <Alert type={message.type}>{message.text}</Alert>
      <Alert type="error">{sheet.error}</Alert>
      {!options.length && (
        <Alert type="info">
          PKL hanya untuk wali kelas rombel, guru pembimbing PKL, dan pengelola rapor.
        </Alert>
      )}
      {data && data.state !== 'draft' && <Alert type="info">{state.lockedText}</Alert>}
      {data && !objectives.length && (
        <Alert type="warning">
          Program {data.class_group.program} belum punya tujuan pembelajaran PKL (Pengaturan &gt; TP
          PKL), atau impor dari Excel yang berisi sheet CAPAIAN PKL.
        </Alert>
      )}
      {data?.mentor_only && <Alert type="info">Anda melihat siswa bimbingan PKL Anda saja.</Alert>}
      {sheet.loading && !data ? (
        <div className="py-10 text-center text-brand-600">
          <Spinner className="size-6" />
        </div>
      ) : !data ? null : (
        <div className="rounded-2xl bg-white p-3 shadow-sm ring-1 ring-slate-200 sm:p-4">
          <div className="overflow-x-auto [scrollbar-width:thin]">
            <table className="min-w-full text-sm">
              <thead>
                <tr className="text-left text-xs text-slate-500">
                  <th className="px-2 py-2 font-medium">No</th>
                  <th className="px-2 py-2 font-medium">Nama</th>
                  <th className="px-2 py-2 font-medium">Tempat & Tanggal</th>
                  <th className="px-2 py-2 font-medium">Pembimbing</th>
                  {objectives.map((o, i) => (
                    <th key={o.id} className="px-2 py-2 text-center font-medium">
                      <Tooltip text={o.statement}>
                        <span>TP{i + 1}</span>
                      </Tooltip>
                    </th>
                  ))}
                  <th className="px-2 py-2 text-center font-medium">Rata-rata</th>
                  <th className="px-2 py-2 text-center font-medium">S/I/A</th>
                  <th className="px-2 py-2" />
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {data.students.length === 0 && (
                  <tr>
                    <td
                      colSpan={7 + objectives.length}
                      className="px-2 py-8 text-center text-slate-500"
                    >
                      {data.mentor_only
                        ? 'Belum ada siswa bimbingan Anda di rombel ini.'
                        : 'Rombel ini belum punya anggota (Pengaturan > Rombel > Anggota).'}
                    </td>
                  </tr>
                )}
                {data.students.map((s) => (
                  <tr key={s.id} className="align-top">
                    <td className="px-2 py-2 text-slate-400">{s.number}</td>
                    <td className="min-w-40 px-2 py-2 font-medium text-slate-800">{s.full_name}</td>
                    <td className="min-w-44 px-2 py-2 text-slate-600">
                      <span className={`block ${s.place ? '' : 'text-amber-700'}`}>
                        {s.place || 'Tempat belum diisi'}
                      </span>
                      <span className="text-xs text-slate-500">
                        {pklPeriodText(s.starts_on, s.ends_on)}
                      </span>
                    </td>
                    <td className="px-2 py-2 text-slate-600">
                      <span className="block">{s.mentor_name || '-'}</span>
                      {s.instructor && (
                        <span className="text-xs text-slate-500">DUDI: {s.instructor}</span>
                      )}
                    </td>
                    {objectives.map((o) => (
                      <td key={o.id} className="px-2 py-2 text-center">
                        {formatReportScore(s.cells[o.id]?.score)}
                      </td>
                    ))}
                    <td className="px-2 py-2 text-center font-semibold">
                      {formatAverage(s.average) || '-'}
                    </td>
                    <td className="px-2 py-2 text-center whitespace-nowrap text-slate-600">
                      {s.sick ?? 0}/{s.permit ?? 0}/{s.absent ?? 0}
                    </td>
                    <td className="px-2 py-2 text-right">
                      <button
                        type="button"
                        onClick={() => setEditing(s)}
                        className="rounded-lg p-2 text-slate-500 hover:bg-slate-100 hover:text-brand-700"
                        aria-label={`${data.can_edit ? 'Ubah' : 'Lihat'} data PKL ${s.full_name}`}
                      >
                        <Pencil className="size-4" />
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
      {data?.full_edit && data.curricula.length > 0 && (
        <div className="flex flex-wrap items-end gap-3 rounded-xl bg-white p-4 shadow-sm ring-1 ring-slate-200">
          <SelectField
            label="Salin rata-rata PKL ke nilai rapor mapel"
            hint="Nilai mapel yang sudah diisi dari sumber lain (LMS, manual, impor) tidak ditimpa."
            value={curriculum}
            onChange={(e) => setCurriculum(e.target.value)}
            options={[
              { value: '', label: 'Pilih mapel PKL' },
              ...data.curricula.map((c) => ({
                value: String(c.id),
                label: `${c.code} – ${c.subject_name}`,
              })),
            ]}
          />
          <Button onClick={copy} disabled={!curriculum} loading={busy === 'copy'}>
            <Copy className="size-4" aria-hidden="true" /> Salin ke nilai rapor
          </Button>
        </div>
      )}
      {editing && data && (
        <PklStudentModal
          student={editing}
          sheet={data}
          onClose={() => setEditing(null)}
          onSave={save}
        />
      )}
      {importing && data && (
        <PklImportModal
          classGroup={classGroup}
          term={term}
          groupName={data.class_group.name}
          onClose={() => setImporting(false)}
          onSaved={(text) => {
            setImporting(false)
            setMessage({ type: 'success', text })
            sheet.reload()
          }}
        />
      )}
    </section>
  )
}
