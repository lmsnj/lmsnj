import { CalendarDays, CircleCheck, ClipboardList, ClipboardPen, Coffee } from 'lucide-react'
import { useState } from 'react'
import { Link } from 'react-router-dom'
import useServerClock from '../../../hooks/useServerClock'
import { ROLES } from '../../../utils/constants'
import {
  clockText,
  dayLabels,
  lessonStatus,
  secondsOfDay,
  toSeconds,
} from '../../../utils/liveHome'
import { subjectStyle } from '../../../utils/subjectStyles'
import SubjectIcon from '../../SubjectIcon'
import LiveCard, { LiveEmpty } from './LiveCard'

const DEADLINES = {
  task: { icon: ClipboardList, label: 'Tenggat tugas', tone: 'bg-sky-100 text-sky-800' },
  assessment: { icon: ClipboardPen, label: 'Tenggat asesmen', tone: 'bg-violet-100 text-violet-800' },
} // prettier-ignore

const timeFormat = new Intl.DateTimeFormat('id-ID', {
  hour: '2-digit',
  minute: '2-digit',
  timeZone: 'Asia/Jakarta',
})

function LessonRow({ lesson, status, isTeacher }) {
  const base = isTeacher ? '/guru/kelas' : '/siswa/mapel'
  const people = isTeacher ? lesson.classrooms : lesson.teachers
  return (
    <li>
      <Link
        to={`${base}/${lesson.teaching_assignment}`}
        className={`flex items-center gap-3 rounded-xl p-3 ring-1 transition hover:shadow-md focus-visible:outline-2 focus-visible:outline-brand-600 ${
          status === 'now'
            ? 'bg-brand-50 ring-2 ring-brand-500'
            : `ring-slate-200/70 ${subjectStyle(lesson.subject_name).soft}`
        } ${status === 'done' ? 'opacity-70' : ''}`}
      >
        <span className="w-11 shrink-0 text-sm tabular-nums">
          <span className="block font-bold text-slate-900">
            {clockText(toSeconds(lesson.starts_at))}
          </span>
          <span className="block text-xs text-slate-600">
            {clockText(toSeconds(lesson.ends_at))}
          </span>
        </span>
        <SubjectIcon name={lesson.subject_name} size="md" />
        <span className="min-w-0 flex-1">
          <span className="block truncate text-sm font-bold text-slate-900">
            {lesson.subject_name}
          </span>
          <span className="block truncate text-xs text-slate-600">{people.join(', ')}</span>
        </span>
        {status === 'now' && (
          <span className="shrink-0 rounded-full bg-brand-600 px-2 py-0.5 text-xs font-bold text-white">
            Sekarang
          </span>
        )}
        {status === 'done' && (
          <CircleCheck className="size-5 shrink-0 text-ok-600" aria-label="Selesai" />
        )}
      </Link>
    </li>
  )
}

function DeadlineRow({ item, isTeacher }) {
  const kind = DEADLINES[item.kind]
  const Icon = item.done ? CircleCheck : kind.icon
  const page = item.kind === 'task' ? 'tugas' : 'asesmen'
  return (
    <li>
      <Link
        to={`/${isTeacher ? 'guru' : 'siswa'}/${page}/${item.id}`}
        className="flex items-center gap-3 rounded-xl p-2.5 ring-1 ring-slate-200/70 transition hover:bg-slate-50 focus-visible:outline-2 focus-visible:outline-brand-600"
      >
        <span
          className={`flex size-9 shrink-0 items-center justify-center rounded-lg ${item.done ? 'bg-ok-100 text-ok-700' : kind.tone}`}
        >
          <Icon className="size-5" aria-hidden="true" />
        </span>
        <span className="min-w-0 flex-1">
          <span className="block truncate text-sm font-semibold text-slate-900">{item.title}</span>
          <span className="block truncate text-xs text-slate-600">
            {item.opens ? 'Ujian dibuka' : kind.label} {timeFormat.format(new Date(item.at))} ·{' '}
            {isTeacher ? item.classroom_name : item.subject_name}
          </span>
        </span>
        {item.done && <span className="shrink-0 text-xs font-semibold text-ok-700">Selesai</span>}
      </Link>
    </li>
  )
}

