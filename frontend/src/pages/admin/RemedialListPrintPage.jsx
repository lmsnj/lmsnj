import { ArrowLeft, Printer } from 'lucide-react'
import { useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { assessmentsApi } from '../../api/assessments'
import { letterheadApi } from '../../api/monitoring'
import Alert from '../../components/Alert'
import Button from '../../components/Button'
import LetterheadHeader from '../../components/monitoring/LetterheadHeader'
import Spinner from '../../components/Spinner'
import useAuth from '../../hooks/useAuth'
import useFetch from '../../hooks/useFetch'
import { isAdminRole } from '../../utils/constants'
import { remedialByClass, remedialScheduleText } from '../../utils/examRecap'
import { formatPercent } from '../../utils/assessments'

const load = async ({ q, year }) => {
  const [recap, letterhead] = await Promise.all([
    assessmentsApi.remedialList({ q, ...(year ? { year } : {}) }),
    letterheadApi.get(),
  ])
  return { recap, head: letterhead.preview }
}

const cell = 'border border-slate-500 px-2 py-1.5 align-top'
const sheetClass =
  'mx-auto mb-4 w-full max-w-[190mm] bg-white p-6 text-sm text-slate-900 shadow-md print:mb-0 print:max-w-none print:p-0 print:shadow-none'

const DEFAULT_NOTE =
  'Remedial dikerjakan di aplikasi LMS (menu Sumatif Akhir Semester) pada jadwal di atas, memakai akun masing-masing. ' +
  'Siswa yang namanya tercantum wajib mengikuti remedial untuk semua mapel yang tertulis.'

/**
 * Lembar Daftar Siswa Remedial untuk ditempel di lab (panitia ujian): satu lembar per kelas berisi
 * siswa di bawah KKM yang masih punya kesempatan remedial dan mapel-mapelnya. ?q= kata judul (mis. SAS),
 * ?year= tahun ajaran, ?grades=X,XI tingkat yang dicetak.
 */
export default function RemedialListPrintPage() {
  const [searchParams] = useSearchParams()
  const q = searchParams.get('q') ?? ''
  const grades = searchParams.get('grades')?.split(',').filter(Boolean) ?? []
  const { user } = useAuth()
  const { data, error } = useFetch(load, { q, year: searchParams.get('year') ?? '' })
  const [perPage, setPerPage] = useState(true)
  const [showScores, setShowScores] = useState(false)
  const [note, setNote] = useState(DEFAULT_NOTE)

  const groups = data ? remedialByClass(data.recap.rows, grades) : []
  const schedule = remedialScheduleText(data?.recap.schedule)
  const title = `Daftar Siswa Remedial${q ? ` ${q.toUpperCase()}` : ''}`
  const back = `${isAdminRole(user.role) ? '/admin' : '/guru'}/rekap-peserta-ujian`
  const total = groups.reduce((sum, g) => sum + g.students.length, 0)

  const sheet = (group) => (
    <section key={group.classroom.id} className="break-inside-avoid">
      <h3 className="mb-1 text-base font-bold">Kelas {group.classroom.name}</h3>
      <table className="w-full border-collapse text-xs">
        <thead>
          <tr className="bg-slate-100">
            <th className={`${cell} w-8 text-left`}>No</th>
            <th className={`${cell} text-left`}>Nama Siswa</th>
            <th className={`${cell} w-28 text-left`}>NIS</th>
            <th className={`${cell} text-left`}>Mapel yang Wajib Remedial</th>
          </tr>
        </thead>
        <tbody>
          {group.students.map((row, index) => (
            <tr key={row.student.id} className="break-inside-avoid">
              <td className={cell}>{index + 1}</td>
              <td className={`${cell} font-semibold`}>{row.student.full_name}</td>
              <td className={cell}>{row.student.nis || '-'}</td>
              <td className={cell}>
                {row.items
                  .map((item) =>
                    showScores ? `${item.subject} (${formatPercent(item.score)})` : item.subject,
                  )
                  .join(', ')}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </section>
  )

  const header = (
    <>
      <LetterheadHeader head={data?.head} />
      <h2 className="mt-4 text-center text-base font-bold uppercase">{title}</h2>
      <p className="text-center text-xs">
        {data?.recap.academic_year && `Tahun Ajaran ${data.recap.academic_year}`}
      </p>
      {schedule && (
        <p className="mx-auto mt-2 mb-3 w-fit rounded border border-slate-500 px-3 py-1.5 text-center text-sm font-semibold">
          Jadwal remedial: {schedule}
        </p>
      )}
    </>
  )

  const footer = <p className="mt-3 text-xs whitespace-pre-line">{note}</p>

  return (
    <div className="min-h-screen bg-slate-200 print:bg-white">
      <title>{title}</title>
      <div className="sticky top-0 z-10 flex flex-wrap items-center justify-between gap-3 bg-white px-4 py-3 shadow-sm print:hidden">
        <div className="flex items-center gap-3">
          <Link
            to={back}
            className="inline-flex size-9 items-center justify-center rounded-full text-slate-700 ring-1 ring-slate-200 hover:bg-slate-100"
            aria-label="Kembali"
          >
            <ArrowLeft className="size-4" aria-hidden="true" />
          </Link>
          <div>
            <h1 className="font-semibold text-slate-900">Cetak {title}</h1>
            <p className="text-xs text-slate-500">
              {data
                ? `${total} siswa di ${groups.length} kelas${grades.length ? ` (tingkat ${grades.join(', ')})` : ''}.`
                : 'Memuat data...'}
            </p>
          </div>
        </div>
        <div className="flex flex-wrap items-center gap-4 text-sm">
          <label className="flex items-center gap-2">
            <input
              type="checkbox"
              checked={perPage}
              onChange={(e) => setPerPage(e.target.checked)}
            />
            Satu kelas per halaman
          </label>
          <label className="flex items-center gap-2">
            <input
              type="checkbox"
              checked={showScores}
              onChange={(e) => setShowScores(e.target.checked)}
            />
            Tampilkan nilai
          </label>
          <Button onClick={() => window.print()} disabled={!data || !groups.length}>
            <Printer className="size-4" aria-hidden="true" /> Cetak / Simpan PDF
          </Button>
        </div>
      </div>

      <div className="p-4 print:p-0">
        {error && (
          <div className="mx-auto max-w-3xl">
            <Alert type="error">{error}</Alert>
          </div>
        )}
        {!data && !error && (
          <div className="py-16 text-center text-brand-600">
            <Spinner className="size-8" />
          </div>
        )}
        {data && (
          <div className="mx-auto mb-4 max-w-[190mm] print:hidden">
            <label className="block text-xs font-medium text-slate-700">
              Catatan di bawah daftar (bisa diubah sebelum dicetak)
              <textarea
                value={note}
                onChange={(e) => setNote(e.target.value)}
                rows={3}
                className="mt-1 w-full rounded-lg border-slate-300 text-base sm:text-sm"
              />
            </label>
          </div>
        )}
        {data && !groups.length && (
          <div className="mx-auto max-w-3xl">
            <Alert type="info">
              Tidak ada siswa yang wajib remedial
              {q ? ` untuk asesmen berjudul "${q}"` : ''}. Siswa tercantum jika nilainya di bawah
              KKM dan masih punya kesempatan remedial.
            </Alert>
          </div>
        )}
        {data &&
          groups.length > 0 &&
          (perPage ? (
            groups.map((group) => (
              <article
                key={group.classroom.id}
                className={`${sheetClass} print:break-after-page print:last:break-after-auto`}
              >
                {header}
                {sheet(group)}
                {footer}
              </article>
            ))
          ) : (
            <article className={sheetClass}>
              {header}
              <div className="space-y-4">{groups.map(sheet)}</div>
              {footer}
            </article>
          ))}
      </div>
    </div>
  )
}
