import { CalendarPlus, GripVertical, TriangleAlert } from 'lucide-react'
import { PHASES } from '../../utils/examCalendar'
import { subjectStyle } from '../../utils/subjectStyles'
import SubjectIcon from '../SubjectIcon'

/** Teks kelas singkat: maksimal tiga nama, sisanya angka. */
const classText = (items) => {
  const names = items.map((a) => a.classroom_name)
  return names.length > 3 ? `${names.slice(0, 2).join(', ')} +${names.length - 2} kelas` : names.join(', ')
} // prettier-ignore

/**
 * Kartu satu ujian (bisa beberapa kelas). Bisa diseret ke hari lain dengan tetikus; di HP dan
 * keyboard cukup ditekan. `tray` = kartu di deretan "Belum dijadwalkan".
 */
export default function ExamCard({ group, phase, clash, tray, onOpen, onDrag, dragging }) {
  const info = PHASES[phase]
  const draggable = phase !== 'done' && phase !== 'live'
  return (
    <button
      type="button"
      draggable={draggable}
      onDragStart={(event) => {
        event.dataTransfer.effectAllowed = 'move'
        event.dataTransfer.setData('text/plain', group.key) // Firefox butuh isi agar bisa diseret
        onDrag(group)
      }}
      onDragEnd={() => onDrag(null)}
      onClick={() => onOpen(group)}
      title={`${group.title} · ${info.label}${draggable ? ' · seret ke hari lain untuk memindahkan' : ''}`}
      className={`group w-full rounded-xl p-2.5 text-left ring-1 ring-slate-900/10 transition hover:-translate-y-0.5 hover:shadow-md focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brand-600 motion-reduce:hover:translate-y-0 ${
        subjectStyle(group.subject).soft
      } ${draggable ? 'cursor-grab active:cursor-grabbing' : ''} ${dragging ? 'opacity-40' : ''} ${
        phase === 'done' ? 'opacity-60' : ''
      }`}
    >
      {/* Di papan minggu kolomnya sempit: nama mapel ditulis di bawah ikon agar tidak terpotong. */}
      <span className={tray ? 'flex items-start gap-2' : 'flex items-start gap-2 lg:block'}>
        <SubjectIcon name={group.subject} />
        <span className="min-w-0 flex-1">
          <span
            className={`line-clamp-3 text-sm leading-snug font-bold break-words text-slate-900 ${tray ? '' : 'lg:mt-1'}`}
          >
            {group.subject}
          </span>
          {tray && <span className="block truncate text-xs text-slate-600">{group.title}</span>}
        </span>
        {tray && (
          <GripVertical
            className="hidden size-4 shrink-0 text-slate-500 lg:block"
            aria-hidden="true"
          />
        )}
      </span>
      <span className="mt-1.5 line-clamp-2 text-xs text-slate-700">{classText(group.items)}</span>
      <span className="mt-1.5 flex flex-wrap items-center gap-1.5 text-xs">
        <span
          className={`inline-flex items-center gap-1 rounded-full px-2 py-0.5 font-semibold ${info.pill}`}
        >
          <span
            className={`size-1.5 rounded-full ${info.dot} ${phase === 'live' ? 'motion-safe:animate-pulse' : ''}`}
            aria-hidden="true"
          />
          {info.label}
        </span>
        {clash && (
          <span className="inline-flex items-center gap-1 font-semibold text-amber-800">
            <TriangleAlert className="size-3.5" aria-hidden="true" /> Bertumpuk
          </span>
        )}
        {tray && (
          <span className="ml-auto inline-flex items-center gap-1 font-semibold text-brand-700">
            <CalendarPlus className="size-3.5" aria-hidden="true" /> Jadwalkan
          </span>
        )}
      </span>
    </button>
  )
}
