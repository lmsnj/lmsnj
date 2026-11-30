import { ArrowLeft, Printer } from 'lucide-react'
import { useNavigate, useParams } from 'react-router-dom'
import { lettersApi } from '../../api/monitoring'
import Alert from '../../components/Alert'
import Button from '../../components/Button'
import LetterDocument from '../../components/monitoring/LetterDocument'
import Spinner from '../../components/Spinner'
import useFetch from '../../hooks/useFetch'

// Cetak / simpan PDF satu surat teguran (di luar tata letak menu agar hasil cetak bersih).
export default function LetterPrintPage() {
  const { id } = useParams()
  const navigate = useNavigate()
  const { data, error } = useFetch(lettersApi.get, id)
  return (
    <div className="min-h-screen bg-slate-200 print:bg-white">
      <div className="sticky top-0 z-10 flex flex-wrap items-center justify-between gap-3 bg-white px-4 py-3 shadow-sm print:hidden">
        <div className="flex items-center gap-3">
          <button
            type="button"
            onClick={() => navigate(-1)}
            className="inline-flex size-9 items-center justify-center rounded-full text-slate-700 ring-1 ring-slate-200 hover:bg-slate-100"
            aria-label="Kembali"
          >
            <ArrowLeft className="size-4" aria-hidden="true" />
          </button>
          <div>
            <h1 className="font-semibold text-slate-900">Cetak Surat {data?.number ?? ''}</h1>
            <p className="text-xs text-slate-500">Pilih "Simpan sebagai PDF" di dialog cetak.</p>
          </div>
        </div>
        <Button onClick={() => window.print()} disabled={!data}>
          <Printer className="size-4" aria-hidden="true" /> Cetak
        </Button>
      </div>
      <div className="p-4 print:p-0">
        {error && (
          <div className="mx-auto max-w-3xl">
            <Alert type="error">{error}</Alert>
          </div>
        )}
        {!data && !error && (
          <div className="py-16 text-center text-brand-600">
            <Spinner className="size-8" />
          </div>
        )}
        {data && (
          <div className="mx-auto max-w-[210mm] bg-white shadow-md print:shadow-none">
            <LetterDocument letter={data} />
          </div>
        )}
      </div>
    </div>
  )
}
