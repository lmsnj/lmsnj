/** Kartu putih Beranda Interaktif: judul + ikon, `action` di kanan judul (tautan / saringan). */
export default function LiveCard({ title, icon: Icon, action, className = '', children }) {
  return (
    <section
      className={`flex min-w-0 flex-col rounded-2xl bg-white p-4 shadow-sm ring-1 ring-slate-200 sm:p-5 ${className}`}
    >
      <div className="mb-4 flex flex-wrap items-center justify-between gap-x-3 gap-y-2">
        <h2 className="flex items-center gap-2 text-lg font-bold text-slate-900">
          <Icon className="size-5 text-brand-600" aria-hidden="true" />
          {title}
        </h2>
        {action}
      </div>
      {children}
    </section>
  )
}

/** Tombol saringan berbentuk pil. `options`: [{ id, label, count }]. */
export function Chips({ label, options, value, onChange }) {
  return (
    <div role="group" aria-label={label} className="flex max-w-full gap-1.5 overflow-x-auto py-0.5">
      {options.map((option) => (
        <button
          key={option.id}
          type="button"
          aria-pressed={value === option.id}
          onClick={() => onChange(option.id)}
          className={`shrink-0 rounded-full px-3 py-1.5 text-xs font-semibold transition focus-visible:outline-2 focus-visible:outline-brand-600 ${
            value === option.id
              ? 'bg-brand-600 text-white'
              : 'bg-slate-100 text-slate-600 hover:bg-slate-200'
          }`}
        >
          {option.label}
          {option.count != null && <span className="ml-1 tabular-nums">{option.count}</span>}
        </button>
      ))}
    </div>
  )
}

/** Isi kosong yang tetap memberi tahu langkah berikutnya. */
export function LiveEmpty({ icon: Icon, children }) {
  return (
    <div className="flex flex-1 flex-col items-center justify-center rounded-xl bg-slate-50 px-4 py-8 text-center text-sm text-slate-600">
      <Icon className="mb-2 size-8 text-slate-400" aria-hidden="true" />
      {children}
    </div>
  )
}
