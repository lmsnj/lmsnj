import { MessageCircle } from 'lucide-react'
import { useEffect, useState } from 'react'
import { contactsApi } from '../../api/monitoring'
import { getErrorMessage } from '../../utils/errors'
import Alert from '../Alert'
import Button from '../Button'
import { inputClass } from '../TextField'

// Nomor WhatsApp guru di Profil Saya (dipakai Kepala Sekolah saat mengirim surat lewat WA).
// Hanya tampil jika fitur Monitoring menyala (diatur ProfilePage).
export default function WhatsAppCard({ userId }) {
  const [phone, setPhone] = useState('')
  const [message, setMessage] = useState({ type: '', text: '' })
  const [saving, setSaving] = useState(false)

  useEffect(() => {
    let ignore = false
    contactsApi
      .get(userId)
      .then((data) => !ignore && setPhone(data.whatsapp))
      .catch(() => null)
    return () => {
      ignore = true
    }
  }, [userId])

  const save = async () => {
    setSaving(true)
    try {
      const data = await contactsApi.save(userId, phone)
      setPhone(data.whatsapp)
      setMessage({ type: 'success', text: 'Nomor WhatsApp disimpan.' })
    } catch (err) {
      setMessage({ type: 'error', text: err.response?.data?.whatsapp ?? getErrorMessage(err) })
    } finally {
      setSaving(false)
    }
  }

  return (
    <section className="rounded-xl bg-white p-6 shadow-sm ring-1 ring-slate-200">
      <h2 className="mb-1 flex items-center gap-2 font-semibold text-slate-900">
        <MessageCircle className="size-5 text-brand-600" aria-hidden="true" /> Nomor WhatsApp
      </h2>
      <p className="mb-3 text-sm text-slate-500">
        Untuk pemberitahuan resmi dari sekolah. Hanya terlihat oleh admin dan Kepala Sekolah.
      </p>
      <Alert type={message.type || 'info'} className="mb-3">
        {message.text}
      </Alert>
      <div className="flex flex-wrap gap-2">
        <input
          value={phone}
          onChange={(e) => setPhone(e.target.value)}
          placeholder="0812xxxxxxxx"
          inputMode="tel"
          aria-label="Nomor WhatsApp"
          className={`${inputClass} max-w-60 ring-slate-300`}
        />
        <Button onClick={save} loading={saving}>
          Simpan
        </Button>
      </div>
    </section>
  )
}
