import { ArrowLeft, Printer } from 'lucide-react'
import { Link, useParams, useSearchParams } from 'react-router-dom'
import { assessmentsApi } from '../../api/assessments'
import { letterheadApi } from '../../api/monitoring'
import Alert from '../../components/Alert'
import Button from '../../components/Button'
import LetterheadHeader from '../../components/monitoring/LetterheadHeader'
import Spinner from '../../components/Spinner'
import BankQuestionCard from '../../components/questionBank/BankQuestionCard'
import PackageQuality from '../../components/questionBank/PackageQuality'
import useAuth from '../../hooks/useAuth'
import useFetch from '../../hooks/useFetch'
import { isAdminRole } from '../../utils/constants'
import { QUESTION_VIEWS, filterQuestions, sortQuestions } from '../../utils/questionBank'

const load = async (id) => {
  const [detail, letterhead] = await Promise.all([
    assessmentsApi.questionBankDetail(id),
    letterheadApi.get(),
  ])
  return { detail, head: letterhead.preview }
}

/**
 * Cetak / PDF satu paket Bank Soal (ber-kop): soal, kunci, dan analisis butir. Di luar DashboardLayout
 * agar menu tidak ikut tercetak. ?tampil=hard|medium|easy|review, ?urut=hardest, ?kunci=0 (untuk siswa:
 * hanya soal & pilihan, tanpa kunci maupun analisis).
 */
export default function QuestionBankPrintPage() {
  const { id } = useParams()
  const [searchParams] = useSearchParams()
  const { user } = useAuth()
  const { data, error } = useFetch(load, id)
  const view = searchParams.get('tampil') || 'all'
  const sort = searchParams.get('urut') || 'number'
  const showKey = searchParams.get('kunci') !== '0'
  const base = isAdminRole(user.role) ? '/admin' : '/guru'

  const detail = data?.detail
  const questions = detail ? sortQuestions(filterQuestions(detail.questions, view), sort) : []
  const viewLabel = QUESTION_VIEWS.find((v) => v.value === view)?.label ?? ''
  const title = detail ? `Bank Soal ${detail.subject.name} - ${detail.title}` : 'Bank Soal'

  return (
    <div className="min-h-screen bg-slate-200 print:bg-white">
      <title>{title}</title>
      <div className="sticky top-0 z-10 flex flex-wrap items-center justify-between gap-3 bg-white px-4 py-3 shadow-sm print:hidden">
        <div className="flex items-center gap-3">
          <Link
            to={`${base}/bank-soal/${id}`}
            className="inline-flex size-9 items-center justify-center rounded-full text-slate-700 ring-1 ring-slate-200 hover:bg-slate-100"
            aria-label="Kembali"
          >
            <ArrowLeft className="size-4" aria-hidden="true" />
          </Link>
          <div>
            <h1 className="font-semibold text-slate-900">Cetak {title}</h1>
            <p className="text-xs text-slate-500">
              Tekan Cetak, lalu pilih printer atau &ldquo;Simpan sebagai PDF&rdquo;.
            </p>
          </div>
        </div>
        <Button onClick={() => window.print()} disabled={!data}>
          <Printer className="size-4" aria-hidden="true" /> Cetak / PDF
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
        {detail && (
          <article className="mx-auto w-full max-w-[190mm] bg-white p-6 text-sm text-slate-900 shadow-md print:max-w-none print:p-0 print:shadow-none">
            <LetterheadHeader head={data.head} />
            <h2 className="mt-4 text-center text-base font-bold uppercase">
              {showKey ? 'Analisis Butir Soal' : 'Soal'} {detail.subject.name}
            </h2>
            <p className="text-center text-xs">
              {detail.title} · Tahun Ajaran {detail.academic_year}
            </p>
            <table className="my-4 w-full text-xs">
              <tbody>
                <InfoRow label="Kelas" value={detail.classrooms.map((c) => c.name).join(', ')} />
                <InfoRow label="Guru" value={detail.teachers.join(', ')} />
                {showKey && (
                  <>
                    <InfoRow
                      label="Siswa dianalisis"
                      value={`${detail.respondents} siswa (pengerjaan pertama), rata-rata nilai ${
                        detail.average ?? '-'
                      }`}
                    />
                    <InfoRow
                      label="Ringkasan"
                      value={`${detail.question_count} soal: ${detail.difficulty.hard} sulit, ${detail.difficulty.medium} sedang, ${detail.difficulty.easy} mudah`}
                    />
                    <InfoRow
                      label="Ditampilkan"
                      value={`${viewLabel} (${questions.length} soal)${
                        sort === 'hardest' ? ', paling sulit dulu' : ''
                      }`}
                    />
                  </>
                )}
              </tbody>
            </table>
            {showKey && (
              <>
                <PackageQuality detail={detail} />
                <p className="mb-2 text-[11px] text-slate-600">
                  P = tingkat kesukaran (0-100, makin kecil makin sulit; sulit &lt;{' '}
                  {detail.thresholds.hard}, mudah &gt; {detail.thresholds.easy}). Daya beda =
                  selisih P siswa nilai tertinggi dan terendah (&lt;{' '}
                  {detail.thresholds.discrimination} = perlu ditinjau); r = point-biserial (-1..1);
                  ↑/↓ = pemilih kelompok atas/bawah.
                </p>
              </>
            )}
            {questions.map((question) => (
              <BankQuestionCard key={question.id} question={question} showKey={showKey} print />
            ))}
          </article>
        )}
      </div>
    </div>
  )
}

function InfoRow({ label, value }) {
  return (
    <tr>
      <td className="w-32 py-0.5 align-top font-semibold">{label}</td>
      <td className="py-0.5 align-top">: {value}</td>
    </tr>
  )
}
