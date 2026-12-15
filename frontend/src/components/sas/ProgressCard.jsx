const RADIUS = 52
const CIRCUMFERENCE = 2 * Math.PI * RADIUS

/** Kartu "Progres asesmen": lingkaran x/y dikerjakan + jumlah per keadaan. */
export default function ProgressCard({ counts }) {
  const total = counts.all
  const done = counts.submitted
  const ratio = total ? done / total : 0
  const rows = [
    { label: 'Belum dikerjakan', value: counts.upcoming + counts.ongoing, dot: 'bg-blue-600' },
    { label: 'Sudah dikumpulkan', value: counts.submitted, dot: 'bg-brand-600' },
    { label: 'Terlewat', value: counts.missed, dot: 'bg-orange-600' },
  ]
  return (
    <section
      aria-labelledby="progres-asesmen"
      className="flex flex-col items-center gap-6 rounded-3xl border border-sas-line bg-white p-6 sm:flex-row sm:p-7"
    >
      <div className="relative size-36 shrink-0">
        <svg viewBox="0 0 120 120" className="size-full -rotate-90" aria-hidden="true">
          <circle
            cx="60"
            cy="60"
            r={RADIUS}
            fill="none"
            strokeWidth="12"
            className="stroke-sas-line"
          />
          <circle
            cx="60"
            cy="60"
            r={RADIUS}
            fill="none"
            strokeWidth="12"
            strokeLinecap="round"
            strokeDasharray={CIRCUMFERENCE}
            strokeDashoffset={CIRCUMFERENCE * (1 - ratio)}
            className="stroke-brand-600 transition-[stroke-dashoffset] duration-700"
          />
        </svg>
        <span className="absolute inset-0 flex flex-col items-center justify-center">
          <span className="text-3xl font-extrabold text-sas-ink tabular-nums">
            {done}/{total}
          </span>
          <span className="text-xs text-sas-muted">dikerjakan</span>
        </span>
      </div>
      <div className="w-full min-w-0 flex-1">
        <h2 id="progres-asesmen" className="text-lg font-bold text-sas-ink">
          Progres asesmen
        </h2>
        <ul className="mt-3 divide-y divide-sas-line">
          {rows.map((row) => (
            <li key={row.label} className="flex items-center gap-3 py-2.5 text-sm">
              <span className={`size-2.5 shrink-0 rounded-full ${row.dot}`} aria-hidden="true" />
              <span className="flex-1 text-sas-muted">{row.label}</span>
              <span className="font-bold text-sas-ink tabular-nums">{row.value}</span>
            </li>
          ))}
        </ul>
      </div>
    </section>
  )
}
