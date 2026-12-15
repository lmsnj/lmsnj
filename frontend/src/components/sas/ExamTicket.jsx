import { ArrowRight, Award, Clock, Hourglass, IdCard, ListChecks, Lock, Timer } from 'lucide-react'
import { Link } from 'react-router-dom'
import {
  canWorkNow,
  dateBox,
  isHighlighted,
  openTime,
  relativeLabel,
  sasStatus,
  STATUS_INFO,
  subjectColor,
  todayLabel,
  windowLabel,
} from '../../utils/sasSchedule'

const Info = ({ icon: Icon, children }) => (
  <span className="inline-flex items-center gap-1.5">
    <Icon className="size-4 text-sas-muted/70" aria-hidden="true" />
    {children}
  </span>
)

/** Satu asesmen bergaya tiket: kotak tanggal warna mapel, info, dan tombol ke halaman detail. */
export default function ExamTicket({ assessment: a, now }) {
  const status = sasStatus(a, now)
  const info = STATUS_INFO[status]
  const color = subjectColor(a)
  const start = openTime(a) ?? new Date(a.due_at).getTime()
  const box = dateBox(start)
  const highlighted = isHighlighted(a, now)
  const today = todayLabel(a, now)
  const work = canWorkNow(a, now)

  return (
    <article
      className={`flex flex-col gap-4 rounded-3xl bg-white p-4 sm:flex-row sm:items-center sm:p-5 ${
        highlighted
          ? `border-2 ${color.border} shadow-lg shadow-slate-900/10`
          : 'border border-sas-line'
      }`}
    >
      <div className="flex min-w-0 flex-1 items-start gap-4">
        <div
          className={`flex w-16 shrink-0 flex-col items-center rounded-2xl py-2 text-white sm:w-20 ${color.bg}`}
          aria-label={`${box.day} ${box.date} ${box.month}`}
        >
          <span className="text-xs font-bold tracking-wider opacity-90">{box.day}</span>
          <span className="text-3xl leading-none font-extrabold sm:text-4xl">{box.date}</span>
          <span className="text-xs font-bold tracking-wider opacity-90">{box.month}</span>
        </div>

        <div className="min-w-0 flex-1">
          <div className="flex flex-wrap gap-1.5">
            <span className={`rounded-full px-2.5 py-0.5 text-xs font-semibold ${info.pill}`}>
              {info.label}
            </span>
            {a.exam_event && (
              <span className="inline-flex items-center gap-1 rounded-full bg-slate-100 px-2.5 py-0.5 text-xs font-semibold text-slate-700">
                <IdCard className="size-3.5" aria-hidden="true" /> Wajib kartu ujian
              </span>
            )}
            {a.locked_by_material && (
              <span className="inline-flex items-center gap-1 rounded-full bg-slate-100 px-2.5 py-0.5 text-xs font-semibold text-slate-700">
                <Lock className="size-3.5" aria-hidden="true" /> Terkunci materi
              </span>
            )}
            {today && (
              <span className="rounded-full bg-sas-gold/25 px-2.5 py-0.5 text-xs font-semibold text-amber-900">
                {today}
              </span>
            )}
          </div>
          <p className="mt-2 truncate text-xs text-sas-muted">{a.title}</p>
          <h3 className="text-lg leading-snug font-extrabold text-sas-ink sm:text-xl">
            {a.subject_name}
          </h3>
          <p className="mt-1.5 flex flex-wrap gap-x-4 gap-y-1 text-sm text-sas-muted">
            <Info icon={ListChecks}>
              <b className="text-sas-ink">{a.question_count}</b> soal
            </Info>
            <Info icon={Award}>
              <b className="text-sas-ink">{a.max_score}</b> poin
            </Info>
            <Info icon={Timer}>
              {a.duration_minutes ? (
                <>
                  <b className="text-sas-ink">{a.duration_minutes}</b> menit
                </>
              ) : (
                'Tanpa batas waktu'
              )}
            </Info>
            <Info icon={Clock}>{windowLabel(a)}</Info>
            <Info icon={Hourglass}>{relativeLabel(a, now)}</Info>
          </p>
        </div>
      </div>

      <Link
        to={`/siswa/asesmen/${a.id}`}
        className={`inline-flex min-h-11 shrink-0 items-center justify-center gap-2 rounded-xl px-5 py-2.5 text-sm font-bold transition focus-visible:ring-4 focus-visible:outline-none ${
          work
            ? 'bg-sas-gold text-sas-ink hover:brightness-95 focus-visible:ring-sas-gold/40'
            : 'bg-sas-forest text-white hover:bg-brand-900 focus-visible:ring-brand-300'
        }`}
      >
        {work ? 'Kerjakan sekarang' : 'Lihat detail'}
        <ArrowRight className="size-4" aria-hidden="true" />
        <span className="sr-only">: {a.subject_name}</span>
      </Link>
    </article>
  )
}
