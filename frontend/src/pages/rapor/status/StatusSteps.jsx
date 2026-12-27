import { Check } from 'lucide-react'

const STEPS = ['Diisi', 'Diajukan', 'Divalidasi & dikunci', 'Dirilis ke siswa']

// Posisi rapor rombel dalam alur kerja: langkah yang sudah lewat dicentang, langkah sekarang ditebalkan.
export default function StatusSteps({ state, released }) {
  const current = released ? 4 : { draft: 0, submitted: 1, final: 3 }[state]
  return (
    <ol className="mt-4 grid grid-cols-2 gap-2 sm:grid-cols-4">
      {STEPS.map((label, index) => {
        const done = index < current
        const now = index === current
        return (
          <li
            key={label}
            aria-current={now ? 'step' : undefined}
            className={`flex items-center gap-2 rounded-lg px-3 py-2 text-sm ring-1 ${
              done
                ? 'bg-brand-50 text-brand-800 ring-brand-200'
                : now
                  ? 'bg-white font-semibold text-slate-900 ring-2 ring-brand-600'
                  : 'bg-white text-slate-500 ring-slate-200'
            }`}
          >
            <span
              className={`flex size-5 shrink-0 items-center justify-center rounded-full text-xs font-bold ${
                done ? 'bg-brand-600 text-white' : 'bg-slate-200 text-slate-700'
              }`}
            >
              {done ? <Check className="size-3.5" aria-label="Selesai" /> : index + 1}
            </span>
            {label}
          </li>
        )
      })}
    </ol>
  )
}
