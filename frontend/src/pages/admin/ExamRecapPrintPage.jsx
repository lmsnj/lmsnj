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
import {
  COLLECTION_STATUS,
  TEACHER_STATES,
  absentByStudent,
  filterCollection,
  filterParticipation,
  filterTeachers,
  groupByTeacher,
  participationTotals,
} from '../../utils/examRecap'

const load = async ({ jenis, q, year }) => {
  const params = { q, ...(year ? { year } : {}) }
  const [recap, letterhead] = await Promise.all([
    jenis === 'peserta'
      ? assessmentsApi.participation(params)
      : assessmentsApi.questionCollection(params),
    letterheadApi.get(),
  ])
  return { recap, head: letterhead.preview }
}

const now = () =>
  new Intl.DateTimeFormat('id-ID', { dateStyle: 'long', timeStyle: 'short' }).format(new Date())
const cell = 'border border-slate-400 px-1.5 py-1 align-top'

/**
 * Lembar rekap ber-kop sekolah untuk dibagikan (cetak / "Simpan sebagai PDF" lalu kirim ke grup WA).
 * ?jenis=soal|peserta, q, year, dan penyaring halaman asal (grades, subject, status, search).
 */
export default function ExamRecapPrintPage() {
  const [searchParams] = useSearchParams()
  const params = Object.fromEntries(searchParams)
  const isParticipation = params.jenis === 'peserta'
  const { user } = useAuth()
  const { data, error } = useFetch(load, {
    jenis: params.jenis,
    q: params.q ?? '',
    year: params.year ?? '',
  })
  const [signer, setSigner] = useState({ title: 'Ketua Panitia Ujian', name: '' })
  const filters = {
    search: params.search ?? '',
    grades: params.grades ? params.grades.split(',') : [],
    subject: params.subject ?? '',
    status: params.status ?? '',
  }
  const base = isAdminRole(user.role) ? '/admin' : '/guru'
  const back = `${base}/${isParticipation ? 'rekap-peserta-ujian' : 'rekap-soal'}`
  const title = `${isParticipation ? 'Rekap Peserta Ujian' : 'Rekap Pengumpulan Soal'}${
    params.q ? ` ${params.q.toUpperCase()}` : ''
  }`
  const subtitle = [
    data?.recap.academic_year && `Tahun Ajaran ${data.recap.academic_year}`,
    filters.grades.length > 0 && `Kelas ${filters.grades.join(' & ')}`,
    filters.subject,
    `per ${now()}`,
  ]
    .filter(Boolean)
    .join(' · ')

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
            <h1 className="font-semibold text-slate-900">Unduh {title}</h1>
            <p className="text-xs text-slate-500">
              Tekan Unduh PDF, pilih &ldquo;Simpan sebagai PDF&rdquo;, lalu kirim file-nya ke grup
              WhatsApp.
            </p>
          </div>
        </div>
        <Button onClick={() => window.print()} disabled={!data}>
          <Printer className="size-4" aria-hidden="true" /> Unduh PDF / Cetak
        </Button>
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
          <article className="mx-auto w-full max-w-[190mm] bg-white p-6 text-sm text-slate-900 shadow-md print:max-w-none print:p-0 print:shadow-none">
            <LetterheadHeader head={data.head} />
            <h2 className="mt-4 text-center text-base font-bold uppercase">{title}</h2>
            <p className="mb-4 text-center text-xs">{subtitle}</p>
            {isParticipation ? (
              <ParticipationSheet rows={filterParticipation(data.recap.rows, filters)} />
            ) : (
              <CollectionSheet
                teachers={filterTeachers(
                  groupByTeacher(filterCollection(data.recap.rows, filters)),
                  filters.status,
                )}
              />
            )}

            {/* Blok tanda tangan: diketik di layar, tercetak sebagai teks biasa. */}
            <div className="mt-8 ml-auto w-64 text-center text-xs break-inside-avoid">
              <input
                aria-label="Jabatan penanda tangan"
                value={signer.title}
                onChange={(e) => setSigner({ ...signer, title: e.target.value })}
                className="w-full border-0 border-b border-dashed border-slate-300 text-center text-xs print:border-0"
              />
              <div className="h-16" />
              <input
                aria-label="Nama penanda tangan"
                placeholder="Nama penanda tangan"
                value={signer.name}
                onChange={(e) => setSigner({ ...signer, name: e.target.value })}
                className="w-full border-0 border-b border-slate-900 text-center text-xs font-semibold placeholder:font-normal print:placeholder:text-transparent"
              />
            </div>
          </article>
        )}
      </div>
    </div>
  )
}

