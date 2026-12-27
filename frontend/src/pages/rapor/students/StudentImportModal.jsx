import { Download, FileSearch, Save } from 'lucide-react'
import { useState } from 'react'
import { studentsApi } from '../../../api/rapor'
import Alert from '../../../components/Alert'
import Badge from '../../../components/Badge'
import Button from '../../../components/Button'
import Modal from '../../../components/Modal'
import TextField from '../../../components/TextField'
import { getErrorMessage } from '../../../utils/errors'
import { saveBlob } from '../../../utils/media'
import { importSummaryText } from '../../../utils/rapor'

// Impor Buku Induk (RPT-B02/B03): pilih file -> pilih sheet rombel -> Periksa (tidak disimpan) -> Simpan.
// Baris bermasalah (mis. NISN / nomor induk kembar) tidak disimpan dan ditampilkan untuk diperbaiki.

const ACTIONS = {
  created: ['green', 'Dibuat'],
  updated: ['blue', 'Diperbarui'],
  skipped: ['gray', 'Tidak berubah'],
  error: ['red', 'Error'],
}

export default function StudentImportModal({ defaultYear, onClose, onImported }) {
  const [file, setFile] = useState(null)
  const [sheets, setSheets] = useState([])
  const [picked, setPicked] = useState([])
  const [year, setYear] = useState(defaultYear ?? '')
  const [result, setResult] = useState(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [onlyErrors, setOnlyErrors] = useState(true)

  const run = async (action) => {
    setBusy(true)
    setError('')
    try {
      await action()
    } catch (err) {
      setError(getErrorMessage(err))
    } finally {
      setBusy(false)
    }
  }

  const chooseFile = (chosen) => {
    setFile(chosen)
    setResult(null)
    setSheets([])
    if (!chosen) return
    run(async () => {
      const data = await studentsApi.sheets(chosen)
      setSheets(data.sheets)
      setPicked(data.sheets)
    })
  }

  const check = (dryRun) =>
    run(async () => {
      const data = await studentsApi.import({ file, sheets: picked, academicYear: year, dryRun })
      setResult(data)
      if (!dryRun) onImported(importSummaryText(data.summary))
    })

  const downloadTemplate = () =>
    run(async () => {
      const blob = await studentsApi.template()
      const url = URL.createObjectURL(blob)
      saveBlob(url, 'template-buku-induk.xlsx')
      URL.revokeObjectURL(url)
    })

  const rows = (result?.rows ?? []).filter((r) => !onlyErrors || r.action === 'error')

  return (
    <Modal
      open
      size="xl"
      title="Impor Buku Induk dari Excel"
      onClose={onClose}
      footer={
        <>
          <Button variant="secondary" onClick={onClose}>
            Tutup
          </Button>
          <Button
            variant="secondary"
            onClick={() => check(true)}
            disabled={!file || !picked.length}
            loading={busy}
          >
            <FileSearch className="size-4" aria-hidden="true" /> Periksa
          </Button>
          <Button
            onClick={() => check(false)}
            disabled={!result?.dry_run || !(result.summary.created + result.summary.updated)}
            loading={busy}
          >
            <Save className="size-4" aria-hidden="true" /> Simpan
          </Button>
        </>
      }
    >
      <div className="space-y-4">
        <p className="text-sm text-slate-600">
          Satu sheet = satu rombel. Baris judul yang memuat <b>NAMA</b> dan <b>NISN</b> dicari
          otomatis, jadi file DATA PESERTA DIDIK lama bisa langsung dipakai. Siswa dicocokkan lewat
          NISN (cadangannya nomor induk + nama); sel kosong tidak menghapus data lama.
        </p>
        <div className="flex flex-wrap items-end gap-3">
          <label className="text-sm">
            <span className="mb-1 block font-medium text-slate-700">File Excel (.xlsx)</span>
            <input
              type="file"
              accept=".xlsx"
              onChange={(e) => chooseFile(e.target.files?.[0] ?? null)}
              className="text-sm"
            />
          </label>
          <TextField
            label="Masukkan ke rombel tahun ajaran"
            hint="Rombel bernama sama dengan sheet. Kosongkan jika tidak perlu."
            placeholder="2026/2027"
            value={year}
            onChange={(e) => setYear(e.target.value)}
          />
          <Button size="sm" variant="ghost" onClick={downloadTemplate}>
            <Download className="size-3.5" aria-hidden="true" /> Template
          </Button>
        </div>
        {sheets.length > 0 && (
          <div>
            <span className="mb-1 block text-sm font-medium text-slate-700">
              Sheet yang diimpor
            </span>
            <div className="flex flex-wrap gap-2">
              {sheets.map((name) => (
                <label
                  key={name}
                  className="flex items-center gap-1.5 rounded-lg px-2 py-1 text-sm ring-1 ring-slate-200"
                >
                  <input
                    type="checkbox"
                    checked={picked.includes(name)}
                    onChange={(e) =>
                      setPicked(
                        e.target.checked ? [...picked, name] : picked.filter((n) => n !== name),
                      )
                    }
                    className="rounded border-slate-300 text-brand-600 focus:ring-brand-600"
                  />
                  {name}
                </label>
              ))}
            </div>
          </div>
        )}
        <Alert type="error">{error}</Alert>
        {result && (
          <>
            <Alert type={result.summary.errors ? 'warning' : 'success'}>
              {result.dry_run ? 'Hasil pemeriksaan (belum disimpan): ' : 'Tersimpan: '}
              {importSummaryText(result.summary)}
              {result.summary.members_added > 0 &&
                `; ${result.summary.members_added} siswa dimasukkan ke rombel`}
              .
              {result.summary.missing_groups.length > 0 &&
                ` Rombel tidak ditemukan: ${result.summary.missing_groups.join(', ')}.`}
            </Alert>
            {result.sheets.some((s) => s.error || s.missing_columns?.length) && (
              <Alert type="info">
                {result.sheets.map((s) => (
                  <div key={s.sheet}>
                    <b>{s.sheet}</b>:{' '}
                    {s.error ??
                      `${s.rows} baris; kolom tidak ditemukan: ${s.missing_columns.join(', ') || '-'}`}
                  </div>
                ))}
              </Alert>
            )}
            {result.duplicates.length > 0 && (
              <section className="rounded-xl bg-red-50 p-4 ring-1 ring-red-200">
                <h3 className="mb-2 font-semibold text-red-800">
                  Data kembar — perbaiki di file lalu impor ulang
                </h3>
                <ul className="space-y-1 text-sm text-red-900">
                  {result.duplicates.map((d) => (
                    <li key={`${d.field}-${d.value}`}>
                      <b>
                        {d.label} {d.value}
                      </b>{' '}
                      dipakai {d.rows.length} siswa:{' '}
                      {d.rows.map((r) => `${r.full_name} (${r.sheet} baris ${r.row})`).join(', ')}
                    </li>
                  ))}
                </ul>
              </section>
            )}
            <label className="flex items-center gap-2 text-sm text-slate-600">
              <input
                type="checkbox"
                checked={onlyErrors}
                onChange={(e) => setOnlyErrors(e.target.checked)}
                className="rounded border-slate-300 text-brand-600 focus:ring-brand-600"
              />
              Tampilkan hanya baris error
            </label>
            <div className="max-h-96 overflow-auto rounded-lg ring-1 ring-slate-200">
              <table className="min-w-full text-left text-sm">
                <thead className="sticky top-0 bg-slate-50 text-slate-500">
                  <tr>
                    <th className="px-3 py-2 font-medium">Sheet / baris</th>
                    <th className="px-3 py-2 font-medium">Nama</th>
                    <th className="px-3 py-2 font-medium">No. induk</th>
                    <th className="px-3 py-2 font-medium">NISN</th>
                    <th className="px-3 py-2 font-medium">Hasil</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {rows.length === 0 && (
                    <tr>
                      <td colSpan={5} className="px-3 py-6 text-center text-slate-500">
                        Tidak ada baris untuk ditampilkan.
                      </td>
                    </tr>
                  )}
                  {rows.map((r) => {
                    const [color, label] = ACTIONS[r.action]
                    return (
                      <tr key={`${r.sheet}-${r.row}`} className="align-top">
                        <td className="whitespace-nowrap px-3 py-2 text-slate-500">
                          {r.sheet} / {r.row}
                        </td>
                        <td className="px-3 py-2 font-medium">{r.full_name}</td>
                        <td className="px-3 py-2">{r.nis}</td>
                        <td className="px-3 py-2">{r.nisn}</td>
                        <td className="px-3 py-2">
                          <Badge color={color}>{label}</Badge>
                          {r.errors.map((message) => (
                            <p key={message} className="mt-1 text-xs text-red-700">
                              {message}
                            </p>
                          ))}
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
