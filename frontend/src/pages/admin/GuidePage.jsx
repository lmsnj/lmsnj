import { BookOpenCheck, Download, ShieldCheck } from 'lucide-react'
import PageHeader from '../../components/PageHeader'
import useAuth from '../../hooks/useAuth'
import { ROLES } from '../../utils/constants'

// PDF dibuat dari docs/panduan/*.md lewat docs/panduan/buat-pdf.mjs. Naikkan VERSION setiap kali PDF
// dibuat ulang agar browser tidak menampilkan salinan lama.
const VERSION = '2026-12-31'
const GUIDES = [
  {
    file: 'panduan-super-admin.pdf',
    title: 'Panduan Super Admin',
    description:
      'Menambah sekolah, menyalakan fitur, mengatur tampilan, menyerahkan LMS ke sekolah, dan membantu pengguna.',
    icon: ShieldCheck,
    roles: [ROLES.FOUNDATION],
  },
  {
    file: 'panduan-admin-sekolah.pdf',
    title: 'Panduan Admin Sekolah',
    description:
      'Dari masuk pertama kali, mengisi guru, kelas, siswa, dan jadwal, sampai ujian, rapor, dan tahun ajaran baru.',
    icon: BookOpenCheck,
    roles: [ROLES.FOUNDATION, ROLES.ADMIN],
  },
]
const LINK =
  'inline-flex items-center justify-center gap-2 rounded-lg px-4 py-2 text-sm font-semibold focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brand-600'

// Menu Panduan: cara memakai LMS, sesuai peran.
export default function GuidePage() {
  const { user } = useAuth()
  return (
    <>
      <PageHeader title="Panduan" description="Cara memakai LMS, langkah demi langkah bergambar." />
      <div className="grid gap-4 md:grid-cols-2">
        {GUIDES.filter((guide) => guide.roles.includes(user.role)).map((guide) => {
          const url = `/panduan/${guide.file}?v=${VERSION}`
          return (
            <section
              key={guide.file}
              className="flex flex-col rounded-xl bg-white p-5 shadow-sm ring-1 ring-slate-200"
            >
              <div className="flex flex-1 gap-4">
                <span className="flex size-12 shrink-0 items-center justify-center rounded-xl bg-brand-50 text-brand-700">
                  <guide.icon className="size-6" aria-hidden="true" />
                </span>
                <div>
                  <h2 className="font-semibold text-slate-900">{guide.title}</h2>
                  <p className="mt-1 text-sm text-slate-600">{guide.description}</p>
                </div>
              </div>
              <div className="mt-5 flex flex-wrap gap-2">
                <a
                  href={url}
                  target="_blank"
                  rel="noreferrer"
                  className={`${LINK} bg-brand-600 text-white hover:bg-brand-700`}
                >
                  <BookOpenCheck className="size-4" aria-hidden="true" /> Buka Panduan
                </a>
                <a
                  href={url}
                  download={`${guide.title}.pdf`}
                  className={`${LINK} bg-white text-slate-700 ring-1 ring-slate-300 hover:bg-slate-50`}
                >
                  <Download className="size-4" aria-hidden="true" /> Unduh PDF
                </a>
              </div>
            </section>
          )
        })}
      </div>
    </>
  )
}
