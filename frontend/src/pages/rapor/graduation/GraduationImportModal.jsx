import { FileSearch, Save } from 'lucide-react'
import { useState } from 'react'
import { graduationApi } from '../../../api/rapor'
import Alert from '../../../components/Alert'
import Button from '../../../components/Button'
import Modal from '../../../components/Modal'
import { getErrorMessage } from '../../../utils/errors'

// Impor nomor ijazah & nomor surat dari Leger Tabulasi (hasil Unduh Leger Tabulasi atau sheet LEGER NILAI file lama).
export default function GraduationImportModal({ classGroup, groupName, onClose, onSaved }) {
  const [file, setFile] = useState(null)
  const [result, setResult] = useState(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  const run = async (dryRun) => {
    setBusy(true)
    setError('')
    try {
      const data = await graduationApi.import({ classGroup, file, dryRun })
      setResult(data)
      if (data.saved) onSaved(`Nomor kelulusan diimpor: ${data.rows.length} siswa.`)
    } catch (err) {
      setResult(null)
      setError(getErrorMessage(err))
    } finally {
      setBusy(false)
    }
  }

  const canSave = result?.dry_run && result.errors.length === 0 && result.rows.length > 0
  const dates = Object.entries(result?.dates ?? {})

  return (
    <Modal
      open
      size="lg"
      title={`Impor Nomor Kelulusan – ${groupName}`}
      onClose={onClose}
      footer={
        <>
          <Button variant="secondary" onClick={onClose}>
            Tutup
          </Button>
          <Button variant="secondary" onClick={() => run(true)} disabled={!file} loading={busy}>
            <FileSearch className="size-4" aria-hidden="true" /> Periksa
          </Button>
          <Button onClick={() => run(false)} disabled={!canSave} loading={busy}>
            <Save className="size-4" aria-hidden="true" /> Simpan
          </Button>
        </>
      }
    >
      <div className="space-y-4">
        <p className="text-sm text-slate-600">
          Pakai file hasil <b>Unduh Leger Tabulasi</b> atau file rapor lama yang berisi sheet{' '}
          <b>LEGER NILAI</b>. Yang diambil hanya <b>NOMOR IJAZAH</b> dan <b>NOMOR SURAT</b> (dipakai
          untuk SKL, dan untuk transkrip bila nomor transkrip masih kosong), serta Tanggal Kelulusan
          / Tanggal Cetak di judul untuk siswa yang tanggalnya masih kosong. Siswa dicocokkan lewat
          nama anggota rombel. Semua atau tidak sama sekali.
        </p>
        <input
          type="file"
          accept=".xlsx"
          aria-label="File Leger Tabulasi"
          onChange={(e) => {
            setFile(e.target.files?.[0] ?? null)
            setResult(null)
          }}
          className="text-sm"
        />
        <Alert type="error">{error}</Alert>
        {result && (
          <>
            <Alert type={result.errors.length ? 'warning' : 'success'}>
              {result.saved ? 'Tersimpan' : 'Hasil pemeriksaan (belum disimpan)'}:{' '}
              {result.rows.length} siswa bernomor
              {dates.length > 0 &&
                `; ${dates.map(([k, v]) => `${k === 'graduation_date' ? 'tanggal kelulusan' : 'tanggal cetak'} ${v}`).join(', ')}`}
              .
            </Alert>
            {result.errors.length > 0 && (
              <ul className="list-disc space-y-1 pl-5 text-sm text-red-700">
                {result.errors.map((e) => (
                  <li key={e}>{e}</li>
                ))}
              </ul>
            )}
            <div className="max-h-64 overflow-auto rounded-lg ring-1 ring-slate-200">
              <table className="min-w-full text-sm">
                <thead className="bg-slate-50 text-left text-xs text-slate-500">
                  <tr>
                    <th className="px-2 py-1.5">Baris</th>
                    <th className="px-2 py-1.5">Nama</th>
                    <th className="px-2 py-1.5">Nomor Ijazah</th>
                    <th className="px-2 py-1.5">Nomor Surat</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {result.rows.map((row) => (
                    <tr key={row.row}>
                      <td className="px-2 py-1.5 text-slate-400">{row.row}</td>
                      <td className="px-2 py-1.5">{row.full_name}</td>
                      <td className="px-2 py-1.5 text-slate-600">
                        {row.certificate_number || '-'}
                      </td>
                      <td className="px-2 py-1.5 text-slate-600">{row.letter_number || '-'}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </>
        )}
      </div>
    </Modal>
  )
}
