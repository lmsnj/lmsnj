import { ChevronRight } from 'lucide-react'
import { useContext, useState } from 'react'
import { Link } from 'react-router-dom'
import { SettingsContext } from '../../context/settings-context'
import { MENU_COLORS } from '../../utils/menuColors'

/**
 * "Mau ke mana?" di Beranda: satu kotak per kelompok menu; kotak yang dipilih menampilkan isinya di bawah.
 * Isinya dari menu yang sama dengan sidebar (layouts/navigation.js), jadi tidak perlu diatur dua kali.
 */
export default function MenuExplorer() {
  const groups = useContext(SettingsContext)?.nav?.groups ?? []
  const [selected, setSelected] = useState(null)
  if (!groups.length) return null
  const active = groups.find((group) => group.id === selected) ?? groups[0]
  const color = MENU_COLORS[active.color]

  return (
    <section
      aria-labelledby="mau-ke-mana"
      className="rounded-2xl bg-white p-4 shadow-sm ring-1 ring-slate-200 sm:p-5"
    >
      <h2 id="mau-ke-mana" className="text-lg font-bold text-slate-900">
        Mau ke mana?
      </h2>
      <p className="text-sm text-slate-500">Pilih bagian, lalu pilih halamannya.</p>

      <div className="@container mt-4">
        <div className="grid grid-cols-3 gap-2 @xl:grid-cols-[repeat(auto-fit,minmax(6.5rem,1fr))] sm:gap-3">
          {groups.map((group) => {
            const Icon = group.icon
            const tone = MENU_COLORS[group.color]
            const isActive = group.id === active.id
            return (
              <button
                key={group.id}
                type="button"
                aria-pressed={isActive}
                onClick={() => setSelected(group.id)}
                className={`group flex flex-col items-center gap-2 rounded-xl p-3 text-center text-xs font-semibold transition focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brand-600 sm:text-sm ${
                  isActive
                    ? `ring-2 ${tone.soft} ${tone.text} ${tone.ring}`
                    : 'text-slate-600 hover:bg-slate-50'
                }`}
              >
                <span
                  className={`flex size-12 items-center justify-center rounded-2xl text-white shadow-sm transition motion-safe:group-hover:-translate-y-0.5 motion-safe:group-hover:rotate-[-6deg] ${tone.tile}`}
                >
                  <Icon className="size-6" aria-hidden="true" />
                </span>
                <span className="leading-tight">{group.label}</span>
              </button>
            )
          })}
        </div>

        <ul
          key={active.id}
          aria-label={active.label}
          className={`mt-4 grid gap-2 rounded-xl p-2 motion-safe:animate-menu-in @xl:grid-cols-2 @4xl:grid-cols-3 ${color.soft}`}
        >
          {active.items
            .filter((item) => item.to)
            .map((item) => {
              const Icon = item.icon
              return (
                <li key={item.label}>
                  <Link
                    to={item.to}
                    className="group flex h-full items-center gap-3 rounded-lg bg-white p-3 shadow-sm transition hover:shadow-md focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brand-600"
                  >
                    <span
                      className={`flex size-10 shrink-0 items-center justify-center rounded-lg ${color.soft} ${color.text}`}
                    >
                      <Icon className="size-5" aria-hidden="true" />
                    </span>
                    <span className="min-w-0 flex-1">
                      <span className="block text-sm font-bold text-slate-900">{item.label}</span>
                      <span className="block text-xs text-slate-500">{item.info}</span>
                    </span>
                    <ChevronRight
                      className="size-4 shrink-0 text-slate-400 transition motion-safe:group-hover:translate-x-0.5"
                      aria-hidden="true"
                    />
                  </Link>
                </li>
              )
            })}
        </ul>
      </div>
    </section>
  )
}
