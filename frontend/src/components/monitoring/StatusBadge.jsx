import { statusTone } from '../../utils/monitoring'

// Status keaktifan guru (Aktif / Kurang / Belum, label dari pengaturan monitoring.ambang_status).
export default function StatusBadge({ status, level, bandCount }) {
  return (
    <span
      className={`inline-flex items-center rounded-full px-2.5 py-0.5 text-xs font-semibold whitespace-nowrap ring-1 ${statusTone(level, bandCount)}`}
    >
      {status ?? 'Tanpa jadwal'}
    </span>
  )
}

// Batang capaian 0-100% (indikator). `value` null = tidak dihitung.
export function RateBar({ value, label }) {
  return (
    <div className="flex items-center gap-2">
      <div
        className="h-2 flex-1 overflow-hidden rounded-full bg-slate-100"
        role="img"
        aria-label={`${label}: ${value == null ? 'tidak dihitung' : `${value}%`}`}
      >
        {value != null && (
          <div className="h-full rounded-full bg-brand-600" style={{ width: `${value}%` }} />
        )}
      </div>
      <span className="w-12 text-right text-xs text-slate-600 tabular-nums">
        {value == null ? '–' : `${Math.round(value)}%`}
      </span>
    </div>
  )
}
