import {
  ChevronDown,
  Share2,
  ClipboardCheck,
  ClipboardList,
  Download,
  FileSignature,
  Hourglass,
  UserX,
  Users,
} from 'lucide-react'
import { useState } from 'react'
import { assessmentsApi } from '../../api/assessments'
import Alert from '../../components/Alert'
import Badge from '../../components/Badge'
import Button from '../../components/Button'
import { StatCard, StatGrid } from '../../components/Dashboard'
import EmptyState from '../../components/EmptyState'
import PageHeader from '../../components/PageHeader'
import Spinner from '../../components/Spinner'
import useBranding from '../../hooks/useBranding'
import useFetch from '../../hooks/useFetch'
import useRecapFilters from '../../hooks/useRecapFilters'
import useRecapQuery from '../../hooks/useRecapQuery'
import { useTabs } from '../../hooks/useTabs'
import { toCsvBlob } from '../../utils/csv'
import {
  absentByStudent,
  absentCsvRows,
  examDocumentsUrl,
  filterParticipation,
  participationTotals,
  uniqueSorted,
  participationShareText,
  recapPrintUrl,
  remedialPrintUrl,
  sortGrades,
} from '../../utils/examRecap'
import { formatDate, saveBlob } from '../../utils/media'
import ExamRecapFilters from './ExamRecapFilters'
import RecapShareModal from './RecapShareModal'

const TABS = [
  { id: 'asesmen', label: 'Per Asesmen' },
  { id: 'siswa', label: 'Siswa Belum Ikut' },
]

/**
 * Rekap Peserta Ujian (admin/panitia): siswa yang ikut dan tidak ikut setiap asesmen terbit
 * (mis. SAS), plus daftar per siswa untuk ujian susulan.
 */
export default function ExamParticipationPage() {
  const query = useRecapQuery()
  const recap = useFetch(assessmentsApi.participation, query.params)
  const [filters, setFilters] = useRecapFilters()
  const [sharing, setSharing] = useState(false)
  const { branding } = useBranding()
  const [tab, tabsBar] = useTabs(TABS)

  const rows = recap.data?.rows ?? []
  const shown = filterParticipation(rows, filters)
  const totals = participationTotals(shown)
  const students = absentByStudent(shown)
  const percent = totals.seats ? Math.round((totals.submitted / totals.seats) * 100) : 0

  const exportCsv = () => {
    const blob = toCsvBlob(
      ['No', 'Kelas', 'NIS', 'Nama', 'Mapel', 'Asesmen'],
      absentCsvRows(students),
    )
    const url = URL.createObjectURL(blob)
    saveBlob(url, `Siswa Belum Ikut Ujian${query.params.q ? ` ${query.params.q}` : ''}.csv`)
    URL.revokeObjectURL(url)
  }

  return (
    <>
      <PageHeader
        title="Rekap Peserta Ujian"
        description="Siswa yang sudah mengikuti dan yang belum mengikuti setiap asesmen terbit (mis. SAS). Siswa yang belum ikut setelah tenggat lewat bisa dicatat untuk ujian susulan."
        actions={
          <>
            <Button onClick={() => setSharing(true)} disabled={!recap.data}>
              <Share2 className="size-4" aria-hidden="true" />
              Bagikan ke Grup WA
            </Button>
            <Button
              variant="secondary"
              onClick={() => window.open(remedialPrintUrl(query.params, filters), '_blank')}
              title="Lembar per kelas berisi siswa di bawah KKM dan mapel remedialnya, untuk ditempel di lab"
            >
              <ClipboardList className="size-4" aria-hidden="true" />
              Cetak Daftar Remedial
            </Button>
            {['susulan', 'remedial'].map((exam) => (
              <Button
                key={exam}
                variant="secondary"
                onClick={() => window.open(examDocumentsUrl(exam, query.params), '_blank')}
                title={`Daftar Hadir, Berita Acara, dan daftar peserta ujian ${exam}`}
              >
                <FileSignature className="size-4" aria-hidden="true" />
                Dokumen {exam === 'susulan' ? 'Susulan' : 'Remedial'}
              </Button>
            ))}
            <Button variant="secondary" onClick={exportCsv} disabled={!students.length}>
              <Download className="size-4" aria-hidden="true" />
              Unduh Siswa Belum Ikut (CSV)
            </Button>
          </>
        }
      />
      <ExamRecapFilters
        query={query}
        data={recap.data}
        filters={filters}
        setFilters={setFilters}
        grades={sortGrades(new Set(rows.map((r) => r.classroom.grade)))}
        subjects={uniqueSorted(rows, (r) => r.subject.name)}
        searchLabel="Cari asesmen / kelas / mapel"
        statuses={[
          { value: '', label: 'Semua asesmen' },
          { value: 'absent', label: 'Ada siswa belum ikut' },
        ]}
      />
      <Alert type="error">{recap.error}</Alert>
      {sharing && (
        <RecapShareModal
          title="Bagikan ke Grup WhatsApp"
          text={participationShareText(shown, students, {
            q: query.params.q,
            year: recap.data?.academic_year,
            school: branding.school_name,
            now: new Date(),
          })}
          printUrl={recapPrintUrl('peserta', query.params, filters)}
          onClose={() => setSharing(false)}
        />
      )}

      <StatGrid>
        <StatCard icon={Users} label="Peserta (siswa × asesmen)" value={totals.seats} />
        <StatCard
          icon={ClipboardCheck}
          tone="green"
          label="Sudah ikut"
          value={totals.submitted}
          hint={`${percent}% sudah mengumpulkan`}
        />
        <StatCard
          icon={Hourglass}
          tone="amber"
          label="Sedang / belum dikumpulkan"
          value={totals.inProgress}
        />
        <StatCard
          icon={UserX}
          tone="red"
          label="Belum ikut"
          value={totals.absent}
          hint={`${students.length} siswa`}
        />
      </StatGrid>

      {tabsBar}
      {recap.loading && !recap.data ? (
        <div className="py-10 text-center text-brand-600">
          <Spinner />
        </div>
      ) : tab === 'asesmen' ? (
        <AssessmentTable rows={shown} empty={!rows.length} />
      ) : (
        <StudentTable students={students} />
      )}
    </>
  )
}

