import { CalendarClock } from 'lucide-react'
import { COLLECTION_STATES, collectedPercent } from '../../../utils/gradeCollection'

const TONES = { done: 'bg-ok-400', partial: 'bg-amber-400', none: 'bg-red-400' }
const ORDER = ['done', 'partial', 'none']

// Kepala Pengumpulan Nilai: persen nilai terkumpul, hitung mundur, dan bilah status guru. Bagian bilah serta
// angkanya bisa diklik untuk menyaring daftar; diklik lagi = semua. Dipakai juga Progres Wali Kelas.
export default function CollectionHero({
  rows,
  counts,
  filter,
  onFilter,
  countdown,
  select,
  actions,
  live,
  title = 'Pengumpulan Nilai',
  unit = 'guru',
  noun = 'nilai terkumpul',
  states = COLLECTION_STATES,
}) {
  const total = {
    collected: rows.reduce((sum, row) => sum + row.collected, 0),
    expected: rows.reduce((sum, row) => sum + row.expected, 0),
  }
  const teachers = counts.done + counts.partial + counts.none
  const pick = (state) => onFilter(filter === state ? 'all' : state)
  const dim = (state) => filter !== 'all' && filter !== state
  return (
    <header className="rounded-2xl bg-brand-900 p-5 text-white shadow-sm sm:p-6">
      <div className="flex flex-wrap items-start justify-between gap-x-6 gap-y-4">
        <div className="min-w-0">
          <h2 className="text-xl font-bold text-balance sm:text-2xl">{title}</h2>
          <p className="mt-0.5 text-sm text-brand-100">{live}</p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          {countdown && (
            <span className="inline-flex items-center gap-2 rounded-lg bg-amber-300 px-3 py-2 text-sm font-bold text-brand-900">
              <CalendarClock className="size-4" aria-hidden="true" /> {countdown}
            </span>
          )}
          {select}
        </div>
      </div>

      <div className="mt-5 grid items-end gap-x-8 gap-y-5 md:grid-cols-[auto_minmax(0,1fr)]">
        <p>
          <span className="block text-6xl leading-none font-bold tabular-nums">
            {collectedPercent(total)}%
          </span>
          <span className="mt-1.5 block text-sm text-brand-100">
            {total.collected.toLocaleString('id-ID')} dari {total.expected.toLocaleString('id-ID')}{' '}
            {noun}
          </span>
        </p>
        <div>
          {/* Hiasan yang bisa diklik; tombol berlabel di bawahnya melakukan hal yang sama. */}
          <div className="flex h-7 gap-1 overflow-hidden rounded-lg bg-white/10" aria-hidden="true">
            {ORDER.filter((state) => counts[state]).map((state) => (
              <button
                key={state}
                type="button"
                tabIndex={-1}
                title={`${states[state].label}: ${counts[state]} ${unit}`}
                onClick={() => pick(state)}
                style={{ flexGrow: counts[state] }}
                className={`min-w-2 basis-0 transition-all duration-500 hover:brightness-110 motion-reduce:transition-none ${TONES[state]} ${dim(state) ? 'opacity-30' : ''}`}
              />
            ))}
          </div>
          <div role="group" aria-label="Saring status" className="mt-2 grid grid-cols-3 gap-2">
            {ORDER.map((state) => (
              <button
                key={state}
                type="button"
                aria-pressed={filter === state}
                onClick={() => pick(state)}
                className={`rounded-lg px-2 py-2 text-left transition focus-visible:outline-2 focus-visible:outline-amber-300 sm:px-3 ${
                  filter === state ? 'bg-white/20 ring-1 ring-white/40' : 'hover:bg-white/10'
                }`}
              >
                <span className="flex items-center gap-1.5 text-xs text-brand-100">
                  <span
                    className={`size-2.5 shrink-0 rounded-[3px] ${TONES[state]}`}
                    aria-hidden="true"
                  />
                  {states[state].short}
                </span>
                <span className="text-2xl font-bold tabular-nums">{counts[state]}</span>
                <span className="text-xs text-brand-200">
                  {' '}
                  dari {teachers} {unit}
                </span>
              </button>
            ))}
          </div>
        </div>
      </div>
      <div className="mt-5 flex flex-wrap gap-2 border-t border-white/10 pt-4">{actions}</div>
    </header>
  )
}
