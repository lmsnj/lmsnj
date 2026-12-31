import { CalendarPlus, CircleCheckBig, FileQuestion, Send, TriangleAlert } from 'lucide-react'
import { STATUS_TESTS } from '../../utils/examSchedule'

const STEPS = [
  { id: 'unscheduled', label: 'Terbuka tanpa jadwal', info: 'Siswa bisa mengerjakan sekarang', icon: TriangleAlert, tone: 'bg-red-600' },
  { id: 'noSchedule', label: 'Belum dijadwalkan', info: 'Pilih hari dan jamnya', icon: CalendarPlus, tone: 'bg-amber-600' },
  { id: 'noQuestions', label: 'Belum ada soal', info: 'Ingatkan guru mapelnya', icon: FileQuestion, tone: 'bg-violet-600' },
  { id: 'toPublish', label: 'Siap diterbitkan', info: 'Terjadwal dan ada soalnya', icon: Send, tone: 'bg-sky-700' },
] // prettier-ignore

/** Yang masih perlu dikerjakan panitia; menekan satu kotak membuka daftarnya. Kosong = kotak hilang. */
export default function NextSteps({ list, active, onPick }) {
  const steps = STEPS.map((s) => ({ ...s, count: list.filter(STATUS_TESTS[s.id]).length })).filter(
    (s) => s.count,
  )
  if (!steps.length) {
    return (
      <p className="flex items-center gap-2 rounded-2xl bg-ok-50 p-4 font-semibold text-ok-800 ring-1 ring-ok-100">
        <CircleCheckBig className="size-6 shrink-0" aria-hidden="true" />
        Semua beres: setiap ujian sudah dijadwalkan, bersoal, dan terbit.
      </p>
    )
  }
  return (
    <section aria-label="Yang perlu dikerjakan" className="grid grid-cols-2 gap-3 xl:grid-cols-4">
      {steps.map(({ id, label, info, icon: Icon, tone, count }) => (
        <button
          key={id}
          type="button"
          aria-pressed={active === id}
          onClick={() => onPick(id)}
          className={`flex flex-col items-start gap-2 rounded-2xl bg-white p-3.5 sm:flex-row sm:items-center sm:gap-3 text-left shadow-sm transition hover:-translate-y-0.5 hover:shadow-md focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brand-600 motion-reduce:hover:translate-y-0 ${
            active === id ? 'ring-2 ring-brand-600' : 'ring-1 ring-slate-200'
          }`}
        >
          <span
            className={`flex size-11 shrink-0 items-center justify-center rounded-xl text-white ${tone}`}
          >
            <Icon className="size-6" aria-hidden="true" />
          </span>
          <span className="min-w-0">
            <span className="block text-2xl leading-none font-extrabold text-slate-900">
              {count}
            </span>
            <span className="block text-sm font-bold text-slate-900">{label}</span>
            <span className="block text-xs text-slate-600">{info}</span>
          </span>
        </button>
      ))}
    </section>
  )
}
