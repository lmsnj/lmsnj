import { ChevronRight, RefreshCw } from 'lucide-react'
import { nextActions } from '../../../utils/progressBoard'

function Meter({ label, percent, note }) {
  return (
    <div>
      <div className="flex items-baseline justify-between gap-3">
        <span className="text-sm text-brand-100">{label}</span>
        <b className="text-lg tabular-nums">{percent}%</b>
      </div>
      <div
        className="mt-1 h-2 overflow-hidden rounded-full bg-white/15"
        role="progressbar"
        aria-label={label}
        aria-valuemin={0}
        aria-valuemax={100}
        aria-valuenow={percent}
      >
        <div
          className="h-full rounded-full bg-amber-300 motion-safe:transition-all motion-safe:duration-700"
          style={{ width: `${percent}%` }}
        />
      </div>
      <p className="mt-1 text-xs text-brand-200">{note}</p>
    </div>
  )
}

// Ringkasan semester (RPT-J04): berapa rombel di tiap langkah, seberapa penuh isiannya, dan apa yang menghambat.
export default function ProgressHero({ data, termSelect, onReload }) {
  const { totals } = data
  const actions = nextActions(data)
  const steps = [
    ['Diisi', totals.states.draft],
    ['Diajukan', totals.states.submitted],
    ['Final', totals.states.final - totals.released],
    ['Dirilis', totals.released],
  ]
  return (
    <header className="rounded-2xl bg-brand-900 p-5 text-white shadow-sm sm:p-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h2 className="text-xl font-bold sm:text-2xl">
          {totals.released === totals.class_groups
            ? 'Semua rapor sudah dirilis'
            : `${totals.class_groups - totals.states.final} dari ${totals.class_groups} rombel belum final`}
        </h2>
        <div className="flex items-center gap-2">
          {termSelect}
          <button
            type="button"
            onClick={onReload}
            aria-label="Muat ulang"
            title="Muat ulang"
            className="rounded-lg p-2.5 hover:bg-white/10 focus-visible:outline-2 focus-visible:outline-amber-300"
          >
            <RefreshCw className="size-4" aria-hidden="true" />
          </button>
        </div>
      </div>

      <ol className="mt-5 grid grid-cols-4">
        {steps.map(([label, count], index) => (
          <li
            key={label}
            className={`relative ${index ? 'border-l border-white/15 pl-3 sm:pl-5' : ''}`}
          >
            <p
              className={`text-3xl font-bold tabular-nums sm:text-5xl ${count ? 'text-white' : 'text-white/35'}`}
            >
              {count}
            </p>
            <p className="flex items-center gap-1 text-xs text-brand-100 sm:text-sm">
              {label}
              {index < steps.length - 1 && (
                <ChevronRight className="size-3.5 text-brand-300" aria-hidden="true" />
              )}
            </p>
          </li>
        ))}
      </ol>

      <div className="mt-6 grid gap-6 border-t border-white/10 pt-5 lg:grid-cols-2">
        <div className="space-y-4">
          <Meter
            label="Nilai terisi"
            percent={totals.grades_percent}
            note={`${totals.grades_filled.toLocaleString('id-ID')} dari ${totals.grades_expected.toLocaleString('id-ID')} nilai siswa`}
          />
          <Meter
            label="Data wali kelas"
            percent={totals.homeroom_percent}
            note="Kokurikuler, ketidakhadiran, dan catatan"
          />
        </div>
        <div>
          <h3 className="text-sm font-semibold">
            {actions.length ? 'Perlu ditindaklanjuti' : 'Tidak ada yang menghambat'}
          </h3>
          <ul className="mt-2 space-y-2">
            {actions.slice(0, 4).map((a) => (
              <li key={a.id} className="grid grid-cols-[2.75rem_1fr] items-baseline gap-2">
                <b className="text-right text-lg text-amber-300 tabular-nums">{a.count}</b>
                <span className="min-w-0 text-sm">
                  {a.text}
                  <span className="block truncate text-xs text-brand-200" title={a.hint}>
                    {a.hint}
                  </span>
                </span>
              </li>
            ))}
          </ul>
        </div>
      </div>
    </header>
  )
}
