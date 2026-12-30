import { CheckCircle2, ChevronDown, Hourglass, PencilLine, ShieldCheck } from 'lucide-react'
import { useState } from 'react'
import { Link } from 'react-router-dom'
import Badge from '../../../components/Badge'
import { collectedPercent } from '../../../utils/gradeCollection'
import { HOMEROOM_STATES, nextStep } from '../../../utils/homeroomBoard'
import { REPORT_STATES } from '../../../utils/rapor'

const BAR_TONES = { done: 'bg-ok-600', partial: 'bg-amber-400', none: 'bg-slate-200' }
const dateTime = new Intl.DateTimeFormat('id-ID', { dateStyle: 'medium', timeStyle: 'short' })

function PartLine({ label, done, total, missing, optional }) {
  const complete = !missing.length
  return (
    <li>
      <span className="flex justify-between gap-3">
        <span className="text-slate-700">
          {label}
          {optional && <span className="text-slate-500"> (boleh kosong)</span>}
        </span>
        <span
          className={`shrink-0 tabular-nums ${complete ? 'text-ok-700' : optional ? 'text-slate-600' : 'text-amber-700'}`}
        >
          {done}/{total} siswa
        </span>
      </span>
      {!complete && !optional && (
        <span className="block text-xs text-slate-500">
          Belum: {missing.length === total ? 'semua siswa' : missing.join(', ')}
        </span>
      )}
    </li>
  )
}

// Satu rombel di Progres Wali Kelas: kemajuan isian wajib, langkah berikutnya, dan rincian siswanya.
// `own` = dilihat wali kelasnya sendiri: tanpa centang pengingat, rincian langsung terbuka.
export default function HomeroomProgressRow({ row, term, own, selected, onToggle, fresh }) {
  const [open, setOpen] = useState(own)
  const teacher = row.homeroom_teacher
  const percent = collectedPercent(row)
  const state = HOMEROOM_STATES[row.status]
  const locked = row.state !== 'draft'
  const fillHref = `?tab=wali-kelas&semester=${term}&rombel=${row.id}`
  return (
    <li className={`transition-colors duration-700 ${fresh ? 'bg-brand-50' : ''}`}>
      <div className="flex items-center gap-3 px-4 py-3">
        {!own && (
          <span className="flex size-4 shrink-0 items-center justify-center">
            {teacher && row.todo ? (
              <input
                type="checkbox"
                className="size-4 rounded border-slate-300 text-brand-600 focus:ring-brand-500"
                checked={selected.has(row.id)}
                onChange={() => onToggle(row.id)}
                aria-label={`Pilih ${row.name} untuk diingatkan`}
              />
            ) : (
              row.status === 'done' && (
                <CheckCircle2 className="size-4 text-ok-600" aria-hidden="true" />
              )
            )}
          </span>
        )}
        <button
          type="button"
          onClick={() => setOpen(!open)}
          aria-expanded={open}
          className="grid min-w-0 flex-1 grid-cols-[minmax(0,1fr)_auto_auto] items-center gap-x-3 gap-y-2 rounded-lg text-left focus-visible:outline-2 focus-visible:outline-brand-600 lg:grid-cols-[minmax(0,1fr)_minmax(0,1.2fr)_8.5rem_auto]"
        >
          <span className="min-w-0">
            <span className="flex flex-wrap items-center gap-x-2 font-medium text-slate-900">
              {row.name}
              {fresh && <Badge color="green">Baru diisi</Badge>}
            </span>
            <span className={`block text-sm ${teacher ? 'text-slate-600' : 'text-red-700'}`}>
              {teacher?.name ?? 'Belum ada wali kelas'}
            </span>
          </span>
          <span className="order-last col-span-3 lg:order-none lg:col-span-1">
            <span className="flex items-center gap-2">
              <span className="h-2 flex-1 overflow-hidden rounded-full bg-slate-100">
                <span
                  className={`block h-full rounded-full transition-all duration-700 motion-reduce:transition-none ${BAR_TONES[row.status]}`}
                  style={{ width: `${percent}%` }}
                />
              </span>
              <span className="w-10 text-right text-sm font-semibold text-slate-700 tabular-nums">
                {percent}%
              </span>
            </span>
            <span className="mt-1 block text-xs text-slate-600">{nextStep(row)}</span>
          </span>
          <span className="lg:text-right">
            {locked ? (
              <Badge color={REPORT_STATES[row.state].color}>{REPORT_STATES[row.state].label}</Badge>
            ) : (
              <Badge color={row.ready ? 'blue' : state.color}>
                {row.ready ? 'Siap diajukan' : state.short}
              </Badge>
            )}
          </span>
          <ChevronDown
            className={`size-4 shrink-0 text-slate-500 transition ${open ? 'rotate-180' : ''}`}
            aria-hidden="true"
          />
        </button>
      </div>
      {open && (
        <div className={`space-y-3 bg-slate-50 py-3 pr-4 text-sm ${own ? 'pl-4' : 'pl-11'}`}>
          <ul className="space-y-1.5">
            {row.parts.map((part) => (
              <PartLine key={part.id} {...part} />
            ))}
            <PartLine
              label="Ekstrakurikuler"
              done={row.members - row.without_extras.length}
              total={row.members}
              missing={row.without_extras}
              optional
            />
          </ul>
          {row.waitingFor.length > 0 && (
            <div className="rounded-lg bg-white p-3 ring-1 ring-slate-200">
              <p className="flex items-center gap-2 font-medium text-slate-800">
                <Hourglass className="size-4 text-amber-600" aria-hidden="true" />
                Menunggu pihak lain (bukan tugas wali kelas)
              </p>
              <ul className="mt-1 list-disc pl-10 text-slate-600">
                {row.waitingFor.map((text) => (
                  <li key={text}>{text}</li>
                ))}
              </ul>
            </div>
          )}
          <div className="flex flex-wrap items-center justify-between gap-3">
            <span className="flex flex-wrap gap-2">
              <Link
                to={fillHref}
                className="inline-flex items-center gap-2 rounded-lg bg-brand-600 px-3 py-2 font-semibold text-white hover:bg-brand-700"
              >
                <PencilLine className="size-4" aria-hidden="true" />
                {own && row.status !== 'done' ? 'Isi sekarang' : 'Buka data wali kelas'}
              </Link>
              {row.ready && (
                <Link
                  to="?tab=status"
                  className="inline-flex items-center gap-2 rounded-lg bg-white px-3 py-2 font-semibold text-brand-700 ring-1 ring-slate-300 hover:bg-slate-50"
                >
                  <ShieldCheck className="size-4" aria-hidden="true" /> Status & Validasi
                </Link>
              )}
            </span>
            {row.last_update && (
              <span className="text-xs text-slate-500">
                Terakhir diisi {dateTime.format(new Date(row.last_update))}
              </span>
            )}
          </div>
        </div>
      )}
    </li>
  )
}
