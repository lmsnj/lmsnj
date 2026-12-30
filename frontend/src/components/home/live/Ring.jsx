const RADIUS = 16
const LENGTH = 2 * Math.PI * RADIUS

/** Cincin kemajuan dengan isi bebas di tengahnya (angka / ikon). Warna lewat `track` & `bar`. */
export default function Ring({
  percent,
  label,
  className = 'size-14',
  track = 'stroke-slate-200',
  bar = 'stroke-brand-600',
  children,
}) {
  return (
    <span role="img" aria-label={label} className={`relative inline-flex shrink-0 ${className}`}>
      <svg viewBox="0 0 36 36" className="size-full -rotate-90" aria-hidden="true">
        <circle cx="18" cy="18" r={RADIUS} fill="none" strokeWidth="3.5" className={track} />
        {percent > 0 && (
          <circle
            cx="18"
            cy="18"
            r={RADIUS}
            fill="none"
            strokeWidth="3.5"
            strokeLinecap="round"
            strokeDasharray={`${(LENGTH * percent) / 100} ${LENGTH}`}
            className={`${bar} motion-safe:transition-all motion-safe:duration-700`}
          />
        )}
      </svg>
      <span className="absolute inset-0 flex flex-col items-center justify-center text-center">
        {children}
      </span>
    </span>
  )
}
