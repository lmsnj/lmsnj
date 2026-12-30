import { UserCheck } from 'lucide-react'
import { Link } from 'react-router-dom'
import { formatNumber } from '../../../utils/statistics'
import LiveCard, { LiveEmpty } from './LiveCard'

const STATUSES = [
  { id: 'H', label: 'Hadir', color: 'bg-ok-600' },
  { id: 'S', label: 'Sakit', color: 'bg-amber-500' },
  { id: 'I', label: 'Izin', color: 'bg-blue-600' },
  { id: 'A', label: 'Alpa', color: 'bg-red-600' },
]

/** Presensi seluruh sekolah hari ini. Angka selalu ditulis, warna hanya penanda. */
export default function AttendanceToday({ data, className }) {
  const total = STATUSES.reduce((sum, item) => sum + (data?.counts[item.id] ?? 0), 0)
  return (
    <LiveCard
      title="Kehadiran hari ini"
      icon={UserCheck}
      className={className}
      action={
        <Link to="/admin/presensi" className="text-sm font-semibold text-brand-700 hover:underline">
          Rekap
        </Link>
      }
    >
      {total === 0 ? (
        <LiveEmpty icon={UserCheck}>Belum ada guru yang mengisi presensi hari ini.</LiveEmpty>
      ) : (
        <>
          <p className="text-4xl font-extrabold text-slate-900">{formatNumber(data.rate)}%</p>
          <p className="text-sm text-slate-600">
            hadir dari {formatNumber(total)} catatan presensi
          </p>
          <div className="mt-4 flex h-3 gap-0.5 overflow-hidden rounded-full" aria-hidden="true">
            {STATUSES.filter((item) => data.counts[item.id] > 0).map((item) => (
              <span
                key={item.id}
                className={item.color}
                style={{ flexGrow: data.counts[item.id], flexBasis: 0, minWidth: 4 }}
              />
            ))}
          </div>
          <dl className="mt-4 grid grid-cols-2 gap-2">
            {STATUSES.map((item) => (
              <div
                key={item.id}
                className="flex items-center gap-2 rounded-lg bg-slate-50 px-3 py-2"
              >
                <span className={`size-2.5 rounded-full ${item.color}`} aria-hidden="true" />
                <dt className="flex-1 text-sm text-slate-600">{item.label}</dt>
                <dd className="font-bold text-slate-900 tabular-nums">
                  {formatNumber(data.counts[item.id])}
                </dd>
              </div>
            ))}
          </dl>
        </>
      )}
    </LiveCard>
  )
}
