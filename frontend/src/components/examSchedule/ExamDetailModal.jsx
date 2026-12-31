import {
  CalendarClock,
  Eye,
  EyeOff,
  MonitorCheck,
  SlidersHorizontal,
  UserRound,
} from 'lucide-react'
import { useState } from 'react'
import { Link } from 'react-router-dom'
import { PHASES, phaseOf } from '../../utils/examCalendar'
import { settingsSummary } from '../../utils/examSchedule'
import { longDate, windowLabel } from '../../utils/sasSchedule'
import Button from '../Button'
import Modal from '../Modal'
import SubjectIcon from '../SubjectIcon'

/** Rincian satu kartu: kelas-kelasnya bisa dicentang, lalu semua tindakan berlaku untuk yang dicentang. */
export default function ExamDetailModal({
  group,
  now,
  base,
  busy,
  onClose,
  onSchedule,
  onSettings,
  onPublish,
}) {
  const [checked, setChecked] = useState(() => new Set(group.items.map((a) => a.id)))
  const picked = group.items.filter((a) => checked.has(a.id))
  const first = group.items[0]
  const toggle = (id) => {
    const next = new Set(checked)
    if (!next.delete(id)) next.add(id)
    setChecked(next)
  }

  return (
    <Modal open title="Rincian ujian" onClose={onClose} size="lg">
      <div className="mb-4 flex items-center gap-3">
        <SubjectIcon name={group.subject} size="md" />
        <div className="min-w-0">
          <p className="font-bold text-slate-900">{group.title}</p>
          <p className="text-sm text-slate-600">
            {first.opens_at
              ? `${longDate(new Date(first.opens_at))}, ${windowLabel(first)}`
              : 'Belum dijadwalkan'}
            {first.duration_minutes ? ` · ${first.duration_minutes} menit` : ''}
          </p>
        </div>
      </div>
      {group.items.length > 1 && (
        <p className="mb-2 text-sm text-slate-600">
          Hapus centang kelas yang tidak ingin ikut diubah.
        </p>
      )}
      <ul className="divide-y divide-slate-100 rounded-xl ring-1 ring-slate-200">
        {group.items.map((a) => {
          const phase = PHASES[phaseOf([a], now)]
          return (
            <li key={a.id} className="flex flex-wrap items-center gap-x-3 gap-y-1 p-3">
              <label className="flex min-w-0 flex-1 basis-64 items-start gap-3">
                <input
                  type="checkbox"
                  checked={checked.has(a.id)}
                  onChange={() => toggle(a.id)}
                  className="mt-1 size-4 rounded border-slate-300 text-brand-600"
                />
                <span className="min-w-0">
                  <span className="flex flex-wrap items-center gap-2">
                    <span className="font-bold text-slate-900">{a.classroom_name}</span>
                    <span
                      className={`rounded-full px-2 py-0.5 text-xs font-semibold ${phase.pill}`}
                    >
                      {phase.label}
                    </span>
                  </span>
                  <span className="block text-xs text-slate-600">
                    {a.question_count} soal · {a.submitted_count}/{a.student_count} mengumpulkan
                    {settingsSummary(a) && ` · ${settingsSummary(a)}`}
                  </span>
                  {a.proctor_names?.length > 0 && (
                    <span className="mt-0.5 flex items-center gap-1 text-xs text-slate-600">
                      <UserRound className="size-3.5" aria-hidden="true" />
                      {a.proctor_names.join(', ')}
                    </span>
                  )}
                </span>
              </label>
              {a.is_published && (
                <Link
                  to={`${base}/pengawasan/${a.id}`}
                  className="inline-flex items-center gap-1 text-sm font-semibold text-brand-700 hover:underline"
                >
                  <MonitorCheck className="size-4" aria-hidden="true" /> Awasi
                </Link>
              )}
            </li>
          )
        })}
      </ul>
      <div className="sticky -bottom-4 -mx-5 mt-4 -mb-4 flex flex-wrap gap-2 border-t border-slate-200 bg-white px-5 py-3">
        <Button onClick={() => onSchedule(picked)} disabled={!picked.length || busy}>
          <CalendarClock className="size-4" aria-hidden="true" />
          {first.opens_at ? 'Ubah jadwal' : 'Jadwalkan'}
        </Button>
        {picked.some((a) => !a.is_published) && (
          <Button variant="secondary" onClick={() => onPublish(picked, true)} loading={busy}>
            <Eye className="size-4" aria-hidden="true" /> Terbitkan
          </Button>
        )}
        {picked.some((a) => a.is_published) && (
          <Button variant="secondary" onClick={() => onPublish(picked, false)} loading={busy}>
            <EyeOff className="size-4" aria-hidden="true" /> Jadikan draf
          </Button>
        )}
        <Button
          variant="secondary"
          onClick={() => onSettings(picked)}
          disabled={!picked.length || busy}
        >
          <SlidersHorizontal className="size-4" aria-hidden="true" /> Pengaturan
        </Button>
      </div>
    </Modal>
  )
}
