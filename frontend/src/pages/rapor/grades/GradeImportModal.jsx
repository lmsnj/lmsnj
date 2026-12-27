import { Download, FileSearch, Save } from 'lucide-react'
import { useState } from 'react'
import { gradesApi } from '../../../api/rapor'
import Alert from '../../../components/Alert'
import Button from '../../../components/Button'
import Modal from '../../../components/Modal'
import SelectField from '../../../components/SelectField'
import { getErrorMessage } from '../../../utils/errors'
import { saveBlob } from '../../../utils/media'

// Impor nilai satu mapel dari Excel (RPT-C02): unduh template (berisi nilai sekarang) -> isi -> Periksa -> Simpan.
export default function GradeImportModal({ sheet, onClose, onImported }) {
  const editable = sheet.curricula.filter((c) => c.can_edit)
  const [curriculum, setCurriculum] = useState(String(editable[0]?.id ?? ''))
  const [file, setFile] = useState(null)
  const [result, setResult] = useState(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const base = { class_group: sheet.class_group.id, term: sheet.term.id, curriculum }

  const run = async (action) => {
    setBusy(true)
    setError('')
    try {
      await action()
    } catch (err) {
      const records = err?.response?.data?.records
      setError(Array.isArray(records) ? records.join(' ') : getErrorMessage(err))
    } finally {
      setBusy(false)
    }
  }
  const download = () =>
    run(async () => {
      const blob = await gradesApi.template(base)
      const url = URL.createObjectURL(blob)
      const item = editable.find((c) => String(c.id) === curriculum)
      saveBlob(url, `nilai-${sheet.class_group.name}-${item?.leger_code ?? 'mapel'}.xlsx`)
      URL.revokeObjectURL(url)
    })
  const send = (dryRun) =>
    run(async () => {
      const data = await gradesApi.import({
        classGroup: base.class_group,
        term: base.term,
        curriculum,
        file,
        dryRun,
      })
      setResult(data)
      if (!dryRun) onImported(`${data.rows.length} nilai diimpor.`)
    })

  return (
    <Modal
      open
      title="Impor Nilai dari Excel"
      onClose={onClose}
      footer={
        <>
          <Button variant="secondary" onClick={onClose}>
            Tutup
          </Button>
          <Button variant="secondary" onClick={() => send(true)} disabled={!file} loading={busy}>
            <FileSearch className="size-4" aria-hidden="true" /> Periksa
          </Button>
          <Button onClick={() => send(false)} disabled={!result?.dry_run} loading={busy}>
            <Save className="size-4" aria-hidden="true" /> Simpan
          </Button>
        </>
      }
    >
      <div className="space-y-4">
        <SelectField
          label="Mapel"
          value={curriculum}
          onChange={(e) => {
            setCurriculum(e.target.value)
            setResult(null)
          }}
          options={editable.map((c) => ({ value: String(c.id), label: c.subject_name }))}
        />
        <Button size="sm" variant="secondary" onClick={download} disabled={!curriculum}>
          <Download className="size-3.5" aria-hidden="true" /> Unduh template (berisi nilai
          sekarang)
        </Button>
        <label className="block text-sm">
          <span className="mb-1 block font-medium text-slate-700">File Excel (.xlsx)</span>
          <input
            type="file"
            accept=".xlsx"
            onChange={(e) => {
              setFile(e.target.files?.[0] ?? null)
              setResult(null)
            }}
            className="text-sm"
          />
        </label>
        <p className="text-xs text-slate-500">
          Nilai bilangan bulat 0-100; sel nilai kosong = nilai dikosongkan. Siswa dicocokkan lewat
          NISN, nomor induk, lalu nama. Satu baris salah = tidak ada yang disimpan.
        </p>
        <Alert type="error">{error}</Alert>
        {result && (
          <Alert type="success">
            {result.dry_run ? 'Siap disimpan: ' : 'Tersimpan: '}
            {result.rows.length} siswa.
          </Alert>
        )}
      </div>
    </Modal>
  )
}
