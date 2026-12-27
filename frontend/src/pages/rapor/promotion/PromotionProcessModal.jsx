import { ArrowRightLeft } from 'lucide-react'
import { useEffect, useState } from 'react'
import { promotionApi } from '../../../api/rapor'
import Alert from '../../../components/Alert'
import Button from '../../../components/Button'
import Modal from '../../../components/Modal'
import Spinner from '../../../components/Spinner'
import { getErrorMessage } from '../../../utils/errors'

// Pratinjau lalu proses: siswa yang sudah diputuskan masuk anggota rombel tujuan di tahun ajaran berikutnya.
export default function PromotionProcessModal({ classGroup, nextYear, onClose, onDone }) {
  const [preview, setPreview] = useState(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  useEffect(() => {
    let ignore = false
    promotionApi
      .process({ class_group: classGroup, dry_run: true })
      .then((data) => !ignore && setPreview(data))
      .catch((err) => !ignore && setError(getErrorMessage(err)))
    return () => {
      ignore = true
    }
  }, [classGroup])

  const run = async () => {
    setBusy(true)
    setError('')
    try {
      const data = await promotionApi.process({ class_group: classGroup, dry_run: false })
      onDone(data.added)
    } catch (err) {
      setError(getErrorMessage(err))
      setBusy(false)
    }
  }

  return (
    <Modal
      open
      size="lg"
      title={`Proses Kenaikan ke ${nextYear}`}
      onClose={onClose}
      footer={
        <>
          <Button variant="secondary" onClick={onClose}>
            Batal
          </Button>
          <Button onClick={run} loading={busy} disabled={!preview?.added}>
            <ArrowRightLeft className="size-4" aria-hidden="true" /> Masukkan {preview?.added ?? 0}{' '}
            Siswa
          </Button>
        </>
      }
    >
      <div className="space-y-4">
        <p className="text-sm text-slate-600">
          Siswa yang sudah diputuskan dimasukkan ke anggota rombel tujuan (rapor & buku induk).
          Siswa yang sudah punya rombel di {nextYear}, belum diputuskan, atau tanpa rombel tujuan
          dilewati. Akun & kelas LMS tidak berubah; pindahkan lewat menu Tahun Ajaran Baru.
        </p>
        <Alert type="error">{error}</Alert>
        {!preview && !error && (
          <div className="py-6 text-center text-brand-600">
            <Spinner className="size-6" />
          </div>
        )}
        {preview && (
          <div className="max-h-96 overflow-y-auto rounded-lg ring-1 ring-slate-200">
            <table className="min-w-full text-sm">
              <tbody className="divide-y divide-slate-100">
                {preview.rows.map((row) => (
                  <tr key={row.id}>
                    <td className="px-3 py-1.5 font-medium text-slate-800">{row.full_name}</td>
                    <td
                      className={`px-3 py-1.5 ${row.added ? 'text-green-700' : 'text-slate-500'}`}
                    >
                      {row.result}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </Modal>
  )
}
