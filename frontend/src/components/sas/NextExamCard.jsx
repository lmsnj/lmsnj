import { ArrowRight, IdCard, PartyPopper } from 'lucide-react'
import { Link } from 'react-router-dom'
import {
  clockLabel,
  countdownParts,
  longDate,
  openTime,
  windowLabel,
} from '../../utils/sasSchedule'

const BOXES = [
  ['days', 'hari'],
  ['hours', 'jam'],
  ['minutes', 'menit'],
  ['seconds', 'detik'],
]

const pad = (value) => String(value).padStart(2, '0')

/**
 * Kartu "Ujian terdekat" (hijau tua): hitung mundur ke jam dibuka, atau sisa waktu sampai
 * tenggat saat ujian berlangsung. `next` dari utils/sasSchedule.js::nextExam (null = semua selesai).
 */
export default function NextExamCard({ next, now, hasAny }) {
  if (!next) {
    return (
      <section className="flex flex-col justify-center rounded-3xl bg-sas-forest p-6 text-white sm:p-8">
        <PartyPopper className="size-10 text-sas-gold" aria-hidden="true" />
        <h2 className="mt-3 text-2xl font-extrabold">
          {hasAny ? 'Alhamdulillah, semua asesmen selesai' : 'Belum ada jadwal asesmen'}
        </h2>
        <p className="mt-1 text-sm text-white/75">
          {hasAny
            ? 'Tidak ada lagi asesmen yang menunggu dikerjakan.'
            : 'Jadwal dari guru/panitia akan muncul di sini.'}
        </p>
      </section>
    )
  }

  const { assessment: a, status, target } = next
  const ongoing = status === 'ongoing'
  const parts = countdownParts(target - now)
  const start = openTime(a) ?? new Date(a.due_at).getTime()

  return (
    <section
      aria-labelledby="ujian-terdekat"
      className="flex flex-col rounded-3xl bg-sas-forest p-6 text-white sm:p-7"
    >
      <p className="inline-flex items-center gap-2 text-xs font-bold tracking-wide text-sas-gold uppercase">
        <span className="relative flex size-2.5" aria-hidden="true">
          <span className="absolute inline-flex size-full rounded-full bg-sas-gold opacity-75 motion-safe:animate-ping" />
          <span className="relative inline-flex size-2.5 rounded-full bg-sas-gold" />
        </span>
        {ongoing ? 'Sedang berlangsung · sisa waktu' : 'Ujian terdekat · dibuka dalam'}
      </p>
      <h2 id="ujian-terdekat" className="mt-2 text-3xl leading-tight font-extrabold sm:text-4xl">
        {a.subject_name}
      </h2>
      <p className="mt-1 text-sm text-white/80">
        {longDate(start)} · {windowLabel(a)} · {a.question_count} soal
      </p>

      <div
        role="timer"
        aria-label={`${parts.days} hari ${parts.hours} jam ${parts.minutes} menit lagi`}
        className="mt-5 grid max-w-md grid-cols-4 gap-2 sm:gap-3"
      >
        {BOXES.map(([key, label]) => (
          <div
            key={key}
            className="rounded-2xl bg-white/10 px-2 py-3 text-center ring-1 ring-white/15"
          >
            <span
              className="block text-2xl font-extrabold tabular-nums sm:text-3xl"
              aria-hidden="true"
            >
              {pad(parts[key])}
            </span>
            <span className="block text-xs text-white/70" aria-hidden="true">
              {label}
            </span>
          </div>
        ))}
      </div>

      <div className="mt-5 flex flex-wrap items-center gap-x-4 gap-y-2">
        <Link
          to={`/siswa/asesmen/${a.id}`}
          className="inline-flex min-h-11 items-center gap-2 rounded-xl bg-sas-gold px-5 py-2.5 text-sm font-bold text-sas-ink shadow-sm transition hover:brightness-95 focus-visible:ring-4 focus-visible:ring-sas-gold/40 focus-visible:outline-none"
        >
          {ongoing && !a.locked_by_material ? 'Kerjakan sekarang' : 'Lihat detail ujian'}
          <ArrowRight className="size-4" aria-hidden="true" />
        </Link>
        {a.exam_event && (
          <span className="inline-flex items-center gap-1.5 text-xs text-white/80">
            <IdCard className="size-4" aria-hidden="true" /> Wajib menunjukkan kartu ujian
          </span>
        )}
      </div>
      {ongoing && (
        <p className="mt-3 text-xs text-white/60">Ditutup pukul {clockLabel(target)} WIB</p>
      )}
    </section>
  )
}
