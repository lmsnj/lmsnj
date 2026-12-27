import { useState } from 'react'
import { formatAverage } from '../../../utils/rapor'
import { rangeDomain, sortSubjects } from '../../../utils/analysis'

const SORTS = [
  ['order', 'Urutan rapor'],
  ['low', 'Rata-rata terendah'],
  ['spread', 'Selisih terbesar'],
]

// Rentang nilai tiap mapel (RPT-H14): garis = terendah s.d. tertinggi, titik = rata-rata. Diklik = rincian predikat.
export default function SubjectRanges({ data }) {
  const [sort, setSort] = useState('order')
  const [open, setOpen] = useState(null)
  const [low, high] = rangeDomain(data.subjects)
  const at = (value) => ((value - low) * 100) / (high - low)
  return (
    <section className="rounded-2xl bg-white shadow-sm ring-1 ring-slate-200">
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-100 px-4 py-3">
        <div>
          <h3 className="font-semibold text-slate-900">Rentang nilai tiap mapel</h3>
          <p className="text-xs text-slate-500">
            Garis dari nilai terendah sampai tertinggi, titik = rata-rata kelas. Klik mapel untuk
            rinciannya.
          </p>
        </div>
        <select
          aria-label="Urutkan mapel"
          value={sort}
          onChange={(e) => setSort(e.target.value)}
          className="rounded-lg border-0 bg-white px-3 py-2 text-base text-slate-700 ring-1 ring-slate-300 ring-inset sm:text-sm"
        >
          {SORTS.map(([value, label]) => (
            <option key={value} value={value}>
              {label}
            </option>
          ))}
        </select>
      </div>
      <ul className="divide-y divide-slate-100">
        {sortSubjects(data.subjects, sort).map((s) => (
          <li key={s.id}>
            <button
              type="button"
              onClick={() => setOpen(open === s.id ? null : s.id)}
              aria-expanded={open === s.id}
              aria-label={`${s.subject_name}: rata-rata ${formatAverage(s.average) || 'belum ada'}, terendah ${s.lowest ?? '-'}, tertinggi ${s.highest ?? '-'}`}
              className="grid w-full grid-cols-[minmax(0,1fr)_3.5rem] items-center gap-x-4 gap-y-1 px-4 py-2.5 text-left hover:bg-slate-50 focus-visible:outline-2 focus-visible:-outline-offset-2 focus-visible:outline-brand-600 sm:grid-cols-[13rem_minmax(0,1fr)_3.5rem]"
            >
              <span className="min-w-0 text-sm font-medium text-slate-800">
                {s.subject_name}
                {s.missing > 0 && (
                  <span className="block text-xs font-normal text-amber-700">
                    {s.missing} belum bernilai
                  </span>
                )}
              </span>
              <span className="order-last col-span-2 px-5 sm:order-none sm:col-span-1">
                <span className="relative block h-9">
                  <span className="absolute inset-x-0 top-1/2 h-px bg-slate-200" />
                  {s.average !== null && (
                    <>
                      <span
                        className="absolute top-1/2 h-2 -translate-y-1/2 rounded-full bg-brand-200"
                        style={{
                          left: `${at(s.lowest)}%`,
                          width: `${Math.max(at(s.highest) - at(s.lowest), 1)}%`,
                        }}
                      />
                      {(s.lowest === s.highest
                        ? [[`semua ${s.highest}`, 'pl-3 whitespace-nowrap', s.highest]]
                        : [
                            [s.lowest, '-translate-x-full pr-3', s.lowest],
                            [s.highest, 'pl-3', s.highest],
                          ]
                      ).map(([text, side, value], index) => (
                        <span
                          key={index}
                          className={`absolute top-1/2 -translate-y-1/2 text-xs text-slate-500 tabular-nums ${side}`}
                          style={{ left: `${at(value)}%` }}
                        >
                          {text}
                        </span>
                      ))}
                      <span
                        className="absolute top-1/2 size-4 -translate-x-1/2 -translate-y-1/2 rounded-full bg-brand-700 ring-2 ring-white"
                        style={{ left: `${at(s.average)}%` }}
                      />
                    </>
                  )}
                </span>
              </span>
              <span className="text-right font-bold text-slate-900 tabular-nums">
                {formatAverage(s.average) || '–'}
              </span>
            </button>
            {open === s.id && (
              <div className="space-y-1.5 bg-slate-50 px-4 py-3 text-sm text-slate-700">
                <p className="flex flex-wrap gap-x-5 gap-y-1">
                  {data.predicates.map((name) => (
                    <span key={name}>
                      {name}: <b className="text-slate-900 tabular-nums">{s.predicates[name]}</b>{' '}
                      siswa
                    </span>
                  ))}
                </p>
                {s.top_students.length > 0 && (
                  <p>
                    Nilai tertinggi ({s.highest}): {s.top_students.join(', ')}
                  </p>
                )}
              </div>
            )}
          </li>
        ))}
      </ul>
    </section>
  )
}
