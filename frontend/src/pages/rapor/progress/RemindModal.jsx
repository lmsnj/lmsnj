import { useState } from 'react'
import { progressApi } from '../../../api/rapor'
import Alert from '../../../components/Alert'
import FormModal from '../../../components/FormModal'
import TextAreaField from '../../../components/TextAreaField'
import useFormSubmit from '../../../hooks/useFormSubmit'
import { remindSummaryText } from '../../../utils/rapor'

// Pengingat lewat Ruang Obrolan (RPT-J03). {nama} = nama depan penerima, {rincian} = daftar yang belum lengkap
// milik penerima itu; `send` = API pengingat (dihitung server saat dikirim). Penerima yang sudah lengkap dilewati.
export default function RemindModal({
  term,
  users,
  defaultMessage,
  send = progressApi.remind,
  onClose,
  onSent,
}) {
  const [message, setMessage] = useState(defaultMessage)
  const [result, setResult] = useState(null)

  const { submit, submitting, errors, generalError } = useFormSubmit(async () => {
    const data = await send({ term, users, message })
    setResult(data)
    onSent()
  })

  return (
    <FormModal
      title={`Kirim Pengingat ke ${users.length} Orang`}
      onClose={onClose}
      onSubmit={result ? onClose : submit}
      submitting={submitting}
      error={generalError || errors.users}
      submitLabel={result ? 'Tutup' : 'Kirim lewat Ruang Obrolan'}
    >
      {result ? (
        <Alert type={result.sent ? 'success' : 'warning'}>{remindSummaryText(result)}</Alert>
      ) : (
        <>
          <TextAreaField
            label="Pesan"
            rows={6}
            value={message}
            error={errors.message}
            hint="{nama} diganti nama depan penerima; {rincian} diganti daftar mapel/rombel yang belum lengkap milik penerima itu."
            onChange={(e) => setMessage(e.target.value)}
          />
          <p className="text-xs text-slate-500">
            Pesan dikirim satu per satu ke Ruang Obrolan masing-masing guru atas nama Anda.
          </p>
        </>
      )}
    </FormModal>
  )
}
