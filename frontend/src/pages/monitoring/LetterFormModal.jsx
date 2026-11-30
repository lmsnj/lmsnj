import { Eye, PenLine, Send } from 'lucide-react'
import { useEffect, useState } from 'react'
import { letterheadApi, lettersApi } from '../../api/monitoring'
import Alert from '../../components/Alert'
import Button from '../../components/Button'
import LetterDocument from '../../components/monitoring/LetterDocument'
import Modal from '../../components/Modal'
import Spinner from '../../components/Spinner'
import { inputClass } from '../../components/TextField'
import useAuth from '../../hooks/useAuth'
import { getErrorMessage } from '../../utils/errors'
import LetterShare from './LetterShare'

const fieldClass = `${inputClass} ring-slate-300`
const LEVELS = [
  { value: 1, label: 'Teguran I' },
  { value: 2, label: 'Teguran II' },
  { value: 3, label: 'Teguran III' },
]
const today = () => new Date().toLocaleDateString('sv-SE') // YYYY-MM-DD waktu lokal

// Kepala Sekolah menyusun surat teguran: isi otomatis dari data Monitoring, bisa diedit,
// pratinjau ber-kop, lalu Terbitkan -> kirim lewat aplikasi/WA/cetak.
// Beri `key={teacherId}` agar isian kosong lagi setiap kali dibuka untuk guru lain.
export default function LetterFormModal({ teacherId, params, onClose, onIssued }) {
  const { user } = useAuth()
  const [draft, setDraft] = useState(null)
  const [head, setHead] = useState(null)
  const [error, setError] = useState('')
  const [preview, setPreview] = useState(false)
  const [saving, setSaving] = useState(false)
  const [issued, setIssued] = useState(null)
  // params = objek baru tiap render; teksnya yang dipakai sebagai pemicu muat ulang.
  const paramsKey = JSON.stringify(params ?? {})

  useEffect(() => {
    if (!teacherId) return undefined
    let ignore = false
    Promise.all([
      lettersApi.draft({ ...JSON.parse(paramsKey), teacher: teacherId }),
      letterheadApi.get(),
    ])
      .then(([data, letterhead]) => {
        if (ignore) return
        setDraft(data)
        setHead(letterhead)
      })
      .catch((err) => !ignore && setError(getErrorMessage(err)))
    return () => {
      ignore = true
    }
  }, [teacherId, paramsKey])

  const set = (key) => (event) =>
    setDraft({ ...draft, [key]: key === 'level' ? Number(event.target.value) : event.target.value })

  const issue = async () => {
    setSaving(true)
    setError('')
    try {
      const letter = await lettersApi.create({
        teacher: draft.teacher,
        level: draft.level,
        subject: draft.subject,
        body: draft.body,
        period_from: draft.period_from,
        period_to: draft.period_to,
        snapshot: draft.snapshot,
      })
      setIssued(letter)
      onIssued?.(letter)
    } catch (err) {
      setError(getErrorMessage(err))
    } finally {
      setSaving(false)
    }
  }

  // Pratinjau memakai bentuk yang sama dengan surat terbit.
  const previewLetter = draft &&
    head && {
      ...draft,
      teacher_name: draft.teacher_name,
      teacher_nip: draft.teacher_nip,
      level_label: LEVELS.find((level) => level.value === draft.level)?.label,
      letterhead: head.preview,
      issued_on: today(),
      signer_name: user.full_name,
      signer_nip: user.nip,
      signer_title: 'Kepala Sekolah',
      status: 'sent',
    }

  const footer = issued ? (
    <Button onClick={onClose}>Selesai</Button>
  ) : (
    <>
      <Button variant="secondary" onClick={onClose}>
        Batal
      </Button>
      <Button onClick={issue} loading={saving} disabled={!draft}>
        <Send className="size-4" aria-hidden="true" /> Terbitkan & Kirim ke Guru
      </Button>
    </>
  )
  return (
    <Modal
      open={Boolean(teacherId)}
      onClose={onClose}
      title={issued ? `Surat ${issued.number} terbit` : 'Buat Surat Teguran'}
      size="lg"
      footer={footer}
    >
      <Alert type="error">{error}</Alert>
      {!draft && !error && (
        <div className="py-10 text-center text-brand-600">
          <Spinner className="size-6" />
        </div>
      )}
      {issued && (
        <div className="space-y-4">
          <LetterShare letter={issued} onChanged={setIssued} />
          <div className="overflow-x-auto rounded-lg ring-1 ring-slate-200">
            <LetterDocument letter={issued} />
          </div>
        </div>
      )}
      {draft && !issued && (
        <div className="space-y-4">
          <p className="text-sm text-slate-600">
            Kepada <b>{draft.teacher_name}</b> · nomor berikutnya <b>{draft.number}</b>
            {draft.previous_count > 0 && ` · sudah ${draft.previous_count} surat sebelumnya`}
          </p>
          {!head?.preview.address && (
            <Alert type="warning">
              Kop surat belum lengkap (alamat kosong). Admin dapat melengkapinya di Pengaturan
              Pembelajaran → Monitoring → Kop Surat.
            </Alert>
          )}
          <div className="flex gap-2">
            <Button
              size="sm"
              variant={preview ? 'secondary' : 'primary'}
              onClick={() => setPreview(false)}
            >
              <PenLine className="size-3.5" aria-hidden="true" /> Ubah isi
            </Button>
            <Button
              size="sm"
              variant={preview ? 'primary' : 'secondary'}
              onClick={() => setPreview(true)}
            >
              <Eye className="size-3.5" aria-hidden="true" /> Pratinjau ber-kop
            </Button>
          </div>
          {preview ? (
            <div className="overflow-x-auto rounded-lg ring-1 ring-slate-200">
              <LetterDocument letter={previewLetter} />
            </div>
          ) : (
            <div className="space-y-3">
              <div className="grid gap-3 sm:grid-cols-[10rem_1fr]">
                <label className="text-sm text-slate-600">
                  <span className="mb-1 block font-medium">Tingkat</span>
                  <select value={draft.level} onChange={set('level')} className={fieldClass}>
                    {LEVELS.map((level) => (
                      <option key={level.value} value={level.value}>
                        {level.label}
                      </option>
                    ))}
                  </select>
                </label>
                <label className="text-sm text-slate-600">
                  <span className="mb-1 block font-medium">Perihal</span>
                  <input
                    value={draft.subject}
                    onChange={set('subject')}
                    maxLength={200}
                    className={fieldClass}
                  />
                </label>
              </div>
              <label className="block text-sm text-slate-600">
                <span className="mb-1 block font-medium">Isi surat</span>
                <textarea
                  value={draft.body}
                  onChange={set('body')}
                  rows={14}
                  className={`${fieldClass} font-serif`}
                />
                <span className="text-xs text-slate-500">
                  Baris kosong = paragraf baru; baris diawali "1." = daftar bernomor. Salam pembuka,
                  tujuan surat, dan tanda tangan ditambahkan otomatis.
                </span>
              </label>
            </div>
          )}
        </div>
      )}
    </Modal>
  )
}
