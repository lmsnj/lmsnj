const TONES = {
  green: 'bg-brand-600 text-white ring-brand-600',
  red: 'bg-red-600 text-white ring-red-600',
  amber: 'bg-amber-400 text-slate-900 ring-amber-400',
  gray: 'bg-slate-600 text-white ring-slate-600',
}

// Keputusan sekali klik (mis. Naik / Tidak Naik). Klik pilihan yang aktif = kembali belum diputuskan.
export default function ChoiceButtons({ label, value, options, disabled, onChange }) {
  return (
    <div role="group" aria-label={label} className="inline-flex gap-1">
      {options.map((o) => {
        const active = value === o.value
        return (
          <button
            key={o.value}
            type="button"
            aria-pressed={active}
            disabled={disabled}
            onClick={() => onChange(active ? '' : o.value)}
            className={`rounded-lg px-3 py-1.5 text-sm font-semibold whitespace-nowrap ring-1 transition ring-inset focus-visible:outline-2 focus-visible:outline-offset-1 focus-visible:outline-brand-600 disabled:cursor-not-allowed disabled:opacity-60 ${
              active
                ? TONES[o.color]
                : 'bg-white text-slate-600 ring-slate-300 enabled:hover:bg-slate-50'
            }`}
          >
            {o.label}
          </button>
        )
      })}
    </div>
  )
}
