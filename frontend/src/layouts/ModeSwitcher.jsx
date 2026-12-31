import { ShieldCheck, Presentation } from 'lucide-react'
import { useNavigate } from 'react-router-dom'
import useAuth from '../hooks/useAuth'
import { ROLE_HOME, ROLES } from '../utils/constants'

const MODES = [
  { id: null, label: 'Guru', icon: Presentation, home: ROLE_HOME[ROLES.TEACHER] },
  { id: 'admin', label: 'Admin', icon: ShieldCheck, home: ROLE_HOME[ROLES.ADMIN] },
]

// Tombol Guru | Admin di bar atas: hanya untuk guru yang diberi Hak Akses oleh Super Admin.
export default function ModeSwitcher() {
  const { user, selectMode } = useAuth()
  const navigate = useNavigate()
  if (!user.can_switch) return null

  const choose = (mode) => {
    selectMode(mode.id)
    navigate(mode.home)
  }

  return (
    <div
      role="group"
      aria-label="Mode akun"
      className="flex rounded-lg bg-slate-100 p-1 ringan:bg-white/15"
    >
      {MODES.map((mode) => {
        const active = user.acting === (mode.id === 'admin')
        const Icon = mode.icon
        return (
          <button
            key={mode.label}
            type="button"
            aria-pressed={active}
            aria-label={`Mode ${mode.label}`}
            title={`Mode ${mode.label}`}
            onClick={() => !active && choose(mode)}
            className={`flex items-center gap-1.5 rounded-md px-2.5 py-1.5 text-sm font-semibold transition focus-visible:outline-2 focus-visible:outline-brand-600 ${
              active
                ? 'bg-white text-brand-700 shadow-sm'
                : 'text-slate-600 hover:text-slate-900 ringan:text-white ringan:hover:bg-white/15 ringan:hover:text-white'
            }`}
          >
            <Icon className="size-4" aria-hidden="true" />
            <span className="hidden sm:inline">{mode.label}</span>
          </button>
        )
      })}
    </div>
  )
}
