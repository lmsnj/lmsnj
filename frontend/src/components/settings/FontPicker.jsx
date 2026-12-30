import { CircleCheck } from 'lucide-react'
import { useEffect, useId } from 'react'
import { FONTS } from '../../utils/fonts'
import { loadFont } from '../../utils/loadFont'

/** Pilihan huruf; setiap pilihan ditulis dengan hurufnya sendiri. `options`: [{ value, label }]. */
export default function FontPicker({ options, value, onChange, disabled }) {
  const name = useId()
  useEffect(() => Object.keys(FONTS).forEach(loadFont), [])
  return (
    <fieldset disabled={disabled} className="@container min-w-0">
      <legend className="sr-only">Huruf tampilan</legend>
      <div className="grid gap-2 @md:grid-cols-2 @3xl:grid-cols-3">
        {options.map((option) => {
          const font = FONTS[option.value]
          const active = option.value === value
          return (
            <label
              key={option.value}
              style={font?.stack ? { fontFamily: font.stack } : undefined}
              className={`relative min-w-0 cursor-pointer rounded-xl p-3 ring-1 transition focus-within:outline-2 focus-within:outline-brand-600 ${
                active
                  ? 'bg-brand-50 ring-2 ring-brand-600'
                  : 'bg-white ring-slate-200 hover:bg-slate-50'
              }`}
            >
              <input
                type="radio"
                name={name}
                value={option.value}
                checked={active}
                onChange={() => onChange(option.value)}
                className="sr-only"
              />
              <span className="block pr-6 text-lg font-semibold text-slate-900">
                {option.label}
              </span>
              <span className="block text-sm text-slate-700">Nilai siswa kelas XI: 87,5</span>
              <span className="block text-xs text-slate-500">{font?.note}</span>
              {active && (
                <CircleCheck
                  className="absolute top-3 right-3 size-5 text-brand-600"
                  aria-hidden="true"
                />
              )}
            </label>
          )
        })}
      </div>
    </fieldset>
  )
}
