import {
  BookOpen,
  ChevronRight,
  ClipboardList,
  ClipboardPen,
  PartyPopper,
  Target,
} from 'lucide-react'
import { useState } from 'react'
import { Link } from 'react-router-dom'
import { MISSION_KINDS, percentOf } from '../../../utils/liveHome'
import { dueLabel } from '../../../utils/tasks'
import LiveCard, { Chips, LiveEmpty } from './LiveCard'
import Ring from './Ring'

const KIND_STYLES = {
  assessment: { icon: ClipboardPen, tile: 'bg-violet-600' },
  task: { icon: ClipboardList, tile: 'bg-sky-600' },
  material: { icon: BookOpen, tile: 'bg-brand-600' },
}
const VISIBLE = 5

/** Daftar misi siswa dari data asli; misi hilang sendiri setelah benar-benar dikerjakan. */
export default function MissionList({ missions, doneToday, className }) {
  const [kind, setKind] = useState('all')
  const [showAll, setShowAll] = useState(false)
  const filtered = kind === 'all' ? missions : missions.filter((item) => item.kind === kind)
  const shown = showAll ? filtered : filtered.slice(0, VISIBLE)
  const options = [
    { id: 'all', label: 'Semua', count: missions.length },
    ...Object.entries(MISSION_KINDS)
      .map(([id, label]) => ({
        id,
        label,
        count: missions.filter((item) => item.kind === id).length,
      }))
      .filter((option) => option.count > 0),
  ]
  const total = missions.length + doneToday

  return (
    <LiveCard title="Misi belajarmu" icon={Target} className={className}>
      <div className="mb-4 flex items-center gap-4 rounded-xl bg-brand-50 p-3">
        <Ring
          percent={percentOf(doneToday, total)}
          label={`${doneToday} dari ${total} misi selesai`}
          track="stroke-brand-200"
        >
          <span className="text-sm font-extrabold text-brand-800 tabular-nums">
            {doneToday}/{total}
          </span>
        </Ring>
        <p className="text-sm text-slate-700">
          <strong className="block text-slate-900">
            {doneToday
              ? `${doneToday} tugas/asesmen kamu kumpulkan hari ini`
              : missions.length
                ? 'Mulai dari misi paling atas'
                : 'Tidak ada misi yang menunggu'}
          </strong>
          Misi tercentang sendiri setelah kamu mengerjakannya.
        </p>
      </div>
      {missions.length === 0 ? (
        <LiveEmpty icon={PartyPopper}>
          Semua tugas, asesmen, dan materi sudah tuntas. Hebat!
        </LiveEmpty>
      ) : (
        <>
          <Chips label="Saring misi" options={options} value={kind} onChange={setKind} />
          <ul key={kind} className="mt-3 space-y-2 motion-safe:animate-menu-in">
            {shown.map((mission) => {
              const style = KIND_STYLES[mission.kind]
              return (
                <li key={mission.key}>
                  <Link
                    to={mission.to}
                    className="group flex items-center gap-3 rounded-xl p-3 ring-1 ring-slate-200 transition hover:bg-brand-50 hover:ring-brand-300 focus-visible:outline-2 focus-visible:outline-brand-600"
                  >
                    <span
                      className={`flex size-10 shrink-0 items-center justify-center rounded-xl text-white transition motion-safe:group-hover:scale-110 ${style.tile}`}
                    >
                      <style.icon className="size-5" aria-hidden="true" />
                    </span>
                    <span className="min-w-0 flex-1">
                      <span className="block truncate text-sm font-bold text-slate-900">
                        {mission.title}
                      </span>
                      <span className="block truncate text-xs text-slate-600">
                        {/* Tenggat ditulis dulu: di HP yang terpotong nama mapelnya, bukan tenggatnya. */}
                        {mission.at && (
                          <span className={mission.late ? 'font-semibold text-red-700' : ''}>
                            {mission.late ? 'Terlambat, ' : ''}tenggat {dueLabel(mission.at)}
                            {' · '}
                          </span>
                        )}
                        {mission.subject}
                      </span>
                    </span>
                    <span className="flex shrink-0 items-center text-sm font-bold text-brand-700">
                      <span className="hidden sm:inline">{mission.action}</span>
                      <ChevronRight
                        className="size-5 transition motion-safe:group-hover:translate-x-0.5"
                        aria-hidden="true"
                      />
                    </span>
                  </Link>
                </li>
              )
            })}
          </ul>
          {filtered.length > VISIBLE && (
            <button
              type="button"
              onClick={() => setShowAll((value) => !value)}
              className="mt-3 self-start text-sm font-semibold text-brand-700 hover:underline"
            >
              {showAll ? 'Tampilkan lebih sedikit' : `Lihat ${filtered.length - VISIBLE} misi lagi`}
            </button>
          )}
        </>
      )}
    </LiveCard>
  )
}
