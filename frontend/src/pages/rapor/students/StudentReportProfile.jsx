import { BookUser } from 'lucide-react'
import { useState } from 'react'
import { Link } from 'react-router-dom'
import { reportPrintApi, studentsApi } from '../../../api/rapor'
import Alert from '../../../components/Alert'
import EmptyState from '../../../components/EmptyState'
import Spinner from '../../../components/Spinner'
import useFetch from '../../../hooks/useFetch'
import { PRINT_VERSIONS } from '../../../utils/rapor'
import { highlights, reportTimeline } from '../../../utils/studentProfile'
import { changeText, formatScore } from '../../../utils/trend'
import TrendView from '../trend/TrendView'
import DigitalReport from './DigitalReport'
import JourneyChart from './JourneyChart'
import StudentAvatar from './StudentAvatar'
import { StudentPager } from './StudentBrowser'

// Rapor satu siswa (RPT-B11): perjalanan nilai tiap semester, rapor digital, dan perkembangan nilai. Hanya untuk yang
// berhak (`can_view_grades`). Diberi `key` = id siswa oleh pemanggil.

const TABS = [
  { id: 'rapor', label: 'Rapor' },
  { id: 'perkembangan', label: 'Perkembangan' },
]
const nothing = () => Promise.resolve(null)

function Loading() {
  return (
    <div className="py-12 text-center text-brand-600">
      <Spinner className="size-8" />
    </div>
  )
}

function Stat({ label, note, children }) {
  return (
    <div>
      <dt className="text-xs text-brand-200">{label}</dt>
      <dd className="text-3xl leading-tight font-bold tabular-nums">{children}</dd>
      <dd className="text-xs text-brand-200">{note}</dd>
    </div>
  )
}

function changeNote(value) {
  const text = changeText(value)
  if (text === null) return 'semester terakhir'
  return value === 0 ? 'sama seperti sebelumnya' : `${text} dari sebelumnya`
}

function ScoreList({ title, rows }) {
  if (!rows.length) return null
  return (
    <div>
      <h3 className="mb-1.5 text-sm font-semibold text-slate-900">{title}</h3>
      <ul className="space-y-3">
        {rows.map((s) => (
          <li key={s.id} className="text-sm">
            <span className="flex items-baseline justify-between gap-3">
              <span className="text-slate-700">{s.name}</span>
              <b className="text-slate-900 tabular-nums">{s.score}</b>
            </span>
            <span className="mt-1 block h-1.5 overflow-hidden rounded-full bg-slate-100">
              <span
                className="block h-full rounded-full bg-brand-600"
                style={{ width: `${s.score}%` }}
              />
            </span>
          </li>
        ))}
      </ul>
    </div>
  )
}

function Progress({ student, official }) {
  const [versi, setVersi] = useState('resmi')
  const pure = useFetch(versi === 'murni' ? studentsApi.trend : nothing, { id: student.id, versi })
  const shown = versi === 'murni' ? pure : official
  const { strong, weak } = highlights(shown.data)
  return (
    <div className="space-y-4">
      <select
        aria-label="Versi nilai"
        className="rounded-lg border border-slate-300 bg-white px-2 py-1.5 text-base sm:text-sm"
        value={versi}
        onChange={(e) => setVersi(e.target.value)}
      >
        {Object.entries(PRINT_VERSIONS).map(([value, label]) => (
          <option key={value} value={value}>
            Versi nilai: {label}
          </option>
        ))}
      </select>
      <Alert type="error">{shown.error}</Alert>
      {strong.length > 0 && (
        <section className="grid gap-5 rounded-xl bg-white p-4 ring-1 ring-slate-200 sm:grid-cols-2">
          <ScoreList title="Nilai tertinggi" rows={strong} />
          <ScoreList title="Nilai terendah" rows={weak} />
        </section>
      )}
      {shown.data ? <TrendView data={shown.data} /> : !shown.error && <Loading />}
    </div>
  )
}

