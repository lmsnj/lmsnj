import { Check, CheckCheck, CircleAlert, Clock } from 'lucide-react'

const STATES = {
  sending: { icon: Clock, label: 'Sedang dikirim', color: 'text-slate-400' },
  failed: { icon: CircleAlert, label: 'Gagal terkirim', color: 'text-red-600' },
  sent: { icon: Check, label: 'Terkirim', color: 'text-slate-500' },
  read: { icon: CheckCheck, label: 'Dibaca', color: 'text-sky-600' },
}

// Centang pesan sendiri: jam = dikirim, satu centang = terkirim, dua centang biru = dibaca.
export default function ReadTick({ state, className = 'size-4' }) {
  const { icon: Icon, label, color } = STATES[state]
  return <Icon className={`shrink-0 ${color} ${className}`} role="img" aria-label={label} />
}
