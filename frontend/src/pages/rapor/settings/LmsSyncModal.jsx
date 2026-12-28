import { CheckCircle2, Info } from 'lucide-react'
import { useState } from 'react'
import { lmsSyncApi } from '../../../api/rapor'
import Alert from '../../../components/Alert'
import Button from '../../../components/Button'
import Modal from '../../../components/Modal'
import SelectField from '../../../components/SelectField'
import Spinner from '../../../components/Spinner'
import useFetch from '../../../hooks/useFetch'
import { getErrorMessage } from '../../../utils/errors'
import { mergedMajors, syncCountLines } from '../../../utils/rapor'

// Ambil dari LMS: jurusan, kelas, siswa (+ mapel) LMS menjadi program, rombel, buku induk & anggota rombel.
// Pola Periksa -> Simpan; data LMS hanya dibaca.

const NOTES = [
  ['nis_clash', 'Nomor induk bentrok (tidak diisi)', 'amber'],
  ['no_nis', 'Siswa tanpa nomor induk (lengkapi lewat Impor Excel buku induk)', 'amber'],
  ['name_differs', 'Nama berbeda antara buku induk dan LMS (tidak diubah)', 'slate'],
  ['moved', 'Pindah rombel mengikuti kelas LMS', 'slate'],
  ['not_in_lms', 'Anggota rombel yang tidak ada di kelas LMS', 'amber'],
  ['removed', 'Dikeluarkan dari rombel', 'slate'],
  ['skipped_rooms', 'Kelas LMS dilewati', 'amber'],
]

function NoteList({ notes }) {
  return NOTES.filter(([key]) => notes?.[key]?.total).map(([key, label, color]) => {
    const note = notes[key]
    return (
      <details
        key={key}
        className={`rounded-lg p-3 text-sm ring-1 ${
          color === 'amber' ? 'bg-amber-50 ring-amber-200' : 'bg-slate-50 ring-slate-200'
        }`}
      >
        <summary className="cursor-pointer font-medium text-slate-800">
          {label} ({note.total})
        </summary>
        <ul className="mt-2 list-disc space-y-0.5 pl-5 text-slate-600">
          {note.items.map((item) => (
            <li key={item}>{item}</li>
          ))}
          {note.total > note.items.length && (
            <li>... dan {note.total - note.items.length} lainnya</li>
          )}
        </ul>
      </details>
    )
  })
}

