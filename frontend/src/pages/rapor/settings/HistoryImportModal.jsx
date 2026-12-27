import { FileSearch, Save } from 'lucide-react'
import { useState } from 'react'
import { historyImportApi } from '../../../api/rapor'
import Alert from '../../../components/Alert'
import Badge from '../../../components/Badge'
import Button from '../../../components/Button'
import Modal from '../../../components/Modal'
import SelectField from '../../../components/SelectField'
import { getErrorMessage } from '../../../utils/errors'
import { HISTORY_SHEET_STATUS, historySummaryText } from '../../../utils/rapor'

// Impor rapor lama (Tahap 2d): satu file rapor jurusan x angkatan -> CAPAIAN SMT n (bank deskripsi) +
// LEGER SMT n (nilai, kokurikuler, ekskul, S/I/A, catatan). Periksa dulu, lalu Simpan (semua atau tidak sama sekali).

const SEMESTERS = [1, 2, 3, 4, 5, 6]

export default function HistoryImportModal({ programs, onClose, onSaved }) {
  const [file, setFile] = useState(null)
  const [program, setProgram] = useState('')
  const [semesters, setSemesters] = useState([])
  const [confirmUpdate, setConfirmUpdate] = useState(false)
  const [result, setResult] = useState(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const isUpdate = /update/i.test(file?.name ?? '')

  const reset = (apply) => (value) => {
    apply(value)
    setResult(null)
  }

  const run = async (dryRun) => {
    setBusy(true)
    setError('')
    try {
      const data = await historyImportApi.run({ file, program, semesters, confirmUpdate, dryRun })
      setResult(data)
      if (data.saved) onSaved(historySummaryText(data.counts))
    } catch (err) {
      setError(getErrorMessage(err))
    } finally {
      setBusy(false)
    }
  }

  const imported = result?.sheets.filter((s) => s.status === 'imported') ?? []
  const canSave =
    result?.dry_run &&
    result.errors.length === 0 &&
    imported.length > 0 &&
    (!isUpdate || confirmUpdate)

  return (
    <Modal
      open
      size="xl"
      title="Impor Rapor Lama dari Excel"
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
          Pilih satu file rapor lama (satu jurusan &times; angkatan). Sheet <b>CAPAIAN SMT n</b>{' '}
          menjadi Bank Deskripsi, sheet <b>LEGER SMT n</b> menjadi nilai rapor dan data wali kelas
          semester itu. Siswa harus sudah ada di Buku Induk dan mapel di Mata Pelajaran LMS. Data
          yang sudah ada tidak ditimpa; sheet yang masih template dilewati otomatis.
        </p>
        <div className="grid gap-3 sm:grid-cols-2">
          <label className="text-sm">
            <span className="mb-1 block font-medium text-slate-700">File rapor (.xlsx)</span>
            <input
              type="file"
              accept=".xlsx"
              onChange={(e) => {
                reset(setFile)(e.target.files?.[0] ?? null)
                setConfirmUpdate(false)
              }}
              className="text-sm"
            />
          </label>
          <SelectField
            label="Program keahlian"
            hint="Otomatis dikenali dari sheet CAPAIAN; pilih jika tidak dikenali."
            value={program}
            onChange={(e) => reset(setProgram)(e.target.value)}
            options={[
              { value: '', label: 'Otomatis dari file' },
              ...(programs ?? []).map((p) => ({
                value: String(p.id),
                label: `${p.code} – ${p.concentration}`,
              })),
            ]}
          />
        </div>
        <fieldset>
          <legend className="mb-1 text-sm font-medium text-slate-700">
            Semester yang diimpor{' '}
            <span className="font-normal text-slate-500">(tidak dicentang = semua)</span>
          </legend>
          <div className="flex flex-wrap gap-2">
            {SEMESTERS.map((n) => (
              <label
                key={n}
                className="flex items-center gap-1.5 rounded-lg px-2 py-1 text-sm ring-1 ring-slate-200"
              >
                <input
                  type="checkbox"
                  checked={semesters.includes(n)}
                  onChange={(e) =>
                    reset(setSemesters)(
                      e.target.checked ? [...semesters, n] : semesters.filter((s) => s !== n),
                    )
                  }
                  className="rounded border-slate-300 text-brand-600 focus:ring-brand-600"
                />
                LEGER SMT {n}
              </label>
            ))}
          </div>
        </fieldset>
        {isUpdate && (
          <label className="flex items-start gap-2 rounded-lg bg-amber-50 p-3 text-sm text-amber-900 ring-1 ring-amber-200">
            <input
              type="checkbox"
              checked={confirmUpdate}
              onChange={(e) => setConfirmUpdate(e.target.checked)}
              className="mt-0.5 rounded border-slate-300 text-brand-600 focus:ring-brand-600"
            />
            Saya (Waka Kurikulum) mengonfirmasi file &ldquo;UPDATE&rdquo; ini adalah versi resmi
            rapor jurusan &amp; angkatan tersebut.
          </label>
        )}
        <Alert type="error">{error}</Alert>
        {result && (
          <>
            <Alert type={result.errors.length ? 'warning' : 'success'}>
              {result.saved ? 'Tersimpan: ' : 'Hasil pemeriksaan (belum disimpan): '}
              {historySummaryText(result.counts)}
              {result.program && ` — program ${result.program.code}`}.
            </Alert>
            {result.errors.length > 0 && (
              <section className="rounded-xl bg-red-50 p-4 ring-1 ring-red-200">
                <h3 className="mb-2 font-semibold text-red-800">
                  Harus diperbaiki ({result.error_total}) — tidak ada yang disimpan
                </h3>
                <ul className="list-disc space-y-1 pl-5 text-sm text-red-900">
                  {result.errors.map((message) => (
                    <li key={message}>{message}</li>
                  ))}
                </ul>
              </section>
            )}
            {result.warnings.length > 0 && (
              <section className="rounded-xl bg-amber-50 p-4 ring-1 ring-amber-200">
                <h3 className="mb-2 font-semibold text-amber-800">Catatan</h3>
                <ul className="list-disc space-y-1 pl-5 text-sm text-amber-900">
                  {result.warnings.map((message) => (
                    <li key={message}>{message}</li>
                  ))}
                </ul>
              </section>
            )}
            <div className="overflow-x-auto rounded-lg ring-1 ring-slate-200">
              <table className="min-w-full text-left text-sm">
                <thead className="bg-slate-50 text-slate-500">
                  <tr>
                    <th className="px-3 py-2 font-medium">Sheet</th>
                    <th className="px-3 py-2 font-medium">Tahun ajaran / kelas</th>
                    <th className="px-3 py-2 font-medium">Status</th>
                    <th className="px-3 py-2 font-medium">Cocok dengan leger</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {result.sheets.map((s) => {
                    const [color, label] = HISTORY_SHEET_STATUS[s.status]
                    return (
                      <tr key={s.sheet} className="align-top">
                        <td className="whitespace-nowrap px-3 py-2 font-medium">{s.sheet}</td>
                        <td className="px-3 py-2">
                          {s.academic_year} {s.class_name && `· ${s.class_name}`}
                          {s.class_group && (
                            <span className="block text-xs text-slate-500">
                              Rombel {s.class_group} · {s.students} siswa
                            </span>
                          )}
                        </td>
                        <td className="px-3 py-2">
                          <Badge color={color}>{label}</Badge>
                          {s.reason && <p className="mt-1 text-xs text-slate-500">{s.reason}</p>}
                          {s.skipped_subjects?.length > 0 && (
                            <p className="mt-1 text-xs text-slate-500">
                              Mapel kosong (tidak diajarkan): {s.skipped_subjects.join(', ')}
                            </p>
                          )}
                        </td>
                        <td className="px-3 py-2">
                          {s.status !== 'imported' ? (
                            '–'
                          ) : s.mismatches.length === 0 ? (
                            <Badge color="green">Rata-rata sama</Badge>
                          ) : (
                            <>
                              <Badge color="red">{s.mismatches.length} siswa beda</Badge>
                              <ul className="mt-1 space-y-0.5 text-xs text-red-800">
                                {s.mismatches.slice(0, 10).map((m) => (
                                  <li key={m.student}>
                                    {m.student}: leger {m.file}, rapor {m.lms ?? '–'}
                                  </li>
                                ))}
                              </ul>
                            </>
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