export default function StudentReportProfile({ student, browser, tab, onTab }) {
  const grades = student.can_view_grades
  const [reportKey, setReportKey] = useState('')
  const trend = useFetch(grades ? studentsApi.trend : nothing, { id: student.id, versi: 'resmi' })
  const list = useFetch(grades ? studentsApi.reports : nothing, student.id)
  const reports = reportTimeline(list.data, trend.data)
  const readable = reports.filter((r) => r.can_open)
  const report = readable.find((r) => r.key === reportKey) ?? readable.at(-1)
  const error = trend.error || list.error
  const waiting = grades && (trend.loading || list.loading) && !error
  const last = trend.data?.semesters.at(-1)

  let body
  if (waiting) body = <Loading />
  else if (!grades)
    body = (
      <EmptyState title="Rapor tidak bisa dibuka">
        Rapor siswa ini hanya untuk wali kelas rombelnya, pimpinan, dan admin.
      </EmptyState>
    )
  else if (error) body = null
  else if (tab === 'perkembangan') body = <Progress student={student} official={trend} />
  else
    body = report ? (
      <DigitalReport
        key={report.key}
        report={report}
        trend={trend.data}
        load={(params) => reportPrintApi.get({ ...params, student: student.id, pratinjau: 1 })}
        onPrint={() =>
          window.open(
            `/cetak/rapor/${report.class_group}?${new URLSearchParams({ term: report.term, siswa: student.id })}`,
          )
        }
        printLabel={report.state === 'final' ? 'Cetak Rapor' : 'Pratinjau cetak (Draf)'}
      />
    ) : (
      <EmptyState title={reports.length ? 'Rapor tidak bisa dibuka' : 'Belum ada rapor'}>
        {reports.length
          ? 'Rapor siswa ini hanya untuk wali kelas rombelnya, pimpinan, dan admin.'
          : 'Nilai rapor siswa ini belum diisi atau belum diimpor.'}
      </EmptyState>
    )

  return (
    <article className="overflow-hidden rounded-2xl bg-surface shadow-sm ring-1 ring-slate-200">
      <header className="bg-brand-900 px-4 pt-3 text-white sm:px-6">
        <StudentPager browser={browser} dark>
          <Link
            to={`/buku-induk?siswa=${student.id}`}
            className="inline-flex items-center gap-1.5 rounded-lg px-2.5 py-2 text-sm font-medium hover:bg-white/10"
          >
            <BookUser className="size-4" aria-hidden="true" /> Buku Induk
          </Link>
        </StudentPager>
        <div className="mt-2 flex flex-wrap items-center gap-x-6 gap-y-4">
          <div className="flex min-w-0 flex-1 basis-72 items-center gap-4">
            <StudentAvatar student={student} className="size-14 text-lg ring-4 ring-white/15" />
            <div className="min-w-0">
              <h2 className="text-xl font-bold text-balance sm:text-2xl">{student.full_name}</h2>
              <p className="mt-0.5 text-sm text-brand-100">
                {student.class_group_name || 'Belum di rombel'}
                {student.status !== 'aktif' && ` · ${student.status_label}`}
              </p>
            </div>
          </div>
          {last && (
            <dl className="flex gap-6">
              <Stat label="Rata-rata" note={changeNote(trend.data.summary.change)}>
                {formatScore(last.average)}
              </Stat>
              {last.rank && (
                <Stat label="Peringkat" note={`dari ${last.class_size} siswa`}>
                  {last.rank}
                </Stat>
              )}
            </dl>
          )}
        </div>
        {reports.length > 0 && !waiting && (
          <div className="mt-3">
            <JourneyChart
              reports={reports}
              active={tab === 'rapor' ? report?.key : undefined}
              onOpen={(key) => {
                setReportKey(key)
                onTab('rapor')
              }}
            />
          </div>
        )}
        <div role="tablist" className="mt-4 flex gap-1 overflow-x-auto [scrollbar-width:none]">
          {TABS.map((t) => (
            <button
              key={t.id}
              type="button"
              role="tab"
              aria-selected={tab === t.id}
              onClick={() => onTab(t.id)}
              className={`rounded-t-lg px-4 py-2.5 text-sm font-semibold whitespace-nowrap transition ${
                tab === t.id ? 'bg-surface text-brand-900' : 'text-brand-100 hover:bg-white/10'
              }`}
            >
              {t.label}
            </button>
          ))}
        </div>
      </header>
      <div className="p-4 sm:p-6">
        <Alert type="error">{error}</Alert>
        {body}
      </div>
    </article>
  )
}
