import { BookOpen, Download } from 'lucide-react'
import { Link } from 'react-router-dom'
import PageHeader from '../../../components/PageHeader'
import useAuth from '../../../hooks/useAuth'
import BookCover from './BookCover'
import { guidesFor } from './guides'

const LINK =
  'inline-flex items-center justify-center gap-2 rounded-lg px-4 py-2 text-sm font-semibold focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brand-600'

// Menu Panduan: rak buku digital sesuai peran.
export default function GuidePage() {
  const { user } = useAuth()
  return (
    <>
      <PageHeader title="Panduan" description="Buku digital cara memakai LMS, bergambar." />
      <div className="grid gap-5 xl:grid-cols-2">
        {guidesFor(user.role).map((guide) => (
          <section
            key={guide.id}
            className="flex gap-5 rounded-xl bg-white p-5 shadow-sm ring-1 ring-slate-200 sm:gap-7 sm:p-7"
          >
            <Link
              to={`/buku-panduan/${guide.id}`}
              aria-label={`Buka ${guide.title}`}
              className="group w-28 shrink-0 self-start [perspective:900px] sm:w-44"
            >
              <span className="block aspect-[1/1.4] origin-left overflow-hidden rounded-r-lg rounded-l-sm shadow-xl transition duration-500 motion-safe:group-hover:[transform:rotateY(-18deg)]">
                <BookCover title={guide.title} />
              </span>
            </Link>
            <div className="flex min-w-0 flex-col">
              <h2 className="text-lg font-bold text-slate-900">{guide.title}</h2>
              <p className="mt-1 flex-1 text-sm text-slate-600">{guide.description}</p>
              <div className="mt-5 flex flex-wrap gap-2">
                <Link
                  to={`/buku-panduan/${guide.id}`}
                  className={`${LINK} bg-brand-600 text-white hover:bg-brand-700`}
                >
                  <BookOpen className="size-4" aria-hidden="true" /> Baca Buku
                </Link>
                <a
                  href={guide.pdf}
                  download={`${guide.title}.pdf`}
                  className={`${LINK} bg-white text-slate-700 ring-1 ring-slate-300 hover:bg-slate-50`}
                >
                  <Download className="size-4" aria-hidden="true" /> Unduh PDF
                </a>
              </div>
            </div>
          </section>
        ))}
      </div>
    </>
  )
}
