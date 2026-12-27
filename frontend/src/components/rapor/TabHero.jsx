// Kepala tab modul Rapor (RPT-UI1): judul rombel, pilihan semester/rombel, angka penting, dan tombol.
// `stats`: [{ label, value, note? }]; yang `null`/false dilewati. `actions` = tombol putih HeroAction.
export default function TabHero({ title, subtitle, selects, stats = [], actions }) {
  const shown = stats.filter(Boolean)
  return (
    <header className="rounded-2xl bg-brand-900 p-5 text-white shadow-sm sm:p-6">
      <div className="flex flex-wrap items-start justify-between gap-x-6 gap-y-4">
        <div className="min-w-0">
          <h2 className="text-xl font-bold text-balance sm:text-2xl">{title}</h2>
          {subtitle && <p className="mt-0.5 text-sm text-brand-100">{subtitle}</p>}
        </div>
        <div className="flex flex-wrap gap-2">{selects}</div>
      </div>
      {shown.length > 0 && (
        <dl className="mt-5 flex flex-wrap gap-x-8 gap-y-4 sm:gap-x-12">
          {shown.map((s) => (
            <div key={s.label}>
              <dt className="text-xs text-brand-200">{s.label}</dt>
              <dd className="text-3xl leading-tight font-bold tabular-nums">{s.value}</dd>
              {s.note && <dd className="text-xs text-brand-200">{s.note}</dd>}
            </div>
          ))}
        </dl>
      )}
      {actions && (
        <div className="mt-5 flex flex-wrap gap-2 border-t border-white/10 pt-4">{actions}</div>
      )}
    </header>
  )
}

export function HeroSelect({ label, options, ...props }) {
  return (
    <select
      aria-label={label}
      className="max-w-full rounded-lg border-0 bg-white/10 px-3 py-2 text-base font-medium text-white ring-1 ring-white/25 ring-inset focus:ring-2 focus:ring-amber-300 sm:text-sm [&>option]:text-slate-900"
      {...props}
    >
      {options.map((o) => (
        <option key={o.value} value={o.value}>
          {o.label}
        </option>
      ))}
    </select>
  )
}

export const heroActionClass =
  'inline-flex items-center gap-2 rounded-lg px-3.5 py-2 text-sm font-semibold text-white ring-1 ring-white/25 ring-inset hover:bg-white/10 focus-visible:outline-2 focus-visible:outline-amber-300 disabled:cursor-not-allowed disabled:opacity-50'

export function HeroAction({ icon: Icon, busy, disabled, children, ...props }) {
  return (
    <button type="button" className={heroActionClass} disabled={disabled || busy} {...props}>
      {Icon && <Icon className={`size-4 ${busy ? 'animate-pulse' : ''}`} aria-hidden="true" />}
      {children}
    </button>
  )
}
