import { Stamp, Trash2, Upload } from 'lucide-react'
import { useState } from 'react'
import { signatureImagesApi, signatureImageUrl } from '../../../api/rapor'
import Alert from '../../../components/Alert'
import AuthImage from '../../../components/AuthImage'
import Badge from '../../../components/Badge'
import Button from '../../../components/Button'
import DeleteDialog from '../../../components/DeleteDialog'
import FileInput from '../../../components/FileInput'
import SelectField from '../../../components/SelectField'
import Spinner from '../../../components/Spinner'
import TextField from '../../../components/TextField'
import useFetch from '../../../hooks/useFetch'
import useFormSubmit from '../../../hooks/useFormSubmit'
import { getErrorMessage } from '../../../utils/errors'

// Pengaturan > Tanda Tangan & Stempel (RPT-K01..K03). Tanda tangan dicocokkan dengan NAMA yang tercetak di dokumen
// (Kepala Sekolah, wali kelas, guru pembimbing), stempel satu per sekolah dan ditempel di blok Kepala Sekolah.
// Hanya dicetak di dokumen versi resmi; nonaktifkan untuk kembali ke tanda tangan basah.

const KINDS = [
  { value: 'signature', label: 'Tanda tangan' },
  { value: 'stamp', label: 'Stempel sekolah' },
]

function UploadForm({ names, onSaved }) {
  const [kind, setKind] = useState('signature')
  const [name, setName] = useState(names[0]?.name ?? '')
  const [file, setFile] = useState(null)
  const [removeBackground, setRemoveBackground] = useState(true)
  const [inputKey, setInputKey] = useState(0)

  const { submit, submitting, errors, generalError } = useFormSubmit(async () => {
    const data = new FormData()
    data.append('kind', kind)
    data.append('name', kind === 'signature' ? name : '')
    if (file) data.append('image', file)
    data.append('remove_background', removeBackground ? 'true' : 'false')
    await signatureImagesApi.upload(data)
    setFile(null)
    setInputKey((k) => k + 1)
    onSaved(kind === 'signature' ? `Tanda tangan ${name} disimpan.` : 'Stempel sekolah disimpan.')
  })

  return (
    <form
      onSubmit={(e) => {
        e.preventDefault()
        submit()
      }}
      className="space-y-3 rounded-xl bg-white p-4 shadow-sm ring-1 ring-slate-200"
    >
      <p className="font-semibold text-slate-800">Unggah Gambar</p>
      {generalError && <Alert type="error">{generalError}</Alert>}
      <div className="grid gap-3 sm:grid-cols-2">
        <SelectField
          label="Jenis"
          value={kind}
          onChange={(e) => setKind(e.target.value)}
          options={KINDS}
        />
        {kind === 'signature' && (
          <div>
            <TextField
              label="Nama penanda tangan"
              list="rapor-signer-names"
              value={name}
              error={errors.name}
              hint="Harus sama dengan nama yang tercetak di dokumen (gelar ikut; huruf besar/kecil diabaikan)."
              onChange={(e) => setName(e.target.value)}
            />
            <datalist id="rapor-signer-names">
              {names.map((n) => (
                <option key={n.name} value={n.name}>
                  {n.role}
                </option>
              ))}
            </datalist>
          </div>
        )}
      </div>
      <FileInput
        key={inputKey}
        label="File gambar (PNG/JPG, maks. 2 MB)"
        accept="image/png,image/jpeg,image/webp"
        error={errors.image}
        hint="Foto/pindaian tanda tangan dengan tinta gelap di kertas putih polos. Stempel sebaiknya PNG berlatar transparan."
        onChange={setFile}
      />
      <label className="flex items-center gap-2 text-sm text-slate-700">
        <input
          type="checkbox"
          className="size-4 rounded border-slate-300 text-brand-600"
          checked={removeBackground}
          onChange={(e) => setRemoveBackground(e.target.checked)}
        />
        Hapus latar putih otomatis (agar tidak menutupi teks & stempel)
      </label>
      <Button type="submit" loading={submitting} disabled={!file}>
        <Upload className="size-4" aria-hidden="true" /> Simpan
      </Button>
      <p className="text-xs text-slate-500">
        Mengunggah lagi untuk nama yang sama akan mengganti gambar lama.
      </p>
    </form>
  )
}