function AssessmentTable({ rows, empty }) {
  const [open, setOpen] = useState(() => new Set())
  const toggle = (id) => {
    const next = new Set(open)
    if (next.has(id)) next.delete(id)
    else next.add(id)
    setOpen(next)
  }
  if (!rows.length)
    return (
      <EmptyState title={empty ? 'Belum ada asesmen terbit' : 'Tidak ada asesmen yang cocok'}>
        Hanya asesmen yang sudah terbit di tahun ajaran terpilih yang direkap.
      </EmptyState>
    )
  return (
    <div className="overflow-x-auto rounded-xl bg-white shadow-sm ring-1 ring-slate-200">
      <table className="w-full text-left text-sm">
        <thead className="bg-slate-50 text-xs uppercase text-slate-500">
          <tr>
            <th className="px-3 py-2">Asesmen</th>
            <th className="px-3 py-2">Kelas</th>
            <th className="px-3 py-2">Tenggat</th>
            <th className="px-3 py-2">Siswa</th>
            <th className="px-3 py-2">Sudah ikut</th>
            <th className="px-3 py-2">Sedang</th>
            <th className="px-3 py-2">Belum ikut</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-slate-100">
          {rows.map((r) => {
            const expanded = open.has(r.id)
            const canExpand = r.absent.length + r.in_progress.length > 0
            return (
              <ParticipationRow
                key={r.id}
                row={r}
                expanded={expanded}
                canExpand={canExpand}
                onToggle={() => toggle(r.id)}
              />
            )
          })}
        </tbody>
      </table>
    </div>
  )
}

function ParticipationRow({ row, expanded, canExpand, onToggle }) {
  return (
    <>
      <tr className="align-top">
        <td className="min-w-56 px-3 py-2">
          <button
            type="button"
            onClick={onToggle}
            disabled={!canExpand}
            aria-expanded={expanded}
            className="flex items-start gap-1 text-left font-medium text-slate-900 enabled:hover:text-brand-700"
          >
            <ChevronDown
              className={`mt-0.5 size-4 shrink-0 transition ${expanded ? '' : '-rotate-90'} ${
                canExpand ? '' : 'invisible'
              }`}
              aria-hidden="true"
            />
            {row.title}
          </button>
          <span className="ml-5 text-xs text-slate-500">{row.subject.name}</span>
        </td>
        <td className="whitespace-nowrap px-3 py-2">{row.classroom.name}</td>
        <td className="whitespace-nowrap px-3 py-2">
          {formatDate(row.due_at)}
          {!row.is_past_due && (
            <span className="ml-1">
              <Badge color="blue">Berlangsung</Badge>
            </span>
          )}
        </td>
        <td className="px-3 py-2">{row.student_count}</td>
        <td className="px-3 py-2 font-medium text-brand-700">{row.submitted}</td>
        <td className="px-3 py-2 text-amber-700">{row.in_progress.length || '-'}</td>
        <td className="px-3 py-2">
          {row.absent.length ? (
            <Badge color="red">{row.absent.length} siswa</Badge>
          ) : (
            <Badge color="green">Lengkap</Badge>
          )}
        </td>
      </tr>
      {expanded && (
        <tr className="bg-slate-50/60">
          <td colSpan={7} className="px-3 py-2 text-sm">
            {row.absent.length > 0 && (
              <p>
                <span className="font-medium text-red-700">Belum ikut: </span>
                {row.absent.map((s) => s.full_name).join(', ')}
              </p>
            )}
            {row.in_progress.length > 0 && (
              <p className="mt-1">
                <span className="font-medium text-amber-700">Belum dikumpulkan: </span>
                {row.in_progress.map((s) => s.full_name).join(', ')}
              </p>
            )}
          </td>
        </tr>
      )}
    </>
  )
}

function StudentTable({ students }) {
  if (!students.length)
    return (
      <EmptyState title="Semua siswa sudah ikut">
        Tidak ada siswa yang belum mengikuti asesmen yang tampil.
      </EmptyState>
    )
  return (
    <div className="overflow-x-auto rounded-xl bg-white shadow-sm ring-1 ring-slate-200">
      <table className="w-full text-left text-sm">
        <thead className="bg-slate-50 text-xs uppercase text-slate-500">
          <tr>
            <th className="px-3 py-2">No</th>
            <th className="px-3 py-2">Kelas</th>
            <th className="px-3 py-2">NIS</th>
            <th className="px-3 py-2">Nama</th>
            <th className="px-3 py-2">Belum ikut</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-slate-100">
          {students.map((s, index) => (
            <tr key={s.student.id} className="align-top">
              <td className="px-3 py-2 text-slate-500">{index + 1}</td>
              <td className="whitespace-nowrap px-3 py-2">{s.classroom.name}</td>
              <td className="whitespace-nowrap px-3 py-2">{s.student.nis || '-'}</td>
              <td className="min-w-40 px-3 py-2 font-medium text-slate-900">
                {s.student.full_name}
              </td>
              <td className="min-w-64 px-3 py-2 text-xs text-slate-600">
                <span className="mr-1 font-semibold text-red-700">{s.missed.length}×</span>
                {s.missed.map((m) => `${m.subject} (${m.title})`).join(', ')}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}
