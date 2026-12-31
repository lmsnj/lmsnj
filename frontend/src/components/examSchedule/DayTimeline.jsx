import { CalendarOff } from 'lucide-react'
import { dayTimeline, PHASES, phaseOf } from '../../utils/examCalendar'
import { windowLabel } from '../../utils/sasSchedule'
import { subjectStyle } from '../../utils/subjectStyles'

const LANE = 2.75 // rem per lajur

/** Satu hari: baris = kelas, balok = ujian di jamnya. Balok bertumpuk = dua ujian bersamaan. */
export default function DayTimeline({ list, date, now, onOpen }) {
  const { hours, rows } = dayTimeline(list, date)
  if (!rows.length) {
    return (
      <div className="flex flex-col items-center gap-2 py-12 text-center text-sm text-slate-600">
        <CalendarOff className="size-10 text-slate-300" aria-hidden="true" />
        Belum ada ujian di hari ini.
      </div>
    )
  }
  return (
    <div className="overflow-x-auto">
      <div className="min-w-[44rem]">
        <div className="flex border-b border-slate-200 pb-1 text-xs font-semibold text-slate-500">
          <span className="sticky left-0 z-10 w-32 shrink-0 bg-white">Kelas</span>
          <div className="flex flex-1">
            {hours.map((hour) => (
              <span key={hour} className="flex-1 border-l border-slate-200 pl-1 tabular-nums">
                {String(hour).padStart(2, '0')}.00
              </span>
            ))}
          </div>
        </div>
        <ul className="divide-y divide-slate-100">
          {rows.map((row) => (
            <li key={row.classroom} className="flex">
              <span className="sticky left-0 z-10 flex w-32 shrink-0 items-center bg-white pr-2 text-sm font-bold text-slate-900">
                {row.classroom}
              </span>
              <div
                className="relative my-1 flex flex-1"
                style={{ height: `${row.lanes * LANE}rem` }}
              >
                {hours.map((hour) => (
                  <span
                    key={hour}
                    className="flex-1 border-l border-dashed border-slate-200"
                    aria-hidden="true"
                  />
                ))}
                {row.bars.map(({ assessment, lane, left, width }) => {
                  const phase = PHASES[phaseOf([assessment], now)]
                  const style = subjectStyle(assessment.subject_name)
                  const label = `${assessment.subject_name}, ${row.classroom}, ${windowLabel(assessment)}, ${phase.label}`
                  return (
                    <button
                      key={assessment.id}
                      type="button"
                      onClick={() => onOpen(assessment)}
                      aria-label={label}
                      title={label}
                      style={{
                        left: `${left}%`,
                        width: `${width}%`,
                        top: `${lane * LANE + 0.125}rem`,
                        height: `${LANE - 0.25}rem`,
                      }}
                      className={`absolute overflow-hidden rounded-lg py-1 pr-2 pl-3.5 text-left text-slate-900 shadow-sm ring-1 ring-slate-900/15 transition hover:shadow-md focus-visible:outline-2 focus-visible:outline-offset-1 focus-visible:outline-brand-600 ${style.soft}`}
                    >
                      <span
                        className={`absolute inset-y-0 left-0 w-1.5 ${style.tile}`}
                        aria-hidden="true"
                      />
                      <span className="flex items-center gap-1.5 text-xs font-bold">
                        <span
                          className={`size-2 shrink-0 rounded-full ${phase.dot}`}
                          aria-hidden="true"
                        />
                        <span className="truncate">{assessment.subject_name}</span>
                      </span>
                      <span className="block truncate text-xs">
                        {windowLabel(assessment).replace(' WIB', '')}
                      </span>
                    </button>
                  )
                })}
              </div>
            </li>
          ))}
        </ul>
      </div>
    </div>
  )
}