function ItemCard({ item, canEdit, onToggle, onDelete }) {
  return (
    <li className="flex flex-col gap-3 rounded-xl bg-white p-4 shadow-sm ring-1 ring-slate-200">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="min-w-0">
          <p className="font-semibold text-slate-800">
            {item.kind === 'stamp' ? 'Stempel sekolah' : item.name}
          </p>
          <p className="text-xs text-slate-500">
            {item.kind_label}
            {item.uploaded_by && ` · diunggah ${item.uploaded_by}`}
          </p>
        </div>
        <Badge color={item.is_active ? 'green' : 'gray'}>
          {item.is_active ? 'Dicetak' : 'Tidak dicetak'}
        </Badge>
      </div>
      {/* pola kotak-kotak = bagian transparan */}
      <div className="flex h-28 items-center justify-center rounded-lg bg-[repeating-conic-gradient(var(--color-slate-100)_0_25%,white_0_50%)] bg-[length:16px_16px] ring-1 ring-slate-200">
        <AuthImage
          url={signatureImageUrl(item)}
          alt={item.kind === 'stamp' ? 'Stempel sekolah' : `Tanda tangan ${item.name}`}
          className="max-h-24 max-w-full object-contain"
        />
      </div>
      {canEdit && (
        <div className="flex flex-wrap gap-2">
          <Button size="sm" variant="secondary" onClick={() => onToggle(item)}>
            {item.is_active ? 'Jangan dicetak' : 'Cetak lagi'}
          </Button>
          <Button size="sm" variant="secondary" onClick={() => onDelete(item)}>
            <Trash2 className="size-3.5" aria-hidden="true" /> Hapus
          </Button>
        </div>
      )}
    </li>
  )
}

export default function SignaturesPanel({ canEdit }) {
  const { data, error, reload } = useFetch(signatureImagesApi.list)
  const [notice, setNotice] = useState('')
  const [deleting, setDeleting] = useState(null)

  const toggle = async (item) => {
    try {
      await signatureImagesApi.update(item.id, { is_active: !item.is_active })
      reload()
    } catch (err) {
      setNotice(getErrorMessage(err))
    }
  }

  if (error) return <Alert type="error">{error}</Alert>
  if (!data)
    return (
      <div className="py-10 text-center text-brand-600">
        <Spinner className="size-6" />
      </div>
    )

  return (
    <div className="space-y-4">
      <div className="flex items-start gap-3 rounded-xl bg-white p-4 shadow-sm ring-1 ring-slate-200">
        <span className="flex size-10 shrink-0 items-center justify-center rounded-lg bg-brand-50 text-brand-700">
          <Stamp className="size-5" aria-hidden="true" />
        </span>
        <div className="min-w-0 text-sm text-slate-600">
          <p className="font-semibold text-slate-800">Tanda Tangan &amp; Stempel</p>
          <p className="mt-1">
            Gambar tanda tangan otomatis ditempel pada dokumen resmi (rapor semester, rapor PKL,
            transkrip, SKL, hasil belajar, buku induk) jika nama penanda tangannya sama. Stempel
            ditempel di samping tanda tangan Kepala Sekolah. Dokumen versi nilai murni (internal)
            tidak pernah diberi tanda tangan maupun stempel.
          </p>
        </div>
      </div>
      {notice && <Alert type="success">{notice}</Alert>}
      {canEdit && (
        <UploadForm
          names={data.names}
          onSaved={(text) => {
            setNotice(text)
            reload()
          }}
        />
      )}
      {data.items.length ? (
        <ul className="grid gap-3 md:grid-cols-2">
          {data.items.map((item) => (
            <ItemCard
              key={item.id}
              item={item}
              canEdit={canEdit}
              onToggle={toggle}
              onDelete={setDeleting}
            />
          ))}
        </ul>
      ) : (
        <Alert type="info">
          Belum ada gambar. Dokumen dicetak dengan ruang kosong untuk tanda tangan basah.
        </Alert>
      )}
      <DeleteDialog
        item={deleting}
        title="Hapus Gambar"
        message={(item) =>
          item.kind === 'stamp'
            ? 'Hapus stempel sekolah? Dokumen berikutnya dicetak tanpa stempel.'
            : `Hapus tanda tangan ${item.name}? Dokumen berikutnya dicetak dengan ruang tanda tangan basah.`
        }
        onDelete={(item) => signatureImagesApi.remove(item.id)}
        onDeleted={() => {
          setDeleting(null)
          reload()
        }}
        onClose={() => setDeleting(null)}
      />
    </div>
  )
}
