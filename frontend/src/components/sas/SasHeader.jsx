import { ChevronRight } from 'lucide-react'
import { Link } from 'react-router-dom'
import useAuth from '../../hooks/useAuth'
import { initials } from '../../utils/sasSchedule'

/** Header halaman SAS siswa: remah roti, judul, dan kartu profil (nama + kelas). */
export default function SasHeader({ title }) {
  const { user } = useAuth()
  return (
    <header className="flex flex-wrap items-end justify-between gap-4">
      <div className="min-w-0">
        <nav aria-label="Remah roti" className="text-sm text-sas-muted">
          <ol className="flex items-center gap-1">
            <li>
              <Link to="/siswa" className="hover:text-sas-ink hover:underline">
                Beranda
              </Link>
            </li>
            <li aria-hidden="true">
              <ChevronRight className="size-3.5" />
            </li>
            <li aria-current="page" className="font-medium text-sas-ink">
              Asesmen
            </li>
          </ol>
        </nav>
        <h1 className="mt-1 text-2xl font-extrabold tracking-tight text-sas-ink sm:text-3xl">
          {title}
        </h1>
      </div>
      {user && (
        <div className="flex items-center gap-3 rounded-2xl border border-sas-line bg-white py-2 pr-4 pl-2">
          <span
            aria-hidden="true"
            className="flex size-10 items-center justify-center rounded-xl bg-sas-forest text-sm font-bold text-white"
          >
            {initials(user.full_name)}
          </span>
          <span className="min-w-0 leading-tight">
            <span className="block truncate text-sm font-bold text-sas-ink">{user.full_name}</span>
            <span className="block text-xs text-sas-muted">
              Siswa{user.classroom_name ? ` · ${user.classroom_name}` : ''}
            </span>
          </span>
        </div>
      )}
    </header>
  )
}
