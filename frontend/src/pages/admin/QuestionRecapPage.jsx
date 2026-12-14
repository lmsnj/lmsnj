import {
  ChevronDown,
  Share2,
  Download,
  FileCheck2,
  FileX2,
  ListChecks,
  UsersRound,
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
import { toCsvBlob } from '../../utils/csv'
import {
  COLLECTION_STATUS,
  TEACHER_STATES,
  collectionCsvRows,
  filterCollection,
  filterTeachers,
  groupByTeacher,
  uniqueSorted,
  collectionShareText,
  recapPrintUrl,
  sortGrades,
} from '../../utils/examRecap'
import { saveBlob } from '../../utils/media'
import ExamRecapFilters from './ExamRecapFilters'
import RecapShareModal from './RecapShareModal'

/**
 * Rekap Soal Guru (admin/panitia): untuk setiap kelas-mapel yang diampu, apakah guru sudah membuat
 * asesmen (mis. SAS) lengkap dengan soal & kunci jawabannya. Disaring lewat kata di judul asesmen.
 */
export default function QuestionRecapPage() {
  const query = useRecapQuery()
  const recap = useFetch(assessmentsApi.questionCollection, query.params)
  const [filters, setFilters] = useRecapFilters()
  const [sharing, setSharing] = useState(false)
  const { branding } = useBranding()
  const [open, setOpen] = useState(() => new Set())

  const rows = recap.data?.rows ?? []
  const allTeachers = groupByTeacher(filterCollection(rows, filters))
  const teachers = filterTeachers(allTeachers, filters.status)
  const doneCount = allTeachers.filter((t) => t.state === 'done').length
  const readyRows = allTeachers.reduce((sum, t) => sum + t.done, 0)
  const totalRows = allTeachers.reduce((sum, t) => sum + t.total, 0)

  const toggle = (id) => {
    const next = new Set(open)
    if (next.has(id)) next.delete(id)
    else next.add(id)
    setOpen(next)
  }
  const exportCsv = () => {
    const blob = toCsvBlob(
      ['No', 'Guru', 'NIP', 'Mapel', 'Kelas', 'Status', 'Asesmen'],
      collectionCsvRows(teachers),
    )
    const url = URL.createObjectURL(blob)
    saveBlob(url, `Rekap Soal Guru${query.params.q ? ` ${query.params.q}` : ''}.csv`)
    URL.revokeObjectURL(url)
  }

  return (
    <>
      <PageHeader
        title="Rekap Soal Guru"
        description="Guru yang sudah dan belum menyiapkan soal asesmen (mis. SAS) untuk setiap kelas-mapel yang diampu. Isi kata judul asesmen agar hanya asesmen ujian yang dihitung."
        actions={
          <>
            <Button onClick={() => setSharing(true)} disabled={!recap.data}>
              <Share2 className="size-4" aria-hidden="true" />
              Bagikan ke Grup WA
            </Button>
            <Button variant="secondary" onClick={exportCsv} disabled={!teachers.length}>
              <Download className="size-4" aria-hidden="true" />
              Unduh CSV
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
        searchLabel="Cari guru / kelas / mapel"
        statuses={[
          { value: '', label: 'Semua guru' },
          { value: 'done', label: 'Sudah lengkap' },
          { value: 'pending', label: 'Belum / sebagian' },
        ]}
      />
      <Alert type="error">{recap.error}</Alert>
      {sharing && (
        <RecapShareModal
          title="Bagikan ke Grup WhatsApp"
          text={collectionShareText(teachers, {
            q: query.params.q,
            year: recap.data?.academic_year,
            school: branding.school_name,
            now: new Date(),
          })}
          printUrl={recapPrintUrl('soal', query.params, filters)}
          onClose={() => setSharing(false)}
        />
      )}
      {!query.params.q && rows.length > 0 && (
        <Alert type="warning" className="mb-4">
          Kata judul kosong: asesmen apa pun (termasuk kuis harian) dihitung sebagai soal yang sudah
          dikumpulkan. Isi mis. &ldquo;SAS&rdquo; agar rekap hanya untuk ujian.
        </Alert>
      )}

      <StatGrid>
        <StatCard icon={UsersRound} label="Guru" value={allTeachers.length} />
        <StatCard
          icon={FileCheck2}
          tone="brand"
          label="Sudah lengkap"
          value={doneCount}
          hint="Semua kelas-mapelnya sudah ada soal & kunci"
        />
        <StatCard
          icon={FileX2}
          tone="red"
          label="Belum / sebagian"
          value={allTeachers.length - doneCount}
        />
        <StatCard
          icon={ListChecks}
          tone="blue"
          label="Kelas-mapel siap"
          value={`${readyRows}/${totalRows}`}
        />
      </StatGrid>

      {recap.loading && !recap.data ? (
        <div className="py-10 text-center text-brand-600">
          <Spinner />
        </div>
      ) : teachers.length ? (
        <div className="overflow-x-auto rounded-xl bg-white shadow-sm ring-1 ring-slate-200">
          <table className="w-full text-left text-sm">
            <thead className="bg-slate-50 text-xs uppercase text-slate-500">
              <tr>
                <th className="px-3 py-2">No</th>
                <th className="px-3 py-2">Guru</th>
                <th className="px-3 py-2">Status</th>
                <th className="px-3 py-2">Kelas-mapel siap</th>
                <th className="px-3 py-2">Belum siap</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {teachers.map((t, index) => {
                const pending = t.rows.filter((r) => r.status !== 'ready')
                const expanded = open.has(t.teacher.id)
                return (
                  <TeacherRow
                    key={t.teacher.id}
                    number={index + 1}
                    entry={t}
                    pending={pending}
                    expanded={expanded}
                    onToggle={() => toggle(t.teacher.id)}
                  />
                )
              })}
            </tbody>
          </table>
        </div>
      ) : (
        !recap.error && (
          <EmptyState title={rows.length ? 'Tidak ada guru yang cocok' : 'Belum ada pengampu'}>
            Rekap dibuat dari data Pengampu (guru – mapel – kelas) di tahun ajaran terpilih.
          </EmptyState>
        )
      )}
    </>
  )
}

function TeacherRow({ number, entry, pending, expanded, onToggle }) {
  const state = TEACHER_STATES[entry.state]
  return (
    <>
      <tr className="align-top">
        <td className="px-3 py-2 text-slate-500">{number}</td>
        <td className="min-w-48 px-3 py-2">
          <button
            type="button"
            onClick={onToggle}
            aria-expanded={expanded}
            className="flex items-center gap-1 text-left font-medium text-slate-900 hover:text-brand-700"
          >
            <ChevronDown
              className={`size-4 shrink-0 transition ${expanded ? '' : '-rotate-90'}`}
              aria-hidden="true"
            />
            {entry.teacher.full_name}
          </button>
          {entry.teacher.nip && (
            <span className="ml-5 text-xs text-slate-500">NIP {entry.teacher.nip}</span>
          )}
        </td>
        <td className="px-3 py-2">
          <Badge color={state.color}>{state.label}</Badge>
        </td>
        <td className="whitespace-nowrap px-3 py-2">
          {entry.done}/{entry.total}
        </td>
        <td className="min-w-64 px-3 py-2 text-xs text-slate-600">
          {pending.length
            ? pending.map((r) => `${r.subject.name} ${r.classroom.name}`).join(', ')
            : '-'}
        </td>
      </tr>
      {expanded && (
        <tr className="bg-slate-50/60">
          <td />
          <td colSpan={4} className="px-3 py-2">
            <ul className="space-y-2">
              {entry.rows.map((r) => {
                const status = COLLECTION_STATUS[r.status]
                return (
                  <li key={r.teaching_assignment} className="flex flex-wrap items-center gap-2">
                    <span className="font-medium text-slate-800">
                      {r.subject.name} · {r.classroom.name}
                    </span>
                    <Badge color={status.color}>{status.label}</Badge>
                    <span className="text-xs text-slate-500">
                      {r.assessments.length
                        ? r.assessments
                            .map(
                              (a) =>
                                `${a.title}: ${a.question_count} soal${
                                  a.missing_keys ? `, ${a.missing_keys} tanpa kunci` : ''
                                }${a.is_published ? ' (terbit)' : ' (draf)'}`,
                            )
                            .join(' · ')
                        : 'Belum ada asesmen'}
                    </span>
                  </li>
                )
              })}
            </ul>
          </td>
        </tr>
      )}
    </>
  )
}
