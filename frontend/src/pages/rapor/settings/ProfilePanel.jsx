import { useEffect, useState } from 'react'
import { raporApi } from '../../../api/rapor'
import Alert from '../../../components/Alert'
import Button from '../../../components/Button'
import Spinner from '../../../components/Spinner'
import TextField from '../../../components/TextField'
import useFetch from '../../../hooks/useFetch'
import useFormSubmit from '../../../hooks/useFormSubmit'

// Data sekolah untuk dokumen rapor (RPT-A01, isi sheet DATA UMUM).
const FIELDS = [
  ['name', 'Nama sekolah'],
  ['npsn', 'NPSN'],
  ['address', 'Alamat'],
  ['village', 'Desa/Kelurahan'],
  ['district', 'Kecamatan'],
  ['regency', 'Kabupaten/Kota'],
  ['province', 'Provinsi'],
  ['postal_code', 'Kode pos'],
  ['phone', 'Telepon'],
  ['website', 'Website'],
  ['email', 'Email'],
  [
    'signing_city',
    'Kota tanda tangan',
    'Tertulis sebelum tanggal di dokumen, mis. "<kota>, 8 Juli 2026".',
  ],
  [
    'remedial_max_score',
    'Batas nilai remedial',
    'Nilai rapor tertinggi dari hasil remedial LMS (mis. 75). Kosongkan = tanpa batas.',
  ],
  [
    'promotion_max_low_subjects',
    'Kriteria naik: maks. mapel berpredikat terendah',
    'Dihitung dari rapor semester Genap. Lebih dari ini = "Ditinjau rapat". Kosongkan = tidak dipakai.',
  ],
  [
    'promotion_max_absent',
    'Kriteria naik: maks. hari tanpa keterangan',
    'Jumlah Ganjil + Genap. Lebih dari ini = "Ditinjau rapat". Kosongkan = tidak dipakai.',
  ],
]

function LogoPreview({ version }) {
  const [src, setSrc] = useState(null)
  useEffect(() => {
    let url = null
    let ignore = false
    raporApi
      .logo()
      .then((blob) => {
        url = URL.createObjectURL(blob)
        if (!ignore) setSrc(url)
      })
      .catch(() => !ignore && setSrc(null))
    return () => {
      ignore = true
      if (url) URL.revokeObjectURL(url)
    }
  }, [version])
  if (!src) return <p className="text-sm text-slate-500">Belum ada logo.</p>
  return (
    <img
      src={src}
      alt="Logo sekolah"
      className="size-20 rounded-lg object-contain ring-1 ring-slate-200"
    />
  )
}

export default function ProfilePanel({ canEdit }) {
  const profile = useFetch(raporApi.profile)
  const [notice, setNotice] = useState('')
  if (profile.error) return <Alert type="error">{profile.error}</Alert>
  if (!profile.data) return <Spinner className="size-6 text-brand-600" />
  // key: form diisi ulang dari server setiap kali data tersimpan.
  return (
    <ProfileForm
      key={profile.data.updated_at}
      initial={profile.data}
      canEdit={canEdit}
      notice={notice}
      onSaved={() => {
        setNotice('Data sekolah disimpan. Semua dokumen rapor memakai data ini.')
        profile.reload()
      }}
    />
  )
}

function ProfileForm({ initial, canEdit, notice, onSaved }) {
  const [form, setForm] = useState(initial)
  const [logo, setLogo] = useState(null)

  const { submit, submitting, errors, generalError } = useFormSubmit(async () => {
    const data = new FormData()
    for (const [name] of FIELDS) data.append(name, form[name] ?? '')
    if (logo) data.append('logo', logo)
    await raporApi.saveProfile(data)
    onSaved()
  })

  return (
    <form
      onSubmit={submit}
      className="rounded-xl bg-white p-4 shadow-sm ring-1 ring-slate-200 sm:p-5"
    >
      <h2 className="text-lg font-semibold text-slate-900">Data Sekolah</h2>
      <p className="mb-4 text-sm text-slate-500">
        Identitas yang dicetak di rapor, transkrip, dan buku induk.
      </p>
      <Alert type="success" className="mb-3">
        {notice}
      </Alert>
      <Alert type="error" className="mb-3">
        {generalError}
      </Alert>
      <fieldset disabled={!canEdit} className="grid min-w-0 gap-4 sm:grid-cols-2">
        {FIELDS.map(([name, label, hint]) => (
          <TextField
            key={name}
            label={label}
            hint={hint}
            error={errors[name]}
            value={form[name] ?? ''}
            onChange={(e) => setForm({ ...form, [name]: e.target.value })}
          />
        ))}
        <div className="sm:col-span-2">
          <span className="mb-1 block text-sm font-medium text-slate-700">Logo</span>
          <div className="flex flex-wrap items-center gap-4">
            <LogoPreview version={initial.updated_at} />
            {canEdit && (
              <input
                type="file"
                accept="image/png,image/jpeg,image/webp"
                onChange={(e) => setLogo(e.target.files?.[0] ?? null)}
                className="text-sm"
              />
            )}
          </div>
          {errors.logo && <p className="mt-1 text-xs text-red-600">{errors.logo}</p>}
        </div>
      </fieldset>
      {canEdit && (
        <div className="mt-5 flex justify-end">
          <Button type="submit" loading={submitting}>
            Simpan Data Sekolah
          </Button>
        </div>
      )}
    </form>
  )
}
