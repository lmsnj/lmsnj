import { Check } from 'lucide-react'
import { THEMES } from '../utils/theme'

// Pilihan warna tema sekolah. Tiap contoh memakai paletnya sendiri lewat data-theme.
export default function ThemePicker({ value, onChange, error }) {
  return (
    <fieldset>
      <legend className="mb-1 text-sm font-medium text-slate-700">Warna tema</legend>
      <div className="grid grid-cols-2 gap-2 sm:grid-cols-3">
        {THEMES.map((theme) => (
          <label
            key={theme.value}
            data-theme={theme.value}
            className="flex min-h-11 cursor-pointer items-center gap-2 rounded-lg bg-white px-3 py-2 text-sm text-slate-700 ring-1 ring-slate-200 hover:bg-slate-50 has-checked:bg-brand-50 has-checked:font-semibold has-checked:ring-2 has-checked:ring-brand-600 has-focus-visible:ring-4 has-focus-visible:ring-brand-300"
          >
            <input
              type="radio"
              name="theme_color"
              value={theme.value}
              checked={value === theme.value}
              onChange={() => onChange(theme.value)}
              className="sr-only"
            />
            <span className="flex size-6 shrink-0 items-center justify-center rounded-full border-2 border-accent bg-brand-600 text-white">
              {value === theme.value && <Check className="size-4" aria-hidden="true" />}
            </span>
            {theme.label}
          </label>
        ))}
      </div>
      {error ? (
        <p className="mt-1 text-xs text-red-600">{error}</p>
      ) : (
        <p className="mt-1 text-xs text-slate-500">
          Dipakai di menu, tombol, dan halaman sekolah ini untuk semua penggunanya.
        </p>
      )}
    </fieldset>
  )
}