/** Kalender 7 hari: klik satu hari untuk melihat pelajaran dan tenggat hari itu. */
export default function WeekAgenda({ days, role, offset, className }) {
  const [selected, setSelected] = useState(days[0].date)
  const now = secondsOfDay(useServerClock(offset))
  const isTeacher = role === ROLES.TEACHER
  const day = days.find((item) => item.date === selected) ?? days[0]
  const isToday = day.date === days[0].date

  return (
    <LiveCard
      title="Agenda 7 hari"
      icon={CalendarDays}
      className={className}
      action={
        <Link
          to={isTeacher ? '/guru/jadwal' : '/siswa/jadwal'}
          className="text-sm font-semibold text-brand-700 hover:underline"
        >
          Jadwal lengkap
        </Link>
      }
    >
      <div className="grid grid-cols-7 gap-1 sm:gap-2" role="group" aria-label="Pilih hari">
        {days.map((item) => {
          const label = dayLabels(item.date)
          const isActive = item.date === day.date
          const open = item.deadlines.filter((deadline) => !deadline.done).length
          return (
            <button
              key={item.date}
              type="button"
              aria-pressed={isActive}
              aria-label={`${label.title}: ${item.lessons.length} pelajaran, ${open} tenggat`}
              onClick={() => setSelected(item.date)}
              className={`flex flex-col items-center rounded-xl py-2 transition focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brand-600 ${
                isActive
                  ? 'bg-brand-600 text-white shadow-md'
                  : 'bg-slate-50 text-slate-600 hover:bg-brand-50'
              }`}
            >
              <span className="text-xs font-medium">{label.name}</span>
              <span
                className={`text-lg font-extrabold tabular-nums ${isActive ? '' : 'text-slate-900'}`}
              >
                {label.number}
              </span>
              <span className="flex h-2 items-center gap-0.5" aria-hidden="true">
                {item.lessons.length > 0 && (
                  <span
                    className={`size-1.5 rounded-full ${isActive ? 'bg-white' : 'bg-brand-500'}`}
                  />
                )}
                {open > 0 && (
                  <span
                    className={`size-1.5 rounded-full ${isActive ? 'bg-accent-light' : 'bg-accent'}`}
                  />
                )}
              </span>
            </button>
          )
        })}
      </div>
      <p className="mt-2 flex gap-4 text-xs text-slate-600" aria-hidden="true">
        <span className="flex items-center gap-1.5">
          <span className="size-1.5 rounded-full bg-brand-500" /> Pelajaran
        </span>
        <span className="flex items-center gap-1.5">
          <span className="size-1.5 rounded-full bg-accent" /> Tenggat / ujian
        </span>
      </p>

      <div key={day.date} className="mt-4 flex flex-1 flex-col motion-safe:animate-menu-in">
        <h3 className="mb-2 text-sm font-bold text-slate-900">
          {isToday ? 'Hari ini' : dayLabels(day.date).title}
        </h3>
        {day.lessons.length + day.deadlines.length === 0 ? (
          <LiveEmpty icon={Coffee}>Tidak ada pelajaran maupun tenggat.</LiveEmpty>
        ) : (
          <div className="space-y-4">
            {day.deadlines.length > 0 && (
              <ul className="space-y-2">
                {day.deadlines.map((item) => (
                  <DeadlineRow key={`${item.kind}-${item.id}`} item={item} isTeacher={isTeacher} />
                ))}
              </ul>
            )}
            {day.lessons.length > 0 && (
              <ul className="space-y-2">
                {day.lessons.map((lesson) => (
                  <LessonRow
                    key={`${lesson.starts_at}-${lesson.teaching_assignment}`}
                    lesson={lesson}
                    status={isToday ? lessonStatus(lesson, now) : 'upcoming'}
                    isTeacher={isTeacher}
                  />
                ))}
              </ul>
            )}
          </div>
        )}
      </div>
    </LiveCard>
  )
}
