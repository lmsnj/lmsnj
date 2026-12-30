import { Download, FileSearch, Save } from 'lucide-react'
import { useState } from 'react'
import { gradeFormApi } from '../../../api/rapor'
import Alert from '../../../components/Alert'
import Button from '../../../components/Button'
import Modal from '../../../components/Modal'
import SelectField from '../../../components/SelectField'
import Spinner from '../../../components/Spinner'
import useAuth from '../../../hooks/useAuth'
import useFetch from '../../../hooks/useFetch'
import { getErrorMessage } from '../../../utils/errors'
import { saveBlob } from '../../../utils/media'
import { formScoreNote, gradeFormRuleText } from '../../../utils/rapor'
import { isAdminRole } from '../../../utils/constants'

function Step({ number, title, children }) {
  return (
    <section className="flex gap-3">
      <span className="flex size-7 shrink-0 items-center justify-center rounded-full bg-brand-600 text-sm font-bold text-white">
        {number}
      </span>
      <div className="min-w-0 flex-1 space-y-3">
        <h3 className="pt-0.5 font-semibold text-slate-800">{title}</h3>
        {children}
      </div>
    </section>
  )
}

function SheetResult({ item, saved, averaged }) {
  if (item.locked)
    return (
      <li className="px-3 py-2">
        <b>{item.sheet}</b>: dilewati, rapor kelas ini sudah diajukan atau final.
      </li>
    )
  const pending = item.incomplete.length
  const combined = item.scores.filter((row) => row.others.length).length
  const typed = item.scores.filter((row) => row.typed).length
  return (
    <li className="px-3 py-2">
      <p className="flex flex-wrap items-center gap-x-3 gap-y-1">
        <b>{item.sheet}</b>
        <span className="text-brand-700">
          {item.ready} {saved ? 'tersimpan' : 'siap disimpan'}
        </span>
        {pending > 0 && <span className="text-red-700">{pending} belum lengkap</span>}
        {item.empty > 0 && <span className="text-slate-500">{item.empty} masih kosong</span>}
      </p>
      {combined > 0 && (
        <p className="mt-1 text-amber-800">
          {averaged
            ? `${combined} siswa juga dinilai guru lain: nilai rapornya rata-rata.`
            : `${combined} siswa sudah dinilai guru: nilai Anda menggantikannya.`}
        </p>
      )}
      {typed > 0 && (
        <p className="mt-1 text-amber-800">
          {typed} nilai yang diketik langsung di tabel {saved ? 'sudah' : 'akan'} diganti.
        </p>
      )}
      {item.scores.length > 0 && (
        <details className="mt-1">
          <summary className="cursor-pointer text-slate-600">Lihat nilai akhir</summary>
          <ul className="mt-1 grid gap-x-6 sm:grid-cols-2">
            {item.scores.map((row, index) => (
              <li key={index} className="flex justify-between gap-3">
                <span className="min-w-0">
                  {row.name}
                  <span className="block text-xs text-slate-500">
                    {formScoreNote(row, averaged)}
                  </span>
                </span>
                <b>{row.score}</b>
              </li>
            ))}
          </ul>
        </details>
      )}
      {pending > 0 && (
        <details className="mt-1">
          <summary className="cursor-pointer text-slate-600">Lihat yang belum lengkap</summary>
          <ul className="mt-1">
            {item.incomplete.map((text) => (
              <li key={text}>{text}</li>
            ))}
          </ul>
        </details>
      )}
    </li>
  )
}

