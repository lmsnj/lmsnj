import {
  dateBox,
  isHighlighted,
  openTime,
  subjectColor,
  weekdayClock,
} from '../../utils/sasSchedule'

/**
 * Linimasa ujian: semua asesmen urut jam dibuka, disambung satu garis. Hari ini / berlangsung =
 * lingkaran penuh warna mapel, sudah lewat = abu-abu, akan datang = garis tepi berwarna.
 * Di HP bisa digeser ke samping.
 */
export default function ExamTimeline({ items, now }) {
  if (!items.length) return null
  return (
    <section
      aria-labelledby="linimasa-ujian"
      className="rounded-3xl border border-sas-line bg-white p-5 sm:p-6"
    >
      <h2 id="linimasa-ujian" className="text-lg font-bold text-sas-ink">
        Linimasa ujian
      </h2>
      <div className="-mx-2 mt-4 overflow-x-auto px-2 pb-2">
        <ol className="relative flex min-w-max gap-2 sm:min-w-0">
          {/* garis penyambung di belakang lingkaran */}
          <span aria-hidden="true" className="absolute top-6 right-12 left-12 h-0.5 bg-sas-line" />
          {items.map((a) => {
            const start = openTime(a) ?? new Date(a.due_at).getTime()
            const color = subjectColor(a)
            const past = now > new Date(a.due_at).getTime()
            const active = isHighlighted(a, now)
            const circle = active
              ? `${color.bg} ${color.border} text-white shadow-md`
              : past
                ? 'border-slate-300 bg-slate-100 text-slate-500'
                : `${color.border} ${color.text} bg-white`
            return (
              <li
                key={a.id}
                className="relative flex w-32 flex-1 flex-col items-center text-center sm:w-auto"
              >
                <span
                  className={`relative flex size-12 items-center justify-center rounded-full border-2 text-base font-extrabold ${circle}`}
                >
                  {dateBox(start).date}
                </span>
                <span
                  className={`mt-2 line-clamp-2 text-sm font-bold ${past && !active ? 'text-sas-muted' : 'text-sas-ink'}`}
                >
                  {a.subject_name}
                </span>
                <span className="mt-0.5 text-xs text-sas-muted">{weekdayClock(start)}</span>
              </li>
            )
          })}
        </ol>
      </div>
    </section>
  )
}
