import { ChevronRight, CircleCheck, Rocket } from 'lucide-react'
import { Link } from 'react-router-dom'
import LiveCard from './LiveCard'

/** Panduan menyiapkan sekolah baru (admin). `steps` dari utils/liveHome.js::setupSteps. */
export default function SetupGuide({ steps }) {
  const done = steps.filter((step) => step.done).length
  const nextId = steps.find((step) => !step.done)?.id
  return (
    <LiveCard
      title="Siapkan sekolah"
      icon={Rocket}
      action={
        <span className="text-sm font-semibold text-slate-600 tabular-nums">
          {done} dari {steps.length} langkah
        </span>
      }
    >
      <ol className="grid gap-2 sm:grid-cols-2 xl:grid-cols-3">
        {steps.map((step, index) => (
          <li key={step.id}>
            <Link
              to={step.to}
              className={`group flex h-full items-center gap-3 rounded-xl p-3 ring-1 transition hover:shadow-md focus-visible:outline-2 focus-visible:outline-brand-600 ${
                step.id === nextId ? 'bg-brand-50 ring-2 ring-brand-500' : 'ring-slate-200'
              }`}
            >
              {step.done ? (
                <CircleCheck className="size-8 shrink-0 text-ok-600" aria-label="Selesai" />
              ) : (
                <span
                  className={`flex size-8 shrink-0 items-center justify-center rounded-full text-sm font-bold ${
                    step.id === nextId ? 'bg-brand-600 text-white' : 'bg-slate-200 text-slate-700'
                  }`}
                >
                  {index + 1}
                </span>
              )}
              <span
                className={`flex-1 text-sm font-semibold ${step.done ? 'text-slate-500' : 'text-slate-900'}`}
              >
                {step.label}
              </span>
              <ChevronRight
                className="size-5 text-slate-400 transition motion-safe:group-hover:translate-x-0.5"
                aria-hidden="true"
              />
            </Link>
          </li>
        ))}
      </ol>
    </LiveCard>
  )
}
