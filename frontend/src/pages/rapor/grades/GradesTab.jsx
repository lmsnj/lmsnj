import { CloudDownload, FileSpreadsheet, FileUp } from 'lucide-react'
import { useState } from 'react'
import { gradesApi } from '../../../api/rapor'
import Alert from '../../../components/Alert'
import Button from '../../../components/Button'
import SelectField from '../../../components/SelectField'
import Spinner from '../../../components/Spinner'
import Tooltip from '../../../components/Tooltip'
import useFetch from '../../../hooks/useFetch'
import { getErrorMessage } from '../../../utils/errors'
import { noGroupsHint, pullSummaryText, REPORT_STATES, termLabel } from '../../../utils/rapor'
import GradeCellModal from './GradeCellModal'
import GradeGrid from './GradeGrid'
import GradeFormModal from './GradeFormModal'
import GradeImportModal from './GradeImportModal'

// Nilai rapor per rombel (RPT-C01..C05): tarik dari asesmen LMS, isi/ubah manual (ditandai), deskripsi
// otomatis dari bank deskripsi, rata-rata otomatis. Guru mapel hanya melihat & mengubah mapelnya.

const loadSheet = ({ class_group, term }) =>
  class_group ? gradesApi.sheet({ class_group, term }) : Promise.resolve(null)

export default function GradesTab() {
  const [selection, setSelection] = useState({ term: '', class_group: '' })
  const groups = useFetch(gradesApi.classGroups, selection.term ? { term: selection.term } : null)
  const classGroup = selection.class_group || String(groups.data?.class_groups?.[0]?.id ?? '')
  const term = selection.term || String(groups.data?.term ?? '')
  const sheet = useFetch(loadSheet, { class_group: classGroup, term })
  const [message, setMessage] = useState({ type: 'success', text: '' })
  const [busy, setBusy] = useState(false)
  const [detail, setDetail] = useState(null) // { student, curriculum }
  const [importing, setImporting] = useState(false)
  const [formOpen, setFormOpen] = useState(false)

  const data = sheet.data
  const state = REPORT_STATES[data?.state] ?? REPORT_STATES.draft
  const locked = Boolean(data) && data.state !== 'draft'
  const editable = locked ? [] : (data?.curricula ?? []).filter((c) => c.can_edit)

  const choose = (next) => {
    setMessage({ type: 'success', text: '' })
    setSelection(next)
  }
  const save = async (records) => {
    try {
      await gradesApi.save({ class_group: classGroup, term, records })
      setMessage({ type: 'success', text: 'Nilai tersimpan.' })
      setDetail(null)
      sheet.reload()
    } catch (err) {
      const errors = err?.response?.data?.records
      setMessage({
        type: 'error',
        text: Array.isArray(errors) ? errors.join(' ') : getErrorMessage(err),
      })
    }
  }

  const pull = async () => {
    setBusy(true)
    try {
      const summary = await gradesApi.pull({ class_group: classGroup, term })
      setMessage({
        type: summary.curricula ? 'success' : 'warning',
        text: pullSummaryText(summary),
      })
      sheet.reload()
    } catch (err) {
      setMessage({ type: 'error', text: getErrorMessage(err) })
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
          onChange={(e) => choose({ term: e.target.value, class_group: '' })}
          options={groups.data.terms.map((t) => ({
            value: String(t.id),
            label: `${termLabel(t)}${t.is_active ? ' (aktif)' : ''}`,
          }))}
        />
        <SelectField
          label="Rombel"
          value={classGroup}
          onChange={(e) => choose({ ...selection, term, class_group: e.target.value })}
          options={
            groups.data.class_groups.length
              ? groups.data.class_groups.map((g) => ({ value: String(g.id), label: g.name }))
              : [{ value: '', label: 'Tidak ada rombel untuk Anda' }]
          }
        />
        <div className="flex flex-wrap gap-2">
          {term && groups.data.class_groups.length > 0 && (
            <Tooltip text="Unduh satu file Excel berisi semua kelas dan mapel Anda, isi formatif, STS, dan SAS, lalu unggah lagi.">
              <Button onClick={() => setFormOpen(true)}>
                <FileSpreadsheet className="size-4" aria-hidden="true" /> Form Nilai Guru
              </Button>
            </Tooltip>
          )}
          {editable.length > 0 && (
            <>
              <Tooltip text="Ambil nilai akhir asesmen terbit semester ini sesuai rumus bobot tiap mapel. Nilai yang sudah diubah manual tidak ditimpa.">
                <Button
                  variant="secondary"
                  onClick={pull}
                  loading={busy}
                  disabled={!data?.class_group.has_classroom}
                >
                  <CloudDownload className="size-4" aria-hidden="true" /> Tarik nilai dari LMS
                </Button>
              </Tooltip>
              <Button variant="secondary" onClick={() => setImporting(true)}>
                <FileUp className="size-4" aria-hidden="true" /> Impor Excel
              </Button>
            </>
          )}
        </div>
      </div>
      <Alert type={message.type}>{message.text}</Alert>
      <Alert type="error">{sheet.error}</Alert>
      {data && !locked && !data.class_group.has_classroom && (
        <Alert type="warning">
          Rombel ini belum dihubungkan ke kelas LMS, jadi nilai belum bisa ditarik dari asesmen.
          Atur di Pengaturan &gt; Rombel.
        </Alert>
      )}
      {sheet.loading && !data ? (
        <div className="py-10 text-center text-brand-600">
          <Spinner className="size-6" />
        </div>
      ) : !data ? null : !data.curricula.length ? (
        <Alert type="info">
          Struktur kurikulum {data.class_group.program} semester {data.semester_number} masih kosong
          (Pengaturan &gt; Struktur Kurikulum).
        </Alert>
      ) : (
        <>
          {locked && <Alert type="info">{state.lockedText}</Alert>}
          <p className="text-sm text-slate-500">
            {data.class_group.name} · Semester {data.semester_number} ({termLabel(data.term)}). Yang
            diisi di sini adalah <b>nilai murni</b>; nilai resmi untuk rapor dihitung otomatis dan
            tampil di bawah kotak bila berbeda. Latar{' '}
            <span className="rounded bg-amber-100 px-1 text-amber-800">kuning</span> = bukan nilai
            asli LMS (diubah manual atau dari Form Nilai Guru).
          </p>
          <GradeGrid
            key={`${data.class_group.id}-${data.term.id}`}
            data={data}
            locked={locked}
            onReload={sheet.reload}
            onNotice={(text) => setMessage({ type: 'success', text })}
            onError={(text) => setMessage({ type: 'error', text })}
            onDetail={(student, curriculum) => setDetail({ student, curriculum })}
          />
        </>
      )}
      {detail && (
        <GradeCellModal
          student={detail.student}
          curriculum={{ ...detail.curriculum, can_edit: detail.curriculum.can_edit && !locked }}
          cell={detail.student.cells[String(detail.curriculum.id)]}
          onClose={() => setDetail(null)}
          onSave={save}
        />
      )}
      {formOpen && (
        <GradeFormModal
          term={term}
          onClose={() => setFormOpen(false)}
          onSaved={(text) => {
            setMessage({ type: 'success', text })
            if (classGroup) sheet.reload()
          }}
        />
      )}
      {importing && data && (
        <GradeImportModal
          sheet={data}
          onClose={() => setImporting(false)}
          onImported={(text) => {
            setMessage({ type: 'success', text })
            sheet.reload()
          }}
        />
      )}
    </section>
  )
}
