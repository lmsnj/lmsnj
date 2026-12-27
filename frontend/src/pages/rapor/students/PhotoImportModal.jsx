import { FileSearch, Save } from 'lucide-react'
import { useState } from 'react'
import { studentsApi } from '../../../api/rapor'
import Alert from '../../../components/Alert'
import Badge from '../../../components/Badge'
import Button from '../../../components/Button'
import Modal from '../../../components/Modal'
import useFetch from '../../../hooks/useFetch'
import { getErrorMessage } from '../../../utils/errors'

// Unggah pas foto massal lewat ZIP (RPT-B05): nama file = NISN. Periksa (tidak disimpan) -> Simpan.
// Foto yang cocok disimpan, file lain dilaporkan. Di atas: jumlah foto terunggah per rombel.

const STATUSES = {
  ok: ['green', 'Foto baru'],
  replace: ['blue', 'Ganti foto lama'],
  error: ['red', 'Dilewati'],
}

function PhotoSummary({ summary }) {
  if (summary.loading) return null
  const groups = summary.data?.class_groups ?? []
  if (!groups.length) return null
  return (
    <section>
      <h3 className="mb-2 text-sm font-semibold text-slate-700">
        Foto terunggah per rombel ({summary.data.year})
      </h3>
      <div className="flex flex-wrap gap-2">
        {groups.map((g) => (
          <span
            key={g.id}
            className={`rounded-lg px-2 py-1 text-xs ring-1 ${
              g.photos === g.students
                ? 'bg-brand-50 text-brand-800 ring-brand-200'
                : 'bg-white text-slate-700 ring-slate-200'
            }`}
          >
            <b>{g.name}</b> {g.photos}/{g.students}
          </span>
        ))}
      </div>
    </section>
  )
}

export default function PhotoImportModal({ onClose, onImported }) {
  const [file, setFile] = useState(null)
  const [result, setResult] = useState(null)
  const [busy, setBusy] = useState(false)
  const [progress, setProgress] = useState(null)
  const [error, setError] = useState('')
  const [onlySkipped, setOnlySkipped] = useState(false)
  const summary = useFetch(studentsApi.photoSummary)

  const check = async (dryRun) => {
    setBusy(true)
    setError('')
    try {
      const data = await studentsApi.photoImport({
        file,
        dryRun,
        onUploadProgress: (event) =>
          setProgress(event.total ? Math.round((event.loaded / event.total) * 100) : null),
      })
      setResult(data)
      if (!dryRun) {
        onImported(`${data.saved} pas foto tersimpan.`)
        summary.reload()
      }
    } catch (err) {
      setError(getErrorMessage(err))
    } finally {
      setBusy(false)
      setProgress(null)
    }
  }

  const rows = (result?.rows ?? []).filter((r) => !onlySkipped || r.status === 'error')

  return (
    <Modal
      open
      size="xl"
      title="Unggah Pas Foto (ZIP)"
      onClose={onClose}
      footer={
        <>
          <Button variant="secondary" onClick={onClose}>
            Tutup
          </Button>
          <Button variant="secondary" onClick={() => check(true)} disabled={!file} loading={busy}>
            <FileSearch className="size-4" aria-hidden="true" /> Periksa
          </Button>
          <Button
            onClick={() => check(false)}
            disabled={!result?.dry_run || !result.matched}
            loading={busy}
          >
            <Save className="size-4" aria-hidden="true" /> Simpan{' '}
            {result?.dry_run ? result.matched : ''} foto
          </Button>
        </>
      }
    >
      <div className="space-y-4">
        <p className="text-sm text-slate-600">
          Kumpulkan foto dalam satu file ZIP. <b>Nama tiap file = NISN siswa</b>, mis.{' '}
          <code className="rounded bg-slate-100 px-1">0100000132.jpg</code> (folder di dalam ZIP
          tidak masalah). Foto dipotong otomatis ke rasio 3:4. Foto lama siswa yang sama diganti.
        </p>
        <PhotoSummary summary={summary} />
        <label className="block text-sm">
          <span className="mb-1 block font-medium text-slate-700">File ZIP (maks. 100 MB)</span>
          <input
            type="file"
            accept=".zip,application/zip"
            onChange={(e) => {
              setFile(e.target.files?.[0] ?? null)
              setResult(null)
            }}
            className="text-sm"
          />
        </label>
        {progress !== null && <p className="text-sm text-slate-500">Mengunggah {progress}%…</p>}
        <Alert type="error">{error}</Alert>
        {result && (
          <>
            <Alert type={result.skipped ? 'warning' : 'success'}>
              {result.dry_run ? 'Hasil pemeriksaan (belum disimpan): ' : 'Tersimpan: '}
              {result.matched} foto cocok, {result.skipped} file dilewati.
            </Alert>
            <label className="flex items-center gap-2 text-sm text-slate-600">
              <input
                type="checkbox"
                checked={onlySkipped}
                onChange={(e) => setOnlySkipped(e.target.checked)}
                className="rounded border-slate-300 text-brand-600 focus:ring-brand-600"
              />
              Tampilkan hanya file yang dilewati
            </label>
            <div className="max-h-96 overflow-auto rounded-lg ring-1 ring-slate-200">
              <table className="min-w-full text-left text-sm">
                <thead className="sticky top-0 bg-slate-50 text-slate-500">
                  <tr>
                    <th className="px-3 py-2 font-medium">File</th>
                    <th className="px-3 py-2 font-medium">Siswa</th>
                    <th className="px-3 py-2 font-medium">Hasil</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {rows.length === 0 && (
                    <tr>
                      <td colSpan={3} className="px-3 py-6 text-center text-slate-500">
                        Tidak ada file untuk ditampilkan.
                      </td>
                    </tr>
                  )}
                  {rows.map((r) => {
                    const [color, label] = STATUSES[r.status]
                    return (
                      <tr key={r.file} className="align-top">
                        <td className="px-3 py-2 break-all text-slate-600">{r.file}</td>
                        <td className="px-3 py-2">
                          {r.student ? (
                            <>
                              <span className="font-medium">{r.student.full_name}</span>
                              <span className="block text-xs text-slate-500">
                                NISN {r.student.nisn}
                              </span>
                            </>
                          ) : (
                            '-'
                          )}
                        </td>
                        <td className="px-3 py-2">
                          <Badge color={color}>{label}</Badge>
                          {r.status === 'error' && (
                            <p className="mt-1 text-xs text-red-700">{r.message}</p>
                          )}
                        </td>
                      </tr>
                    )
                  })}
                </tbody>
              </table>
            </div>
          </>
        )}
      </div>
    </Modal>
  )
}
