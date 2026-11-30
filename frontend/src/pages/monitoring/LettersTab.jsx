import { Ban, FileText } from 'lucide-react'
import { useState } from 'react'
import { lettersApi } from '../../api/monitoring'
import Alert from '../../components/Alert'
import Button from '../../components/Button'
import EmptyState from '../../components/EmptyState'
import LetterDocument from '../../components/monitoring/LetterDocument'
import Modal from '../../components/Modal'
import Spinner from '../../components/Spinner'
import { inputClass } from '../../components/TextField'
import useFetch from '../../hooks/useFetch'
import { getErrorMessage } from '../../utils/errors'
import { letterDate, letterStatus } from '../../utils/letters'
import LetterShare from './LetterShare'

const TONES = {
  green: 'bg-brand-50 text-brand-700 ring-brand-200',
  amber: 'bg-amber-50 text-amber-700 ring-amber-200',
  slate: 'bg-slate-100 text-slate-500 ring-slate-200',
}

export function LetterStatusBadge({ letter }) {
  const state = letterStatus(letter)
  return (
    <span
      className={`inline-flex rounded-full px-2.5 py-0.5 text-xs font-semibold ring-1 ${TONES[state.tone]}`}
    >
      {state.label}
    </span>
  )
}

/** Daftar surat (dipakai tab Surat Teguran dan rincian guru). */
export function LetterList({ letters, onOpen }) {
  if (letters.length === 0) {
    return <p className="text-sm text-slate-500">Belum ada surat teguran.</p>
  }
  return (
    <ul className="divide-y divide-slate-100">
      {letters.map((letter) => (
        <li key={letter.id} className="flex flex-wrap items-center justify-between gap-2 py-2">
          <button type="button" onClick={() => onOpen(letter)} className="text-left">
            <span className="block text-sm font-medium text-slate-800 hover:text-brand-700 hover:underline">
              {letter.level_label} · {letter.teacher_name}
            </span>
            <span className="text-xs text-slate-500">
              {letter.number} · {letterDate(letter.issued_on)}
            </span>
          </button>
          <LetterStatusBadge letter={letter} />
        </li>
      ))}
    </ul>
  )
}

/** Surat terbit: dokumen ber-kop, kirim ulang (WA/cetak), dan batalkan (Kepala Sekolah).
 * Beri `key={letter?.id}` agar isian direset saat surat lain dibuka. */
export function LetterViewModal({ letter, canIssue, onClose, onChanged }) {
  const [current, setCurrent] = useState(letter)
  const [cancelling, setCancelling] = useState(false)
  const [reason, setReason] = useState('')
  const [error, setError] = useState('')

  const update = (updated) => {
    setCurrent(updated)
    onChanged?.(updated)
  }
  const cancel = async () => {
    setError('')
    try {
      update(await lettersApi.cancel(current.id, reason))
      setCancelling(false)
    } catch (err) {
      setError(getErrorMessage(err))
    }
  }
  return (
    <Modal open={Boolean(letter)} onClose={onClose} title={current?.number ?? 'Surat'} size="lg">
      {current && (
        <div className="space-y-4">
          {canIssue && <LetterShare letter={current} onChanged={update} />}
          <Alert type="error">{error}</Alert>
          {canIssue && current.status !== 'cancelled' && (
            <div className="flex flex-wrap items-end gap-2">
              {cancelling ? (
                <>
                  <input
                    value={reason}
                    onChange={(e) => setReason(e.target.value)}
                    placeholder="Alasan pembatalan"
                    maxLength={200}
                    aria-label="Alasan pembatalan"
                    className={`${inputClass} max-w-sm ring-slate-300`}
                  />
                  <Button variant="danger" size="sm" onClick={cancel} disabled={!reason.trim()}>
                    Batalkan surat
                  </Button>
                  <Button variant="ghost" size="sm" onClick={() => setCancelling(false)}>
                    Tidak jadi
                  </Button>
                </>
              ) : (
                <Button variant="ghost" size="sm" onClick={() => setCancelling(true)}>
                  <Ban className="size-3.5" aria-hidden="true" /> Batalkan surat
                </Button>
              )}
            </div>
          )}
          <div className="overflow-x-auto rounded-lg ring-1 ring-slate-200">
            <LetterDocument letter={current} />
          </div>
        </div>
      )}
    </Modal>
  )
}

// Tab Surat Teguran di halaman Monitoring: semua surat sekolah ini.
export default function LettersTab({ canIssue }) {
  const { data, error, loading, reload } = useFetch(lettersApi.list)
  const [open, setOpen] = useState(null)
  if (error) return <Alert type="error">{error}</Alert>
  if (loading && !data) {
    return (
      <div className="py-16 text-center text-brand-600">
        <Spinner className="size-8" />
      </div>
    )
  }
  return (
    <section className="rounded-xl bg-white p-4 shadow-sm ring-1 ring-slate-200">
      <h2 className="mb-1 flex items-center gap-2 font-semibold text-slate-900">
        <FileText className="size-5 text-brand-600" aria-hidden="true" /> Surat Teguran
      </h2>
      <p className="mb-3 text-sm text-slate-500">
        {canIssue
          ? 'Buat surat dari rincian guru (tab Progres Guru → klik nama guru → Buat Surat Teguran).'
          : 'Surat teguran diterbitkan oleh Kepala Sekolah.'}
      </p>
      {data.length === 0 ? (
        <EmptyState title="Belum ada surat teguran">
          Surat yang terbit akan tampil di sini.
        </EmptyState>
      ) : (
        <LetterList letters={data} onOpen={setOpen} />
      )}
      <LetterViewModal
        key={open?.id ?? 'none'}
        letter={open}
        canIssue={canIssue}
        onClose={() => setOpen(null)}
        onChanged={reload}
      />
    </section>
  )
}
