import { CheckCheck, FileText, Printer } from 'lucide-react'
import { useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { lettersApi } from '../../api/monitoring'
import Alert from '../../components/Alert'
import Button from '../../components/Button'
import EmptyState from '../../components/EmptyState'
import LetterDocument from '../../components/monitoring/LetterDocument'
import PageHeader from '../../components/PageHeader'
import Spinner from '../../components/Spinner'
import useFetch from '../../hooks/useFetch'
import { getErrorMessage } from '../../utils/errors'
import { letterDate } from '../../utils/letters'
import { formatDateTime } from '../../utils/monitoring'

const loadMine = () => lettersApi.list({ mine: 1 })

// Surat Saya (guru): surat teguran dari Kepala Sekolah, lengkap dengan kop resmi.
// Tautan dari WhatsApp membuka /surat?id=<id> langsung ke surat itu.
export default function MyLettersPage() {
  const [searchParams, setSearchParams] = useSearchParams()
  const { data, error, loading, reload } = useFetch(loadMine)
  const [message, setMessage] = useState({ type: '', text: '' })
  const selectedId = Number(searchParams.get('id')) || data?.[0]?.id
  const letter = data?.find((item) => item.id === selectedId)

  const markRead = async () => {
    try {
      await lettersApi.read(letter.id)
      setMessage({ type: 'success', text: 'Terima kasih, surat ditandai sudah dibaca.' })
      reload()
    } catch (err) {
      setMessage({ type: 'error', text: getErrorMessage(err) })
    }
  }

  return (
    <div>
      <PageHeader
        title="Surat Saya"
        description="Surat dari Kepala Sekolah untuk Anda. Tandai sudah dibaca setelah membacanya."
      />
      {error && <Alert type="error">{error}</Alert>}
      {loading && !data && (
        <div className="py-16 text-center text-brand-600">
          <Spinner className="size-8" />
        </div>
      )}
      {data && data.length === 0 && (
        <EmptyState title="Belum ada surat">Tidak ada surat untuk Anda.</EmptyState>
      )}
      {data && data.length > 0 && (
        <div className="grid gap-6 lg:grid-cols-[18rem_1fr]">
          <ul className="space-y-2">
            {data.map((item) => (
              <li key={item.id}>
                <button
                  type="button"
                  onClick={() => {
                    setMessage({ type: '', text: '' })
                    setSearchParams({ id: item.id })
                  }}
                  className={`w-full rounded-xl p-3 text-left ring-1 ${
                    item.id === selectedId
                      ? 'bg-brand-50 ring-brand-300'
                      : 'bg-white ring-slate-200 hover:bg-slate-50'
                  }`}
                >
                  <span className="flex items-center gap-2 text-sm font-semibold text-slate-900">
                    <FileText className="size-4 text-brand-600" aria-hidden="true" />
                    {item.level_label}
                    {!item.read_at && item.status === 'sent' && (
                      <span className="rounded-full bg-red-600 px-1.5 text-[10px] text-white">
                        Baru
                      </span>
                    )}
                  </span>
                  <span className="block text-xs text-slate-500">
                    {item.number} · {letterDate(item.issued_on)}
                  </span>
                  {item.status === 'cancelled' && (
                    <span className="text-xs text-slate-500">Dibatalkan</span>
                  )}
                </button>
              </li>
            ))}
          </ul>
          {letter && (
            <div className="space-y-3">
              <Alert type={message.type || 'info'}>{message.text}</Alert>
              <div className="flex flex-wrap items-center gap-2">
                {letter.status === 'sent' &&
                  (letter.read_at ? (
                    <span className="text-sm text-brand-700">
                      Sudah dibaca {formatDateTime(letter.read_at)}
                    </span>
                  ) : (
                    <Button onClick={markRead}>
                      <CheckCheck className="size-4" aria-hidden="true" /> Saya sudah membaca
                    </Button>
                  ))}
                <Link
                  to={`/cetak/surat/${letter.id}`}
                  className="inline-flex items-center gap-2 rounded-lg bg-white px-4 py-2 text-sm font-medium text-slate-700 ring-1 ring-slate-300 hover:bg-slate-50"
                >
                  <Printer className="size-4" aria-hidden="true" /> Cetak / PDF
                </Link>
              </div>
              <div className="overflow-x-auto rounded-xl bg-white shadow-sm ring-1 ring-slate-200">
                <LetterDocument letter={letter} />
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  )
}
