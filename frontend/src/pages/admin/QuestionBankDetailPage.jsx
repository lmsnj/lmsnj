import {
  ArrowLeft,
  Download,
  Flame,
  Printer,
  ShieldAlert,
  Smile,
  Target,
  Users,
} from 'lucide-react'
import { useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { assessmentsApi } from '../../api/assessments'
import Alert from '../../components/Alert'
import Button from '../../components/Button'
import { StatCard, StatGrid } from '../../components/Dashboard'
import EmptyState from '../../components/EmptyState'
import SelectField from '../../components/SelectField'
import Spinner from '../../components/Spinner'
import BankQuestionCard from '../../components/questionBank/BankQuestionCard'
import useAuth from '../../hooks/useAuth'
import useFetch from '../../hooks/useFetch'
import { isAdminRole } from '../../utils/constants'
import { saveBlob } from '../../utils/media'
import {
  QUESTION_VIEWS,
  bankPrintUrl,
  filterQuestions,
  sortQuestions,
} from '../../utils/questionBank'

/**
 * Rincian satu paket Bank Soal: semua soal + kunci + analisis butir (tingkat kesukaran, daya beda,
 * sebaran jawaban). Soal sulit bisa disaring & dicetak untuk dibahas ulang bersama siswa.
 */
export default function QuestionBankDetailPage() {
  const { id } = useParams()
  const { user } = useAuth()
  const detail = useFetch(assessmentsApi.questionBankDetail, id)
  const [view, setView] = useState('all')
  const [sort, setSort] = useState('number')
  const [showKey, setShowKey] = useState(true)
  const [downloading, setDownloading] = useState(false)
  const [downloadError, setDownloadError] = useState('')
  const base = isAdminRole(user.role) ? '/admin' : '/guru'
  const data = detail.data

  const questions = data ? sortQuestions(filterQuestions(data.questions, view), sort) : []

  const download = async () => {
    setDownloading(true)
    setDownloadError('')
    try {
      const blob = await assessmentsApi.exportQuestionBank(id)
      const url = URL.createObjectURL(blob)
      saveBlob(url, `Bank Soal ${data.subject.name} - ${data.title} ${data.academic_year}.xlsx`)
      URL.revokeObjectURL(url)
    } catch {
      setDownloadError('Gagal mengunduh paket soal. Coba lagi.')
    } finally {
      setDownloading(false)
    }
  }

  return (
    <>
      <Link
        to={`${base}/bank-soal`}
        className="mb-3 inline-flex items-center gap-1 text-sm text-slate-600 hover:text-brand-700"
      >
        <ArrowLeft className="size-4" aria-hidden="true" /> Bank Soal
      </Link>
      <Alert type="error">{detail.error || downloadError}</Alert>
      {!data && !detail.error && (
        <div className="py-10 text-center text-brand-600">
          <Spinner />
        </div>
      )}
      {data && (
        <>
          <header className="mb-4 flex flex-wrap items-start justify-between gap-3">
            <div>
              <p className="text-sm font-medium text-brand-700">
                {data.subject.name} · {data.academic_year}
              </p>
              <h1 className="text-xl font-bold text-slate-900">{data.title}</h1>
              <p className="mt-1 text-sm text-slate-600">
                {data.classrooms.map((c) => c.name).join(', ')} · {data.teachers.join(', ')}
              </p>
            </div>
            <div className="flex flex-wrap gap-2">
              <Link
                to={bankPrintUrl(id, { view, sort, showKey })}
                className="inline-flex items-center gap-2 rounded-lg bg-white px-4 py-2 text-sm font-medium text-slate-700 ring-1 ring-slate-300 hover:bg-slate-50"
              >
                <Printer className="size-4" aria-hidden="true" /> Cetak / PDF
              </Link>
              <Button onClick={download} loading={downloading}>
                {!downloading && <Download className="size-4" aria-hidden="true" />}
                Unduh Excel
              </Button>
            </div>
          </header>

          <StatGrid>
            <StatCard
              icon={Users}
              label="Siswa dianalisis"
              value={data.respondents}
              hint="Pengerjaan pertama; remedial tidak dihitung"
            />
            <StatCard
              icon={Target}
              tone="blue"
              label="Rata-rata nilai"
              value={data.average ?? '-'}
            />
            <StatCard
              icon={Flame}
              tone="red"
              label="Soal sulit"
              value={data.difficulty.hard}
              hint={`P di bawah ${data.thresholds.hard}`}
            />
            <StatCard
              icon={Smile}
              tone="brand"
              label="Sedang / mudah"
              value={`${data.difficulty.medium} / ${data.difficulty.easy}`}
            />
            {data.difficulty.low_discrimination > 0 && (
              <StatCard
                icon={ShieldAlert}
                tone="amber"
                label="Perlu ditinjau"
                value={data.difficulty.low_discrimination}
                hint={`Daya beda di bawah ${data.thresholds.discrimination}: cek kunci & kalimat soal`}
              />
            )}
          </StatGrid>

          <section className="mb-4 grid gap-3 rounded-xl bg-white p-4 shadow-sm ring-1 ring-slate-200 sm:grid-cols-3">
            <SelectField
              label="Tampilkan"
              value={view}
              onChange={(event) => setView(event.target.value)}
              options={QUESTION_VIEWS}
            />
            <SelectField
              label="Urutkan"
              value={sort}
              onChange={(event) => setSort(event.target.value)}
              options={[
                { value: 'number', label: 'Nomor soal' },
                { value: 'hardest', label: 'Paling sulit dulu' },
              ]}
            />
            <label className="flex items-center gap-2 self-end pb-2 text-sm text-slate-700">
              <input
                type="checkbox"
                checked={showKey}
                onChange={(event) => setShowKey(event.target.checked)}
                className="size-4 rounded border-slate-300 text-brand-600"
              />
              Tampilkan kunci jawaban
            </label>
            <p className="text-xs text-slate-500 sm:col-span-3">
              Kesukaran (P) = rata-rata poin yang didapat siswa dibanding poin soal (0-100; makin
              kecil makin sulit). Daya beda = selisih P siswa nilai tertinggi dan terendah; soal
              yang tidak membedakan keduanya ditandai &ldquo;Perlu ditinjau&rdquo;. Batasnya diatur
              di Pengaturan Pembelajaran → Jadwal Ujian.
            </p>
          </section>

          {questions.length ? (
            <div className="space-y-3">
              {questions.map((question) => (
                <BankQuestionCard key={question.id} question={question} showKey={showKey} />
              ))}
            </div>
          ) : (
            <EmptyState title="Tidak ada soal">
              Tidak ada soal dengan pilihan tampilan ini.
            </EmptyState>
          )}
        </>
      )}
    </>
  )
}
