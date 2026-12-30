import { CalendarOff, CircleCheck, Coffee } from 'lucide-react'
import useServerClock from '../../../hooks/useServerClock'
import { clockText, countdown, lessonState, secondsOfDay, toSeconds } from '../../../utils/liveHome'
import { periodLabel } from '../../../utils/timetable'
import Ring from './Ring'

const range = (lesson) =>
  `${clockText(toSeconds(lesson.starts_at))}–${clockText(toSeconds(lesson.ends_at))}`

function Quiet({ icon: Icon, title, children }) {
  return (
    <div className="flex h-full items-center gap-4">
      <Icon className="size-12 shrink-0 text-accent-light" aria-hidden="true" />
      <div>
        <p className="text-lg font-bold">{title}</p>
        <p className="text-sm text-brand-100">{children}</p>
      </div>
    </div>
  )
}

/**
 * Pelajaran yang sedang berlangsung + hitung mundur (berdetak tiap detik mengikuti jam server).
 * `who(lesson)` = baris kedua: nama guru (siswa) atau kelas (guru).
 */
export default function NowCard({ lessons, hasTimetable, offset, who }) {
  const now = secondsOfDay(useServerClock(offset))
  const { phase, current, next, left, percent } = lessonState(lessons, now)

  if (!hasTimetable) {
    return (
      <Quiet icon={CalendarOff} title="Jadwal belum tersedia">
        Hitung mundur pelajaran tampil setelah jadwal sekolah diimpor.
      </Quiet>
    )
  }
  if (phase === 'empty') {
    return (
      <Quiet icon={Coffee} title="Tidak ada pelajaran hari ini">
        Lihat hari lain di kalender di bawah.
      </Quiet>
    )
  }
  if (phase === 'finished') {
    return (
      <Quiet icon={CircleCheck} title="Pelajaran hari ini selesai">
        {lessons.length} pelajaran sudah dilalui.
      </Quiet>
    )
  }

  const lesson = current ?? next
  return (
    <div>
      <p className="flex items-center gap-2 text-xs font-bold tracking-wide uppercase">
        <span className="relative flex size-2.5" aria-hidden="true">
          {current && (
            <span className="absolute inline-flex size-full rounded-full bg-accent-light opacity-75 motion-safe:animate-ping" />
          )}
          <span className="relative inline-flex size-2.5 rounded-full bg-accent-light" />
        </span>
        {current ? 'Sedang berlangsung' : 'Pelajaran berikutnya'}
      </p>
      <div className="mt-3 flex items-center gap-4">
        <Ring
          percent={percent ?? 0}
          label={current ? `${percent}% waktu pelajaran berjalan` : 'Belum dimulai'}
          className="size-24"
          track="stroke-white/20"
          bar="stroke-accent-light"
        >
          <span
            className={`font-extrabold tabular-nums ${left < 3600 ? 'text-xl' : 'px-3 text-xs leading-tight'}`}
          >
            {countdown(left)}
          </span>
          <span className="text-[10px] text-brand-100">{current ? 'tersisa' : 'lagi'}</span>
        </Ring>
        <div className="min-w-0">
          <p className="line-clamp-2 text-lg leading-snug font-bold">{lesson.subject_name}</p>
          <p className="truncate text-sm text-brand-100">{who(lesson)}</p>
          <p className="mt-1 text-sm tabular-nums">
            {range(lesson)}
            {lesson.periods.length > 0 && ` · ${periodLabel(lesson.periods)}`}
          </p>
        </div>
      </div>
      {current && next && (
        <p className="mt-3 truncate border-t border-white/20 pt-3 text-sm text-brand-100">
          Berikutnya {clockText(toSeconds(next.starts_at))}:{' '}
          <strong className="text-white">{next.subject_name}</strong>
        </p>
      )}
    </div>
  )
}
