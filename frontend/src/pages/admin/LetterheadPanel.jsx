import { FileSignature, Save } from 'lucide-react'
import { useState } from 'react'
import { letterheadApi } from '../../api/monitoring'
import Alert from '../../components/Alert'
import Button from '../../components/Button'
import Spinner from '../../components/Spinner'
import { inputClass } from '../../components/TextField'
import useFetch from '../../hooks/useFetch'
import { getErrorMessage } from '../../utils/errors'
import LetterheadHeader from '../../components/monitoring/LetterheadHeader'

// Kop surat resmi (surat teguran Monitoring) di tab Monitoring Pengaturan Pembelajaran.
// Nama, slogan, dan logo diambil dari Identitas Sekolah; di sini hanya pelengkapnya.

const fieldClass = `${inputClass} ring-slate-300`
// [kunci, label, contoh]. Baris kop (urut atas ke bawah): yayasan, nama lengkap, keterangan, wilayah.
const FIELDS = [
  ['foundation', 'Baris 1 — Yayasan / instansi induk', 'YAYASAN NURUL JADID'],
  ['official_name', 'Baris 2 — Nama lengkap sekolah', 'SEKOLAH MENENGAH KEJURUAN NURUL JADID'],
  ['tagline', 'Baris 3 — Keterangan (tanpa tanda petik)', 'Terakreditasi'],
  ['region', 'Baris 4 — Wilayah', 'PAITON PROBOLINGGO'],
  ['address', 'Alamat', 'Jln. KH. Zaini Mun’im Karanganyar'],
  ['phone', 'Telepon', '0335 – 774585'],
  ['fax', 'Fax', '0335 – 774121'],
  ['email', 'Email', 'smknurja.paiton@gmail.com'],
  ['website', 'Website', 'smknj.sch.id'],
  ['npsn', 'NPSN (kosongkan jika tidak ditampilkan)', ''],
  ['city', 'Kota (tempat & tanggal surat)', 'Probolinggo'],
  ['number_format', 'Format nomor surat', 'NJ-H/18/{no}/A.IX/{bulan}.{tahun}'],
  ['greeting_open', 'Salam pembuka (kosong = "Dengan hormat,")', "Assalamu'alaikum War. Wab."],
  ['greeting_close', 'Salam penutup (boleh kosong)', "Wassalamu'alaikum War. Wab."],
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
        Dipakai pada surat teguran dan cetak laporan Monitoring. Logo diambil dari menu Identitas
        Sekolah; baris 2 kosong = nama di Identitas Sekolah. Format nomor: {'{no}'} nomor urut per
        tahun, {'{bulan}'} bulan romawi, {'{tahun}'}, {'{kode}'} kode sekolah.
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
          {/* Pratinjau langsung dari isian (sebelum disimpan). */}
          {preview && (
            <div className="mt-4 overflow-x-auto rounded-lg bg-white p-4 ring-1 ring-slate-200">
              <LetterheadHeader
                head={{
                  ...preview.preview,
                  ...form,
                  official_name: form.official_name || preview.preview.school_name,
                }}
              />
            </div>
          )}
          <Alert type="error" className="mt-3">
            {saveError}
          </Alert>
          <div className="mt-3 flex flex-wrap items-center justify-between gap-3">
            {preview && (
              <p className="text-xs text-slate-500">
                Nomor surat berikutnya: <b>{preview.next_number}</b>
              </p>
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
