import { MessageCircle, Printer, Save } from 'lucide-react'
import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { contactsApi, lettersApi } from '../../api/monitoring'
import Alert from '../../components/Alert'
import Button from '../../components/Button'
import { inputClass } from '../../components/TextField'
import { whatsappUrl } from '../../utils/accountCards'
import { formatDateTime } from '../../utils/monitoring'
import { letterMessage } from '../../utils/letters'

const fieldClass = `${inputClass} ring-slate-300`

// Kirim surat yang sudah terbit: lewat aplikasi (otomatis masuk "Surat Saya" guru), WhatsApp
// (pesan + tautan surat ber-kop; nomor WA guru disimpan), atau cetak/PDF.
export default function LetterShare({ letter, onChanged }) {
  const [phone, setPhone] = useState('')
  const [saved, setSaved] = useState('')
  const [message, setMessage] = useState({ type: '', text: '' })

  useEffect(() => {
    let ignore = false
    contactsApi
      .get(letter.teacher)
      .then((data) => {
        if (ignore) return
        setPhone(data.whatsapp)
        setSaved(data.whatsapp)
      })
      .catch(() => null)
    return () => {
      ignore = true
    }
  }, [letter.teacher])

  const savePhone = async () => {
    try {
      const data = await contactsApi.save(letter.teacher, phone)
      setPhone(data.whatsapp)
      setSaved(data.whatsapp)
      setMessage({ type: 'success', text: 'Nomor WhatsApp guru disimpan.' })
      return data.whatsapp
    } catch (err) {
      setMessage({ type: 'error', text: err.response?.data?.whatsapp ?? 'Nomor tidak valid.' })
      return null
    }
  }

  const sendWhatsapp = async () => {
    let number = saved
    if (phone && phone !== saved) number = await savePhone()
    if (number === null) return
    const link = `${window.location.origin}/surat?id=${letter.id}`
    window.open(whatsappUrl(letterMessage(letter, link), number || ''), '_blank', 'noopener')
    const updated = await lettersApi.markWhatsapp(letter.id).catch(() => null)
    if (updated) onChanged?.(updated)
  }

  if (letter.status === 'cancelled') return null
  return (
    <div className="space-y-3 rounded-xl bg-slate-50 p-4 ring-1 ring-slate-200">
      <p className="text-sm text-slate-700">
        Surat sudah masuk ke akun guru (menu <b>Surat Saya</b>).{' '}
        {letter.read_at ? `Dibaca ${formatDateTime(letter.read_at)}.` : 'Guru belum membacanya.'}
        {letter.whatsapp_sent_at &&
          ` Dibagikan lewat WA ${formatDateTime(letter.whatsapp_sent_at)}.`}
      </p>
      <Alert type={message.type || 'info'}>{message.text}</Alert>
      <div className="flex flex-wrap items-end gap-2">
        <label className="text-sm text-slate-600">
          <span className="mb-1 block font-medium">No. WhatsApp guru</span>
          <input
            value={phone}
            onChange={(e) => setPhone(e.target.value)}
            placeholder="0812xxxxxxxx"
            inputMode="tel"
            className={`${fieldClass} max-w-52`}
          />
        </label>
        <Button variant="secondary" onClick={savePhone} disabled={!phone || phone === saved}>
          <Save className="size-4" aria-hidden="true" /> Simpan nomor
        </Button>
        <Button onClick={sendWhatsapp}>
          <MessageCircle className="size-4" aria-hidden="true" /> Kirim via WhatsApp
        </Button>
        <Link
          to={`/cetak/surat/${letter.id}`}
          className="inline-flex items-center gap-2 rounded-lg bg-white px-4 py-2 text-sm font-medium text-slate-700 ring-1 ring-slate-300 hover:bg-slate-50"
        >
          <Printer className="size-4" aria-hidden="true" /> Cetak / PDF
        </Link>
      </div>
      <p className="text-xs text-slate-500">
        WhatsApp membuka pesan berisi nomor surat dan tautan surat ber-kop. Tanpa nomor, pilih
        kontak guru di WhatsApp. Lampiran PDF bisa ditambahkan manual dari tombol Cetak / PDF.
      </p>
    </div>
  )
}