function Summary({ items }) {
  return (
    <table className="mb-4 w-full border-collapse text-xs">
      <tbody>
        {items.map(([label, value]) => (
          <tr key={label}>
            <td className={`${cell} w-1/2`}>{label}</td>
            <td className={`${cell} font-semibold`}>{value}</td>
          </tr>
        ))}
      </tbody>
    </table>
  )
}

function CollectionSheet({ teachers }) {
  const done = teachers.filter((t) => t.state === 'done').length
  return (
    <>
      <Summary
        items={[
          ['Jumlah guru', teachers.length],
          ['Sudah lengkap (semua kelas-mapel ada soal & kunci)', done],
          ['Belum lengkap', teachers.length - done],
        ]}
      />
      <table className="w-full border-collapse text-[11px]">
        <thead>
          <tr className="bg-slate-100">
            {['No', 'Nama Guru', 'Status', 'Siap', 'Kelas-mapel yang belum siap'].map((t) => (
              <th key={t} className={`${cell} text-left`}>
                {t}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {teachers.map((t, index) => (
            <tr key={t.teacher.id} className="break-inside-avoid">
              <td className={cell}>{index + 1}</td>
              <td className={cell}>{t.teacher.full_name}</td>
              <td className={`${cell} whitespace-nowrap`}>{TEACHER_STATES[t.state].label}</td>
              <td className={`${cell} whitespace-nowrap`}>
                {t.done}/{t.total}
              </td>
              <td className={cell}>
                {t.rows
                  .filter((r) => r.status !== 'ready')
                  .map(
                    (r) =>
                      `${r.subject.name} ${r.classroom.name} (${COLLECTION_STATUS[r.status].label.toLowerCase()})`,
                  )
                  .join('; ') || '-'}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </>
  )
}

function ParticipationSheet({ rows }) {
  const totals = participationTotals(rows)
  const students = absentByStudent(rows)
  const percent = totals.seats ? Math.round((totals.submitted / totals.seats) * 100) : 0
  return (
    <>
      <Summary
        items={[
          ['Jumlah asesmen', rows.length],
          ['Peserta (siswa × asesmen)', totals.seats],
          ['Sudah ikut', `${totals.submitted} (${percent}%)`],
          ['Sedang / belum dikumpulkan', totals.inProgress],
          ['Belum ikut', `${totals.absent} (${students.length} siswa)`],
        ]}
      />
      <h3 className="mb-1 text-xs font-bold">Daftar siswa yang belum ikut ujian</h3>
      {students.length ? (
        <table className="w-full border-collapse text-[11px]">
          <thead>
            <tr className="bg-slate-100">
              {['No', 'Kelas', 'NIS', 'Nama Siswa', 'Mapel yang belum diikuti'].map((t) => (
                <th key={t} className={`${cell} text-left`}>
                  {t}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {students.map((s, index) => (
              <tr key={s.student.id} className="break-inside-avoid">
                <td className={cell}>{index + 1}</td>
                <td className={`${cell} whitespace-nowrap`}>{s.classroom.name}</td>
                <td className={cell}>{s.student.nis || '-'}</td>
                <td className={cell}>{s.student.full_name}</td>
                <td className={cell}>{s.missed.map((m) => m.subject).join(', ')}</td>
              </tr>
            ))}
          </tbody>
        </table>
      ) : (
        <p className="text-xs">Semua siswa sudah mengikuti ujian.</p>
      )}
    </>
  )
}
