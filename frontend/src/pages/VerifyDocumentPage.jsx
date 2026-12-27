import { CircleX, Search, ShieldCheck } from 'lucide-react'
import { useState } from 'react'
import { useNavigate, useParams } from 'react-router-dom'
import { documentsApi } from '../api/rapor'
import Alert from '../components/Alert'
import Button from '../components/Button'
import Spinner from '../components/Spinner'
import SchoolLogo from '../components/brand/SchoolLogo'
import useBranding from '../hooks/useBranding'
import useFetch from '../hooks/useFetch'
import { formatDate } from '../utils/media'
import { formatVerificationCode } from '../utils/rapor'

// Halaman verifikasi keaslian dokumen rapor (RPT-H11, H12): dibuka dari QR di dokumen, TANPA login, ramah HP.
// Hanya identitas dokumen yang ditampilkan (tanpa nilai & alamat; NISN disamarkan oleh backend).

const loadDocument = ({ code }) => (code ? documentsApi.verify(code) : Promise.resolve(null))

function Detail({ label, value }) {
  if (!value) return null
  return (
    <div className="grid grid-cols-[8.5rem_1fr] gap-2 py-2 text-sm">
      <dt className="text-slate-500">{label}</dt>
      <dd className="font-medium text-slate-900">{value}</dd>
    </div>
  )
}

function CodeForm({ initial }) {
  const navigate = useNavigate()
  const [value, setValue] = useState(initial ?? '')
  const submit = (event) => {
    event.preventDefault()
    const clean = formatVerificationCode(value)
    if (clean) navigate(`/verifikasi/${clean.replace(/-/g, '')}`)
  }
  return (
    <form onSubmit={submit} className="flex gap-2">
      <label htmlFor="verify-code" className="sr-only">
        Kode verifikasi
      </label>
      <input
        id="verify-code"
        value={value}
        onChange={(e) => setValue(formatVerificationCode(e.target.value))}
        placeholder="XXXX-XXXX-XXXX"
        autoComplete="off"
        className="min-w-0 flex-1 rounded-lg border border-slate-300 px-3 py-2 font-mono text-base tracking-wider uppercase sm:text-sm"
      />
      <Button type="submit">
        <Search className="size-4" aria-hidden="true" /> Periksa
      </Button>
    </form>
  )
}

function Result({ doc }) {
  const Icon = doc.valid ? ShieldCheck : CircleX
  return (
    <article className="overflow-hidden rounded-2xl bg-white shadow-sm ring-1 ring-slate-200">
      <div
        className={`px-6 py-7 text-center text-white ${doc.valid ? 'bg-brand-700' : 'bg-red-700'}`}
      >
        <span className="mx-auto flex size-20 items-center justify-center rounded-full bg-white/15 ring-8 ring-white/10">
          <Icon className="size-11" aria-hidden="true" />
        </span>
        <h2 className="mt-5 text-2xl font-bold">
          {doc.valid ? 'Dokumen asli dan berlaku' : 'Dokumen tidak berlaku'}
        </h2>
        <p className="mx-auto mt-1 max-w-sm text-sm text-white/90">
          {doc.valid
            ? `Tercatat diterbitkan oleh ${doc.school.name}.`
            : doc.replaced
              ? 'Dokumen ini sudah diterbitkan ulang. Gunakan dokumen terbaru dari sekolah.'
              : 'Dokumen ini sudah dicabut oleh sekolah.'}
        </p>
        {!doc.valid && doc.revoked_reason && !doc.replaced && (
          <p className="mt-1 text-sm text-white/90">Alasan: {doc.revoked_reason}</p>
        )}
        {!doc.valid && doc.revoked_at && (
          <p className="mt-1 text-xs text-white/80">Sejak {formatDate(doc.revoked_at)}</p>
        )}
      </div>
      <div className="px-6 pt-6 pb-2 text-center">
        <p className="text-sm text-slate-500">
          {doc.kind_label} · {doc.period}
        </p>
        <p className="mt-1 text-2xl font-bold text-balance text-slate-900">{doc.student_name}</p>
        <p className="text-sm text-slate-600">Kelas {doc.class_name}</p>
      </div>
      <dl className="divide-y divide-slate-100 px-6 pb-3">
        <Detail label="NISN" value={doc.nisn} />
        <Detail label="Nomor dokumen" value={doc.number} />
        <Detail label="Tempat, tanggal" value={doc.place_date} />
        <Detail
          label="Penanda tangan"
          value={[doc.signer_name, doc.signer_position].filter(Boolean).join(' · ')}
        />
        <Detail label="Tercatat terbit" value={formatDate(doc.issued_at)} />
        <Detail label="Kode verifikasi" value={doc.code} />
      </dl>
      {doc.valid && (
        <p className="border-t border-slate-100 bg-slate-50 px-6 py-4 text-sm text-slate-600">
          Cocokkan data ini dengan dokumen yang Anda pegang. Nilai tidak ditampilkan di sini; bila
          ragu dengan angka di dokumen, tanyakan ke sekolah.
        </p>
      )}
    </article>
  )
}

export default function VerifyDocumentPage() {
  const { code } = useParams()
  const { branding } = useBranding()
  const { data, loading, error } = useFetch(loadDocument, { code })

  let body
  if (!code) body = null
  else if (loading) {
    body = (
      <div className="py-10 text-center text-brand-600">
        <Spinner className="size-8" />
      </div>
    )
  } else if (error) {
    body = <Alert type="error">{error}</Alert>
  } else if (data) body = <Result doc={data} />

  const form = <CodeForm key={code} initial={code ? formatVerificationCode(code) : ''} />
  return (
    <div className="min-h-screen bg-surface">
      <header className="bg-white shadow-sm">
        <div className="mx-auto flex max-w-xl items-center gap-3 px-4 py-3">
          <SchoolLogo className="size-10" />
          <div>
            <p className="font-bold text-slate-900">{branding.school_name}</p>
            <p className="text-xs text-slate-500">Verifikasi Keaslian Dokumen</p>
          </div>
        </div>
      </header>
      <main className="mx-auto max-w-xl space-y-6 px-4 py-6">
        {body}
        <section className="space-y-2">
          {data && !loading ? (
            <h2 className="font-semibold text-slate-900">Periksa dokumen lain</h2>
          ) : (
            <h1 className="text-xl font-bold text-slate-900">Cek keaslian dokumen</h1>
          )}
          <p className="text-sm text-slate-600">
            Pindai QR pada rapor, transkrip, atau SKL, atau ketik kode verifikasi yang tercetak di
            bawah QR.
          </p>
          {form}
        </section>
      </main>
    </div>
  )
}
