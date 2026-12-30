import { SoonBadge } from '../Dropdown'

/**
 * Daftar centang fitur sekolah (Super Admin). `value` = kode fitur yang menyala.
 * Fitur yang belum selesai dibuat (`available: false`) tampil nonaktif berlabel "Segera".
 */
export default function FeatureChecklist({ features, value, onChange }) {
  const usable = features.filter((feature) => feature.available).map((feature) => feature.code)
  const allOn = usable.every((code) => value.includes(code))
  const toggle = (code) =>
    onChange(value.includes(code) ? value.filter((item) => item !== code) : [...value, code])

  return (
    <div className="space-y-2">
      <button
        type="button"
        onClick={() => onChange(allOn ? [] : usable)}
        className="text-sm font-semibold text-brand-700 hover:underline"
      >
        {allOn ? 'Matikan semua' : 'Nyalakan semua'}
      </button>
      {features.map((feature) => (
        <label
          key={feature.code}
          className={`flex items-start gap-3 rounded-lg bg-white p-3 ring-1 ring-slate-200 ${
            feature.available ? 'cursor-pointer hover:ring-brand-600' : 'opacity-60'
          }`}
        >
          <input
            type="checkbox"
            checked={feature.available && value.includes(feature.code)}
            disabled={!feature.available}
            onChange={() => toggle(feature.code)}
            className="mt-0.5 size-4 rounded border-slate-300 text-brand-600 focus:ring-brand-600"
          />
          <span className="min-w-0 flex-1 text-sm">
            <span className="flex flex-wrap items-center gap-2 font-medium text-slate-900">
              {feature.label}
              {!feature.available && <SoonBadge />}
            </span>
            <span className="block text-xs text-slate-500">{feature.help}</span>
          </span>
        </label>
      ))}
    </div>
  )
}
