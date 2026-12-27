import { journeyPath, journeyPoints } from '../../../utils/journey'
import { REPORT_STATES } from '../../../utils/rapor'
import { formatScore } from '../../../utils/trend'

// Perjalanan nilai (RPT-B10) di atas latar hijau tua: satu titik per semester, diklik = buka rapornya.
// `reports` = hasil reportTimeline; `active` = kunci semester yang sedang dibuka.
export default function JourneyChart({ reports, active, onOpen }) {
  const points = journeyPoints(reports)
  return (
    <div className="overflow-x-auto [scrollbar-width:none]">
      <div className="relative" style={{ minWidth: `${reports.length * 3.1}rem` }}>
        <div className="pointer-events-none absolute inset-x-0 top-10 h-12" aria-hidden="true">
          <svg
            viewBox="0 0 100 100"
            preserveAspectRatio="none"
            className="size-full overflow-visible"
          >
            <path
              d={journeyPath(points)}
              fill="none"
              strokeWidth="2.5"
              strokeLinecap="round"
              strokeLinejoin="round"
              vectorEffect="non-scaling-stroke"
              className="stroke-brand-300"
            />
          </svg>
        </div>
        <ol className="flex">
          {reports.map((r, index) => {
            const chosen = r.key === active
            const y = points[index].y
            const state = REPORT_STATES[r.state] ?? REPORT_STATES.draft
            return (
              <li key={r.key} className="min-w-0 flex-1">
                <button
                  type="button"
                  disabled={!r.can_open}
                  aria-pressed={chosen}
                  aria-label={`Rapor semester ${r.semester_number}, ${r.class_group_name}, rata-rata ${formatScore(r.average)}`}
                  title={
                    r.can_open
                      ? `Buka rapor semester ${r.semester_number}`
                      : 'Hanya wali kelas rombel ini, pimpinan, dan admin'
                  }
                  onClick={() => onOpen(r.key)}
                  className={`group relative h-36 w-full rounded-xl transition focus-visible:outline-2 focus-visible:-outline-offset-2 focus-visible:outline-amber-300 disabled:cursor-not-allowed ${
                    chosen ? 'bg-white/10' : 'enabled:hover:bg-white/5'
                  }`}
                >
                  {y !== null && (
                    <span
                      className="absolute left-1/2 -translate-x-1/2 -translate-y-1/2"
                      style={{ top: `calc(2.5rem + ${(y * 3) / 100}rem)` }}
                    >
                      <span
                        className={`absolute bottom-full left-1/2 mb-1.5 -translate-x-1/2 text-xs font-bold tabular-nums sm:text-sm ${chosen ? 'text-amber-300' : 'text-white'}`}
                      >
                        {formatScore(r.average)}
                      </span>
                      <span
                        className={`block rounded-full ring-4 motion-safe:transition-all ${
                          chosen
                            ? 'size-4 bg-amber-300 ring-amber-300/30'
                            : 'size-3 bg-white ring-white/20 group-enabled:group-hover:size-4'
                        }`}
                      />
                    </span>
                  )}
                  <span className="absolute inset-x-0 bottom-2 text-center leading-tight">
                    <span className="block text-xs font-semibold text-white">
                      Smt {r.semester_number}
                    </span>
                    <span className="block truncate px-1 text-[11px] text-brand-200">
                      {r.state === 'final' ? r.class_group_name : state.label}
                    </span>
                  </span>
                </button>
              </li>
            )
          })}
        </ol>
      </div>
    </div>
  )
}
