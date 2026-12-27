import { CircleCheck, Lock, Play, RotateCcw, Sparkles } from 'lucide-react'
import { Link } from 'react-router-dom'
import { STRIPES } from '../utils/constants'
import { subjectStyle } from '../utils/subjectStyles'
import SubjectIcon from './SubjectIcon'

const STATES = {
  ongoing: { label: 'Sedang dikerjakan', action: 'Lanjutkan', icon: Play, badge: 'bg-amber-100 text-amber-800' },
  new: { label: 'Belum dimulai', action: 'Mulai belajar', icon: Play, badge: 'bg-sky-100 text-sky-800' },
  done: { label: 'Selesai', action: 'Main lagi', icon: RotateCcw, badge: 'bg-brand-100 text-brand-800' },
  locked: { label: 'Terkunci', icon: Lock, badge: 'bg-slate-200 text-slate-700' },
} // prettier-ignore

// Kartu satu media interaktif untuk siswa (halaman Media Interaktif & Beranda).
export default function MediaCard({ material, state }) {
  const style = subjectStyle(material.subject_name)
  const info = STATES[state]
  const ActionIcon = info.icon
  return (
    <article className="group flex flex-col overflow-hidden rounded-2xl bg-white shadow-sm ring-1 ring-slate-200 transition hover:shadow-md">
      <div className={`relative h-28 overflow-hidden ${style.soft}`}>
        <div className={`absolute inset-0 ${STRIPES}`} aria-hidden="true" />
        <SubjectIcon
          name={material.subject_name}
          size="lg"
          className="absolute right-4 -bottom-2 rotate-[-8deg] shadow-lg transition motion-safe:group-hover:scale-110 motion-safe:group-hover:rotate-0"
        />
        <span
          className={`absolute top-3 left-3 inline-flex items-center gap-1 rounded-full px-2.5 py-1 text-xs font-bold ${info.badge}`}
        >
          {state === 'done' && <CircleCheck className="size-3.5" aria-hidden="true" />}
          {state === 'locked' && <Lock className="size-3.5" aria-hidden="true" />}
          {info.label}
        </span>
      </div>
      <div className="flex flex-1 flex-col p-4">
        <h3 className="font-bold text-slate-900">{material.title}</h3>
        <p className="mt-0.5 flex items-center gap-1.5 text-sm text-slate-500">
          <Sparkles className="size-3.5 text-violet-500" aria-hidden="true" />
          {material.subject_name}
        </p>
        <div className="mt-auto pt-4">
          {state === 'locked' ? (
            <p className="text-sm text-slate-600">
              {material.progress?.locked_by
                ? `Selesaikan dulu “${material.progress.locked_by}”.`
                : 'Selesaikan materi sebelumnya dulu.'}
            </p>
          ) : (
            <Link
              to={`/siswa/media/${material.id}`}
              aria-label={`${info.action}: ${material.title}`}
              className="flex items-center justify-center gap-2 rounded-lg bg-brand-600 px-4 py-2.5 text-sm font-semibold text-white transition hover:bg-brand-700 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brand-600"
            >
              <ActionIcon className="size-4" aria-hidden="true" />
              {info.action}
            </Link>
          )}
        </div>
      </div>
    </article>
  )
}
