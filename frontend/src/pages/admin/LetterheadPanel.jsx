import { FileSignature, Save } from 'lucide-react'
import { useState } from 'react'
import { letterheadApi } from '../../api/monitoring'
import Alert from '../../components/Alert'
import Button from '../../components/Button'
import Spinner from '../../components/Spinner'
import { inputClass } from '../../components/TextField'
import useFetch from '../../hooks/useFetch'
import { getErrorMessage } from '../../utils/errors'
import { letterheadLines } from '../../utils/letters'

// Kop surat resmi (surat teguran Monitoring) di tab Monitoring Pengaturan Pembelajaran.
// Nama, slogan, dan logo diambil dari Identitas Sekolah; di sini hanya pelengkapnya.

const fieldClass = `${inputClass} ring-slate-300`
const FIELDS = [
  ['foundation', 'Yayasan / instansi induk', 'Yayasan Nurul Jadid'],
  ['address', 'Alamat lengkap', 'Jl. KH. Zaini Mun’im, Paiton, Probolinggo 67291'],
  ['phone', 'Telepon', '(0335) 771732'],
  ['email', 'Email', 'smk@contoh.sch.id'],
  ['website', 'Website', 'smk.contoh.sch.id'],
  ['npsn', 'NPSN', '20500000'],
  ['city', 'Kota (tempat surat)', 'Probolinggo'],
  ['number_format', 'Format nomor surat', '{no}/ST/{bulan}/{tahun}'],
]

export default function LetterheadPanel({ onChanged }) {
  const { data, error, loading } = useFetch(letterheadApi.get)
  // Isian dibuat dari data yang sudah dimuat (key = muat ulang -> isian ikut baru).
  return (
    <LetterheadForm
      key={data ? 'loaded' : 'loading'}
      data={data}
      error={error}
      loading={loading}
      onChanged={onChanged}
    />
  )
}

function LetterheadForm({ data, error, loading, onChanged }) {
  const [form, setForm] = useState(() =>
    data ? Object.fromEntries(FIELDS.map(([key]) => [key, data[key] ?? ''])) : null,
  )
  const [saving, setSaving] = useState(false)
  const [saveError, setSaveError] = useState('')
  const [preview, setPreview] = useState(data)

  const save = async () => {
    setSaving(true)
    setSaveError('')
    try {
      const saved = await letterheadApi.save(form)
      setPreview(saved)
      onChanged('Kop surat disimpan.')
    } catch (err) {
      setSaveError(getErrorMessage(err))
    } finally {
      setSaving(false)
    }
  }

  return (
    <section className="rounded-xl bg-white p-4 shadow-sm ring-1 ring-slate-200">
      <h3 className="flex items-center gap-2 font-semibold text-slate-900">
        <FileSignature className="size-5 text-brand-600" aria-hidden="true" /> Kop Surat Resmi
      </h3>
      <p className="mb-3 text-sm text-slate-500">
        Dipakai pada surat teguran. Nama sekolah, slogan, dan logo diambil dari menu Identitas
        Sekolah. Format nomor: {'{no}'} nomor urut per tahun, {'{bulan}'} bulan romawi, {'{tahun}'},{' '}
        {'{kode}'} kode sekolah.
      </p>
      {error && <Alert type="error">{error}</Alert>}
      {(loading || !form) && !error && <Spinner className="size-5 text-brand-600" />}
      {form && (
        <>
          <div className="grid gap-3 sm:grid-cols-2">
            {FIELDS.map(([key, label, placeholder]) => (
              <label key={key} className="text-sm text-slate-600">
                <span className="mb-1 block font-medium">{label}</span>
                <input
                  value={form[key]}
                  placeholder={placeholder}
                  onChange={(e) => setForm({ ...form, [key]: e.target.value })}
                  className={fieldClass}
                />
              </label>
            ))}
          </div>
          <Alert type="error" className="mt-3">
            {saveError}
          </Alert>
          <div className="mt-3 flex flex-wrap items-center justify-between gap-3">
            {preview && (
              <div className="text-xs text-slate-500">
                <p className="font-semibold text-slate-700">
                  {preview.preview.school_name} — nomor berikutnya: {preview.next_number}
                </p>
                {letterheadLines(preview.preview).map((line) => (
                  <p key={line}>{line}</p>
                ))}
              </div>
            )}
            <Button onClick={save} loading={saving}>
              <Save className="size-4" aria-hidden="true" /> Simpan kop surat
            </Button>
          </div>
        </>
      )}
    </section>
  )
}
