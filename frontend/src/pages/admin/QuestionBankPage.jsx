import { BookOpenCheck, Download, Eye, Flame, Library, Users } from 'lucide-react'
import { useState } from 'react'
import { Link } from 'react-router-dom'
import { assessmentsApi } from '../../api/assessments'
import Alert from '../../components/Alert'
import Badge from '../../components/Badge'
import Button from '../../components/Button'
import { StatCard, StatGrid } from '../../components/Dashboard'
import EmptyState from '../../components/EmptyState'
import PageHeader from '../../components/PageHeader'
import Spinner from '../../components/Spinner'
import useAuth from '../../hooks/useAuth'
import useFetch from '../../hooks/useFetch'
import useRecapFilters from '../../hooks/useRecapFilters'
import useRecapQuery from '../../hooks/useRecapQuery'
import { isAdminRole } from '../../utils/constants'
import { sortGrades, uniqueSorted } from '../../utils/examRecap'
import { saveBlob } from '../../utils/media'
import {
  LEVELS,
  PACKAGE_STATUSES,
  filterPackages,
  packageTotals,
  percentOf,
} from '../../utils/questionBank'
import ExamRecapFilters from './ExamRecapFilters'

/**
 * Bank Soal (admin & panitia ujian): semua soal asesmen sekolah, dikelompokkan per paket (asesmen
 * dengan isi soal sama di beberapa kelas). Tiap paket bisa dilihat (soal, kunci, analisis butir) dan
 * diunduh sebagai Excel yang bisa diimpor lagi.
 */
export default function QuestionBankPage() {
  const { user } = useAuth()
  const query = useRecapQuery()
  const bank = useFetch(assessmentsApi.questionBank, query.params)
  const [filters, setFilters] = useRecapFilters()
  const [downloading, setDownloading] = useState(null)
  const [downloadError, setDownloadError] = useState('')
  const base = isAdminRole(user.role) ? '/admin' : '/guru'

  const all = bank.data?.packages ?? []
  const packages = filterPackages(all, filters)
  const totals = packageTotals(packages)

  const download = async (pkg) => {
    setDownloading(pkg.id)
    setDownloadError('')
    try {
      const blob = await assessmentsApi.exportQuestionBank(pkg.id)
      const url = URL.createObjectURL(blob)
      saveBlob(url, `Bank Soal ${pkg.subject.name} - ${pkg.title} ${pkg.academic_year}.xlsx`)
      URL.revokeObjectURL(url)
    } catch {
      setDownloadError('Gagal mengunduh paket soal. Coba lagi.')
    } finally {
      setDownloading(null)
    }
  }

  return (
    <>
      <PageHeader
        title="Bank Soal"
        description="Semua soal asesmen sekolah per paket. Soal yang sama di beberapa kelas digabung, dan analisisnya memakai jawaban siswa dari semua kelas itu. Buka paket untuk melihat soal sulit yang perlu dibahas ulang bersama siswa."
      />
      <ExamRecapFilters
        query={query}
        data={bank.data}
        filters={filters}
        setFilters={setFilters}
        grades={sortGrades(new Set(all.flatMap((p) => p.grades)))}
        subjects={uniqueSorted(all, (p) => p.subject.name)}
        searchLabel="Cari judul / mapel / guru / kelas"
        statuses={PACKAGE_STATUSES}
      />
      <Alert type="error">{bank.error || downloadError}</Alert>

      <StatGrid>
        <StatCard icon={Library} label="Paket soal" value={totals.packages} />
        <StatCard icon={BookOpenCheck} tone="blue" label="Jumlah soal" value={totals.questions} />
        <StatCard
          icon={Flame}
          tone="red"
          label="Soal sulit"
          value={totals.hard}
          hint="Bahan pembahasan ulang"
        />
        <StatCard
          icon={Users}
          tone="brand"
          label="Soal mudah / sedang"
          value={`${totals.easy} / ${totals.medium}`}
        />
      </StatGrid>

      {bank.loading && !bank.data ? (
        <div className="py-10 text-center text-brand-600">
          <Spinner />
        </div>
      ) : packages.length ? (
        <div className="grid gap-3 md:grid-cols-2">
          {packages.map((pkg) => (
            <PackageCard
              key={pkg.id}
              pkg={pkg}
              to={`${base}/bank-soal/${pkg.id}`}
              downloading={downloading === pkg.id}
              onDownload={() => download(pkg)}
            />
          ))}
        </div>
      ) : (
        !bank.error && (
          <EmptyState title={all.length ? 'Tidak ada paket yang cocok' : 'Belum ada soal'}>
            {all.length
              ? 'Ubah penyaring di atas.'
              : 'Bank Soal berisi soal dari semua asesmen di tahun ajaran terpilih.'}
          </EmptyState>
        )
      )}
    </>
  )
}

function PackageCard({ pkg, to, downloading, onDownload }) {
  const { easy, medium, hard } = pkg.difficulty
  const analyzed = easy + medium + hard
  return (
    <article className="flex flex-col rounded-xl bg-white p-4 shadow-sm ring-1 ring-slate-200">
      <div className="flex flex-wrap items-center gap-2">
        <Badge color="blue">{pkg.subject.name}</Badge>
        {!pkg.is_published && <Badge>Draf</Badge>}
        {pkg.missing_keys > 0 && <Badge color="red">{pkg.missing_keys} soal tanpa kunci</Badge>}
      </div>
      <h3 className="mt-2 font-semibold text-slate-900">{pkg.title}</h3>
      <p className="mt-1 text-xs text-slate-500">
        {pkg.classrooms.map((c) => c.name).join(', ')} · {pkg.teachers.join(', ')}
      </p>
      <p className="mt-2 text-sm text-slate-700">
        {pkg.question_count} soal · {pkg.total_points} poin ·{' '}
        {pkg.respondents ? `${pkg.respondents} siswa mengerjakan` : 'belum dikerjakan siswa'}
      </p>

      {analyzed > 0 && (
        <div className="mt-3">
          <div
            className="flex h-2.5 overflow-hidden rounded-full bg-slate-100"
            role="img"
            aria-label={`Sulit ${hard}, sedang ${medium}, mudah ${easy}`}
          >
            {['hard', 'medium', 'easy'].map((key) => (
              <span
                key={key}
                className={LEVELS[key].bar}
                style={{ width: `${percentOf(pkg.difficulty[key], pkg.question_count)}%` }}
              />
            ))}
          </div>
          <p className="mt-1 flex flex-wrap gap-3 text-xs text-slate-600">
            <span className="font-semibold text-red-700">{hard} sulit</span>
            <span>{medium} sedang</span>
            <span>{easy} mudah</span>
          </p>
        </div>
      )}

      <div className="mt-4 flex flex-wrap gap-2 pt-1 sm:mt-auto">
        <Link
          to={to}
          className="inline-flex items-center gap-2 rounded-lg bg-brand-600 px-4 py-2 text-sm font-medium text-white hover:bg-brand-700"
        >
          <Eye className="size-4" aria-hidden="true" /> Lihat Soal & Analisis
        </Link>
        <Button variant="secondary" onClick={onDownload} loading={downloading}>
          {!downloading && <Download className="size-4" aria-hidden="true" />}
          Unduh Excel
        </Button>
      </div>
    </article>
  )
}
