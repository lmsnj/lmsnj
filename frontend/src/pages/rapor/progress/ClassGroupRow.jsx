import { ChevronDown } from 'lucide-react'
import { useState } from 'react'
import Badge from '../../../components/Badge'
import { CELL_TONES, cellState } from '../../../utils/progressBoard'
import { REPORT_STATES } from '../../../utils/rapor'

const HOMEROOM = [
  ['co_curricular', 'Kokurikuler'],
  ['attendance', 'Ketidakhadiran'],
  ['note', 'Catatan wali kelas'],
]

// Satu rombel = satu baris: tiap kotak satu mapel, berwarna sesuai isian. Diklik = rincian mapel, guru, dan wali kelas.
export default function ClassGroupRow({ row, subjects, selected, onToggle }) {
  const [open, setOpen] = useState(false)
  const state = REPORT_STATES[row.state] ?? REPORT_STATES.draft
  const wali = row.homeroom_teacher
  const homeroomDone = row.homeroom.filled >= row.homeroom.expected
  const complete = subjects.filter((s) => cellState(s) === 'done').length
  return (
    <li>
      <button
        type="button"
        onClick={() => setOpen(!open)}
        aria-expanded={open}
        aria-label={`${row.name}: ${complete} dari ${subjects.length} mapel lengkap, data wali kelas ${row.homeroom.percent}%, ${state.label}`}
        className="grid w-full grid-cols-[minmax(0,1fr)_auto] items-center gap-x-4 gap-y-2 px-4 py-3 text-left hover:bg-slate-50 focus-visible:outline-2 focus-visible:-outline-offset-2 focus-visible:outline-brand-600 sm:grid-cols-[8.5rem_minmax(0,1fr)_3.25rem_auto]"
      >
        <span className="min-w-0">
          <span className="block font-semibold text-slate-900">{row.name}</span>
          <span className="block text-xs text-slate-500">{row.members} siswa</span>
        </span>
        <span className="order-last col-span-2 flex h-6 gap-1 sm:order-none sm:col-span-1">
          {subjects.map((s) => (
            <span
              key={s.curriculum}
              title={`${s.subject}: ${s.filled}/${s.expected}`}
              className={`flex-1 rounded-[4px] ${CELL_TONES[cellState(s)]}`}
            />
          ))}
          <span
            title={`Data wali kelas: ${row.homeroom.percent}%`}
            className={`ml-1.5 w-6 rounded-full ${CELL_TONES[cellState(row.homeroom)]}`}
          />
        </span>
        <span className="hidden text-right text-sm font-bold text-slate-900 tabular-nums sm:block">
          {row.grades.percent}%
        </span>
        <span className="flex items-center gap-2">
          <Badge color={row.released ? 'blue' : state.color}>
            {row.released ? 'Dirilis' : row.state === 'final' ? 'Final' : state.label}
          </Badge>
          <ChevronDown
            className={`size-4 text-slate-400 motion-safe:transition-transform ${open ? 'rotate-180' : ''}`}
            aria-hidden="true"
          />
        </span>
      </button>
      {open && (
        <div className="grid gap-5 bg-slate-50 px-4 py-4 text-sm lg:grid-cols-[3fr_2fr]">
          <div>
            <h4 className="mb-1.5 font-semibold text-slate-900">Mapel</h4>
            <ul className="space-y-1.5">
              {subjects.map((s) => (
                <li key={s.curriculum} className="grid grid-cols-[0.75rem_1fr_auto] gap-2">
                  <span
                    className={`mt-1.5 size-2.5 rounded-[3px] ${CELL_TONES[cellState(s)]}`}
                    aria-hidden="true"
                  />
                  <span className="min-w-0">
                    <span className="text-slate-800">{s.subject}</span>
                    <span
                      className={`block text-xs ${s.teachers.length ? 'text-slate-500' : 'text-red-700'}`}
                    >
                      {s.teachers.join(', ') || 'Belum ada guru'}
                    </span>
                  </span>
                  <span className="text-slate-600 tabular-nums">
                    {s.filled}/{s.expected}
                  </span>
                </li>
              ))}
            </ul>
          </div>
          <div>
            <h4 className="mb-1.5 font-semibold text-slate-900">Wali kelas</h4>
            <p className={wali ? 'text-slate-700' : 'text-red-700'}>
              {wali?.name ?? 'Belum diisi'}
            </p>
            <ul className="mt-2 space-y-1.5">
              {HOMEROOM.map(([field, label]) => (
                <li key={field} className="flex justify-between gap-3 text-slate-700">
                  {label}
                  <span className="text-slate-600 tabular-nums">
                    {row.homeroom[field]}/{row.members}
                  </span>
                </li>
              ))}
            </ul>
            {wali && !homeroomDone && (
              <label className="mt-3 flex items-center gap-2 text-slate-700">
                <input
                  type="checkbox"
                  className="size-4"
                  checked={selected.has(wali.id)}
                  onChange={() => onToggle(wali.id)}
                />
                Pilih untuk diingatkan
              </label>
            )}
          </div>
        </div>
      )}
    </li>
  )
}
