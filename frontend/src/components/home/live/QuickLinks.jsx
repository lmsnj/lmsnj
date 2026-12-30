import { Link } from 'react-router-dom'
import { MENU_COLORS } from '../../../utils/menuColors'

/** Deretan pintasan berikon. `links`: [{ label, icon, to, color, info }] (color = MENU_COLORS). */
export default function QuickLinks({ links }) {
  return (
    <nav aria-label="Pintasan">
      <ul className="grid grid-cols-4 gap-2 sm:gap-3 lg:grid-cols-8">
        {links.map(({ label, icon: Icon, to, color, info }) => (
          <li key={to}>
            <Link
              to={to}
              title={info}
              className="group flex h-full flex-col items-center gap-2 rounded-2xl bg-white px-1.5 py-3 text-center shadow-sm ring-1 ring-slate-200 transition hover:shadow-md focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brand-600 motion-safe:hover:-translate-y-0.5"
            >
              <span
                className={`flex size-11 items-center justify-center rounded-xl text-white transition motion-safe:group-hover:rotate-[-6deg] ${MENU_COLORS[color].tile}`}
              >
                <Icon className="size-5" aria-hidden="true" />
              </span>
              <span className="text-xs leading-tight font-semibold text-slate-700">{label}</span>
            </Link>
          </li>
        ))}
      </ul>
    </nav>
  )
}
