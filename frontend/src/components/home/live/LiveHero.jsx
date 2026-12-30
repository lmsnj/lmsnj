import { ArrowRight } from 'lucide-react'
import { Link } from 'react-router-dom'
import useAuth from '../../../hooks/useAuth'
import { firstName, longDate, timeGreeting } from '../../../utils/greeting'

/**
 * Panel atas Beranda Interaktif: sapaan, SATU langkah yang paling perlu dikerjakan sekarang
 * (`focus` = { text, label, to }), dan `children` = kartu keadaan saat ini di sebelah kanan.
 */
export default function LiveHero({ subtitle, focus, children }) {
  const { user } = useAuth()
  return (
    <section className="relative overflow-hidden rounded-3xl bg-linear-to-br from-brand-900 via-brand-800 to-brand-700 text-white shadow-md">
      <span
        aria-hidden="true"
        className="absolute -top-28 right-1/3 size-72 rounded-full bg-brand-500/30 blur-2xl"
      />
      <span
        aria-hidden="true"
        className="absolute -right-20 -bottom-32 size-80 rounded-full bg-brand-400/40 blur-3xl"
      />
      <div className="relative grid grid-cols-1 gap-6 p-5 sm:p-7 lg:grid-cols-[minmax(0,1fr)_minmax(0,24rem)] lg:items-center">
        <div className="min-w-0">
          <p className="text-sm text-brand-100">{longDate()}</p>
          <h1 className="mt-1 text-2xl font-extrabold sm:text-3xl">
            {timeGreeting()}, {firstName(user.full_name)}!
          </h1>
          {subtitle && <p className="mt-1 text-sm text-brand-100 sm:text-base">{subtitle}</p>}
          <div className="mt-5 min-h-24">
            {focus && (
              <>
                <p className="max-w-xl text-base font-medium sm:text-lg">{focus.text}</p>
                {focus.to && (
                  <Link
                    to={focus.to}
                    className="group mt-3 inline-flex items-center gap-2 rounded-xl bg-accent px-5 py-3 text-sm font-bold text-slate-950 shadow-lg transition hover:brightness-110 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-white"
                  >
                    {focus.label}
                    <ArrowRight
                      className="size-4 transition motion-safe:group-hover:translate-x-1"
                      aria-hidden="true"
                    />
                  </Link>
                )}
              </>
            )}
          </div>
        </div>
        <div className="min-h-40 min-w-0 rounded-2xl bg-white/10 p-4 ring-1 ring-white/20 backdrop-blur-sm sm:p-5">
          {children}
        </div>
      </div>
    </section>
  )
}