export default function LmsSyncModal({ onClose, onSaved }) {
  const [year, setYear] = useState('')
  const info = useFetch(lmsSyncApi.options, year ? { academic_year: year } : undefined)
  const [codes, setCodes] = useState({})
  const [curricula, setCurricula] = useState(true)
  const [removeMissing, setRemoveMissing] = useState(false)
  const [preview, setPreview] = useState(null)
  const [saved, setSaved] = useState(null)
  const [busy, setBusy] = useState('')
  const [error, setError] = useState('')

  const majors = info.data?.majors ?? []
  const activeYear = year || info.data?.academic_year || ''
  const merged = mergedMajors(majors, codes)
  const payload = (dryRun) => ({
    academic_year: activeYear,
    codes: Object.fromEntries(majors.map((m) => [m.major, codes[m.major] ?? m.code])),
    curricula,
    remove_missing: removeMissing,
    dry_run: dryRun,
  })
  const changed = () => {
    setPreview(null)
    setError('')
  }
  const run = async (dryRun) => {
    setBusy(dryRun ? 'check' : 'save')
    setError('')
    try {
      const result = await lmsSyncApi.run(payload(dryRun))
      if (dryRun) setPreview(result)
      else {
        setSaved(result)
        onSaved()
      }
    } catch (err) {
      setError(getErrorMessage(err))
    } finally {
      setBusy('')
    }
  }

  const result = saved ?? preview
  const lines = syncCountLines(result?.counts)
  const footer = saved ? (
    <Button onClick={onClose}>Selesai</Button>
  ) : (
    <>
      <Button variant="secondary" onClick={onClose}>
        Batal
      </Button>
      <Button
        variant="secondary"
        onClick={() => run(true)}
        loading={busy === 'check'}
        disabled={!majors.length}
      >
        Periksa
      </Button>
      <Button onClick={() => run(false)} loading={busy === 'save'} disabled={!preview}>
        Simpan
      </Button>
    </>
  )

  return (
    <Modal open size="lg" title="Ambil dari LMS" onClose={onClose} footer={footer}>
      <div className="space-y-4">
        <p className="flex gap-2 rounded-lg bg-brand-50 p-3 text-sm text-brand-900">
          <Info className="mt-0.5 size-4 shrink-0" aria-hidden="true" />
          Jurusan, kelas, wali kelas, dan siswa diambil dari data LMS (hanya dibaca). Aman diulang
          kapan saja (mis. ada siswa baru atau pindah kelas): data yang sudah ada hanya dilengkapi,
          tidak ditimpa. Data pribadi buku induk (NISN, lahir, orang tua) tetap dari Impor Excel di
          menu Buku Induk.
        </p>
        <Alert type="error">{info.error || error}</Alert>
        {!info.data ? (
          !info.error && (
            <div className="py-8 text-center text-brand-600">
              <Spinner className="size-6" />
            </div>
          )
        ) : (
          <>
            <SelectField
              label="Tahun ajaran kelas LMS"
              value={activeYear}
              disabled={Boolean(saved)}
              onChange={(e) => {
                setYear(e.target.value)
                setCodes({})
                changed()
              }}
              options={info.data.academic_years.map((y) => ({ value: y, label: y }))}
            />
            <div>
              <h4 className="mb-1 font-semibold text-slate-800">Jurusan → Program Keahlian</h4>
              <p className="mb-2 text-sm text-slate-500">
                Jurusan dengan kode yang sama digabung menjadi satu program (mis. &quot;RPL&quot;
                dan &quot;Rekayasa Perangkat Lunak&quot;). Ubah kode bila perlu.
              </p>
              <div className="overflow-x-auto rounded-lg ring-1 ring-slate-200">
                <table className="w-full text-sm">
                  <thead className="bg-slate-50 text-left text-slate-600">
                    <tr>
                      <th className="px-3 py-2">Jurusan di LMS</th>
                      <th className="px-3 py-2">Kelas</th>
                      <th className="px-3 py-2">Kode program</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {majors.map((m) => {
                      const code = (codes[m.major] ?? m.code).trim().toUpperCase()
                      return (
                        <tr key={m.major}>
                          <td className="px-3 py-2 font-medium text-slate-800">{m.major}</td>
                          <td className="px-3 py-2 text-slate-500">{m.classrooms.join(', ')}</td>
                          <td className="px-3 py-2">
                            <input
                              aria-label={`Kode program ${m.major}`}
                              className="w-28 rounded-lg border border-slate-300 px-2 py-1 text-base uppercase sm:text-sm"
                              value={codes[m.major] ?? m.code}
                              disabled={Boolean(saved)}
                              maxLength={20}
                              onChange={(e) => {
                                setCodes({ ...codes, [m.major]: e.target.value })
                                changed()
                              }}
                            />
                            <span className="ml-2 text-xs text-slate-500">
                              {m.program ? 'program sudah ada' : merged[code] ? 'digabung' : 'baru'}
                            </span>
                          </td>
                        </tr>
                      )
                    })}
                  </tbody>
                </table>
              </div>
            </div>
            <div className="space-y-2 text-sm text-slate-700">
              <label className="flex items-start gap-2">
                <input
                  type="checkbox"
                  className="mt-0.5"
                  checked={curricula}
                  disabled={Boolean(saved)}
                  onChange={(e) => {
                    setCurricula(e.target.checked)
                    changed()
                  }}
                />
                Isi Struktur Kurikulum dari mapel yang diajarkan di kelas LMS (pengampu). Mapel baru
                masuk kelompok &quot;Belum dikelompokkan&quot;; kelompok & urutan diatur sesudahnya.
              </label>
              <label className="flex items-start gap-2">
                <input
                  type="checkbox"
                  className="mt-0.5"
                  checked={removeMissing}
                  disabled={Boolean(saved)}
                  onChange={(e) => {
                    setRemoveMissing(e.target.checked)
                    changed()
                  }}
                />
                Keluarkan anggota rombel yang tidak ada lagi di kelas LMS (yang sudah punya nilai
                tetap disimpan).
              </label>
            </div>
          </>
        )}
        {result && (
          <div className="space-y-2">
            <h4 className="flex items-center gap-2 font-semibold text-slate-800">
              {saved && <CheckCircle2 className="size-4 text-brand-600" aria-hidden="true" />}
              {saved ? 'Tersimpan' : 'Hasil pemeriksaan (belum disimpan)'}
            </h4>
            {lines.length ? (
              <ul className="list-disc space-y-0.5 pl-5 text-sm text-slate-700">
                {lines.map((line) => (
                  <li key={line}>{line}</li>
                ))}
              </ul>
            ) : (
              <p className="text-sm text-slate-500">
                Semua data sudah sama dengan LMS, tidak ada yang berubah.
              </p>
            )}
            <NoteList notes={result.notes} />
          </div>
        )}
      </div>
    </Modal>
  )
}