// Form Nilai Guru (RPT-C07): unduh Excel semua kelas -> isi -> Periksa -> Simpan. Nilai akhir dihitung server.
export default function GradeFormModal({ term, onClose, onSaved }) {
  const { user } = useAuth()
  const mustChoose = isAdminRole(user.role)
  const overview = useFetch(gradeFormApi.overview, { term })
  const [subject, setSubject] = useState('')
  const [file, setFile] = useState(null)
  const [result, setResult] = useState(null)
  const [busy, setBusy] = useState('')
  const [errors, setErrors] = useState([])
  const subjects = overview.data?.subjects ?? []

  const run = async (name, action) => {
    setBusy(name)
    setErrors([])
    try {
      await action()
    } catch (err) {
      const records = err?.response?.data?.records
      setErrors(Array.isArray(records) ? records : [getErrorMessage(err)])
    } finally {
      setBusy('')
    }
  }
  const download = () =>
    run('download', async () => {
      const blob = await gradeFormApi.download(subject ? { term, subject } : { term })
      const url = URL.createObjectURL(blob)
      const name = subjects.find((s) => String(s.id) === subject)?.name ?? 'semua mapel'
      saveBlob(url, `Form Nilai - ${name}.xlsx`)
      URL.revokeObjectURL(url)
    })
  const send = (dryRun) =>
    run(dryRun ? 'check' : 'save', async () => {
      const data = await gradeFormApi.import({ term, file, dryRun })
      setResult(data)
      if (!dryRun) {
        overview.reload()
        onSaved(`${data.ready} nilai dari Form Nilai Guru tersimpan.`)
      }
    })

  return (
    <Modal
      open
      title="Form Nilai Guru"
      size="lg"
      onClose={onClose}
      footer={
        <>
          <Button variant="secondary" onClick={onClose}>
            Tutup
          </Button>
          <Button
            variant="secondary"
            onClick={() => send(true)}
            disabled={!file || Boolean(busy)}
            loading={busy === 'check'}
          >
            <FileSearch className="size-4" aria-hidden="true" /> Periksa
          </Button>
          <Button
            onClick={() => send(false)}
            disabled={!result?.dry_run || !result.ready || Boolean(busy)}
            loading={busy === 'save'}
          >
            <Save className="size-4" aria-hidden="true" /> Simpan
            {result?.dry_run && result.ready > 0 ? ` ${result.ready} nilai` : ''}
          </Button>
        </>
      }
    >
      <Alert type="error">{overview.error}</Alert>
      {!overview.data ? (
        !overview.error && (
          <div className="py-10 text-center text-brand-600">
            <Spinner className="size-6" />
          </div>
        )
      ) : !subjects.length ? (
        <Alert type="info">
          Belum ada mapel untuk Anda di semester ini. Minta operator mengisi nama guru di Pengaturan
          &gt; Struktur Kurikulum.
        </Alert>
      ) : (
        <div className="space-y-6">
          <Step number={1} title="Unduh form">
            <div className="flex flex-wrap items-end gap-3">
              <SelectField
                label="Mapel"
                value={subject}
                onChange={(e) => setSubject(e.target.value)}
                options={[
                  { value: '', label: mustChoose ? 'Pilih mapel' : 'Semua mapel saya' },
                  ...subjects.map((s) => ({
                    value: String(s.id),
                    label: `${s.name} (${s.class_groups.length} kelas)`,
                  })),
                ]}
              />
              <Button
                onClick={download}
                disabled={(mustChoose && !subject) || Boolean(busy)}
                loading={busy === 'download'}
              >
                <Download className="size-4" aria-hidden="true" /> Unduh Excel
              </Button>
            </div>
            {!mustChoose && (
              <ul className="divide-y divide-slate-100 rounded-lg text-sm ring-1 ring-slate-200">
                {subjects.map((s) => (
                  <li key={s.id} className="flex flex-wrap justify-between gap-2 px-3 py-2">
                    <span>
                      {s.name}{' '}
                      <span className="text-slate-500">
                        ({s.class_groups.map((g) => g.name).join(', ')})
                      </span>
                    </span>
                    <span className="text-slate-600">
                      {s.from_form} dari {s.students} siswa sudah Anda isi lewat form
                    </span>
                  </li>
                ))}
              </ul>
            )}
          </Step>
          <Step number={2} title="Isi kotak kuning di Excel">
            <p className="text-sm text-slate-600">
              Satu lembar per kelas dan mapel. Nilai SAS asli diambil langsung dari ujian di LMS
              (kolom T); yang kosong diketik sendiri. Jika kolom SAS tampak kosong, klik Enable
              Editing di Excel. {gradeFormRuleText(overview.data.rules)}
            </p>
            <ul className="list-disc space-y-1 pl-5 text-sm text-slate-600">
              <li>
                <b>Formatif Hardskill 1–8</b>: nilai 0–100 dari tugas, praktik, atau ulangan harian.
                Isi sebanyak penilaian yang ada, minimal satu.
              </li>
              <li>
                <b>Softskill</b> (sikap dan karakter siswa): angka 1–5.{' '}
                {overview.data.rules.softskill
                  .map((aspect, index) => `${'ABCD'[index]} = ${aspect.label}`)
                  .join(', ')}
                . 5 = sangat baik, 4 = baik, 3 = cukup, 2 = kurang, 1 = sangat kurang; penjelasannya
                ada di lembar Petunjuk. Boleh dikosongkan, tidak dihitung dalam nilai rapor.
              </li>
              <li>
                <b>Mapel diampu 2 guru atau lebih</b>: semua guru boleh mengisi, masing-masing di
                formnya sendiri. Jika semua mengisi, nilai rapor adalah rata-ratanya; jika hanya
                satu yang mengisi, nilainya yang dipakai.
              </li>
            </ul>
          </Step>
          <Step number={3} title="Unggah lagi">
            <label className="block text-sm">
              <span className="mb-1 block font-medium text-slate-700">File Excel (.xlsx)</span>
              <input
                type="file"
                accept=".xlsx"
                onChange={(e) => {
                  setFile(e.target.files?.[0] ?? null)
                  setResult(null)
                  setErrors([])
                }}
                className="max-w-full text-sm"
              />
            </label>
            <p className="text-xs text-slate-500">
              Siswa yang nilainya belum lengkap dilewati, tidak dihitung 0. Boleh diunggah
              berkali-kali.
            </p>
            {errors.length > 0 && (
              <Alert type="error">
                <p className="font-medium">Belum ada yang disimpan. Perbaiki dulu:</p>
                <ul className="mt-1 list-disc pl-5">
                  {errors.map((text) => (
                    <li key={text}>{text}</li>
                  ))}
                </ul>
              </Alert>
            )}
            {result && (
              <ul className="divide-y divide-slate-100 rounded-lg text-sm ring-1 ring-slate-200">
                {result.sheets.map((item) => (
                  <SheetResult
                    key={item.sheet}
                    item={item}
                    saved={!result.dry_run}
                    averaged={result.averaged}
                  />
                ))}
              </ul>
            )}
          </Step>
        </div>
      )}
    </Modal>
  )
}
