import {
  ArrowDownRight,
  ArrowUpRight,
  ChevronDown,
  FileText,
  LayoutList,
  Minus,
  Printer,
} from 'lucide-react'
import { useState } from 'react'
import Alert from '../../../components/Alert'
import Badge from '../../../components/Badge'
import Button from '../../../components/Button'
import Spinner from '../../../components/Spinner'
import useFetch from '../../../hooks/useFetch'
import { formatReportScore, predicateFor, REPORT_STATES } from '../../../utils/rapor'
import { predicateCounts } from '../../../utils/journey'
import { subjectChange } from '../../../utils/studentProfile'
import { changeText, formatScore } from '../../../utils/trend'
import ReportDocument from '../print/ReportDocument'
import { CopyNotice } from '../print/PrintShell'
import PaperView from './PaperView'

// Rapor digital satu semester (RPT-B07): isi sama dengan rapor cetak, tetapi tiap mapel bisa dibuka untuk membaca
// capaiannya. Memakai ?pratinjau=1, jadi membacanya di layar tidak menerbitkan kode verifikasi.

const VIEWS = [
  { id: 'digital', label: 'Digital', icon: LayoutList },
  { id: 'lembar', label: 'Lembar rapor', icon: FileText },
]
const BARS = ['bg-brand-600', 'bg-sky-500', 'bg-amber-500', 'bg-red-500']

export function ChangeMark({ value }) {
  if (value === null || value === undefined) return null
  const Icon = value > 0 ? ArrowUpRight : value < 0 ? ArrowDownRight : Minus
  const tone = value > 0 ? 'text-brand-700' : value < 0 ? 'text-red-600' : 'text-slate-500'
  return (
    <span className={`inline-flex items-center text-xs font-medium tabular-nums ${tone}`}>
      <Icon className="size-3.5" aria-hidden="true" />
      {changeText(value)}
    </span>
  )
}

function SubjectRow({ subject, change, predicates, open, onToggle }) {
  const predicate = predicateFor(predicates, subject.score)
  const tone = predicate ? Math.min(predicates.indexOf(predicate), BARS.length - 1) : 0
  return (
    <li>
      <button
        type="button"
        onClick={onToggle}
        aria-expanded={open}
        className="grid w-full grid-cols-[minmax(0,1fr)_auto_auto] items-center gap-3 px-3 py-2.5 text-left hover:bg-slate-50 focus-visible:outline-2 focus-visible:-outline-offset-2 focus-visible:outline-brand-600"
      >
        <span className="min-w-0">
          <span className="block text-sm font-medium text-slate-900">{subject.name}</span>
          <span className="mt-1.5 flex items-center gap-2">
            <span className="h-1.5 w-full max-w-56 overflow-hidden rounded-full bg-slate-100">
              <span
                className={`block h-full rounded-full motion-safe:transition-all motion-safe:duration-500 ${BARS[tone]}`}
                style={{ width: `${subject.score ?? 0}%` }}
              />
            </span>
            {predicate && (
              <span className="hidden shrink-0 text-xs text-slate-500 sm:inline">
                {predicate.name}
              </span>
            )}
          </span>
        </span>
        <span className="text-right">
          <span className="block text-lg leading-tight font-bold text-slate-900 tabular-nums">
            {formatReportScore(subject.score)}
          </span>
          <ChangeMark value={change} />
        </span>
        <ChevronDown
          className={`size-4 text-slate-400 motion-safe:transition-transform ${open ? 'rotate-180' : ''}`}
          aria-hidden="true"
        />
      </button>
      {open && (
        <p className="mx-3 mb-3 rounded-lg bg-slate-50 p-3 text-sm leading-relaxed text-slate-700">
          {subject.description || 'Capaian kompetensi mapel ini belum diisi.'}
        </p>
      )}
    </li>
  )
}

// Komposisi predikat semua mapel: satu batang bertumpuk + keterangan berangka.
function PredicateSummary({ counts, total }) {
  if (!counts.length) return null
  if (counts.length === 1)
    return (
      <p className="rounded-xl bg-white px-4 py-3 text-sm text-slate-700 ring-1 ring-slate-200">
        {counts[0].count === total ? 'Semua' : counts[0].count} mapel berpredikat{' '}
        <b className="text-slate-900">{counts[0].name}</b>.
      </p>
    )
  return (
    <div className="rounded-xl bg-white p-4 ring-1 ring-slate-200">
      <div
        className="flex h-3 gap-0.5 overflow-hidden rounded-full bg-slate-100"
        aria-hidden="true"
      >
        {counts.map((c) => (
          <span
            key={c.name}
            className={BARS[Math.min(c.index, BARS.length - 1)]}
            style={{ width: `${(c.count * 100) / total}%` }}
          />
        ))}
      </div>
      <ul className="mt-2.5 flex flex-wrap gap-x-5 gap-y-1 text-sm text-slate-600">
        {counts.map((c) => (
          <li key={c.name} className="flex items-center gap-1.5">
            <span
              className={`size-2.5 rounded-full ${BARS[Math.min(c.index, BARS.length - 1)]}`}
              aria-hidden="true"
            />
            <b className="text-slate-900 tabular-nums">{c.count}</b> mapel {c.name}
          </li>
        ))}
      </ul>
    </div>
  )
}

function Note({ title, children }) {
  return (
    <div className="rounded-xl bg-white p-4 ring-1 ring-slate-200">
      <h4 className="text-sm font-semibold text-slate-900">{title}</h4>
      <div className="mt-1.5 text-sm leading-relaxed text-slate-700">{children}</div>
    </div>
  )
}

/**
 * `report` = satu baris reportTimeline; `load({ class_group, term })` = data cetak satu siswa (mode pratinjau).
 * `showState` = tampilkan status rapor (staf).
 */
export default function DigitalReport({
  report,
  trend,
  load,
  onPrint,
  printLabel,
  printIcon: PrintIcon = Printer,
  showState = true,
}) {
  const { data, error } = useFetch(load, { class_group: report.class_group, term: report.term })
  const [opened, setOpened] = useState(() => new Set())
  const [view, setView] = useState('digital') // digital | lembar
  const student = data?.students[0]
  const subjects = student?.groups.flatMap((g) => g.subjects) ?? []
  const allOpen = subjects.length > 0 && subjects.every((s) => opened.has(s.name))
  const state = REPORT_STATES[report.state] ?? REPORT_STATES.draft
  const official = report.state === 'final'

  const toggle = (name) =>
    setOpened((current) => {
      const next = new Set(current)
      if (!next.delete(name)) next.add(name)
      return next
    })

  if (error) return <Alert type="error">{error}</Alert>
  if (!data)
    return (
      <div className="py-12 text-center text-brand-600">
        <Spinner className="size-8" />
      </div>
    )
  if (!student) return <Alert type="info">Rapor siswa ini tidak ada di rombel tersebut.</Alert>

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h3 className="flex flex-wrap items-center gap-2 text-lg font-bold text-slate-900">
            Semester {report.semester_number}
            {showState && (
              <Badge color={report.archived && official ? 'blue' : state.color}>
                {report.archived && official ? 'Rapor lama' : state.label}
              </Badge>
            )}
          </h3>
          <p className="text-sm text-slate-500">
            {report.class_group_name} · {report.academic_year} {report.semester_label}
            {report.average !== null && ` · rata-rata ${formatScore(report.average)}`}
          </p>
        </div>
        <Button onClick={onPrint} variant={official ? 'primary' : 'secondary'}>
          <PrintIcon className="size-4" aria-hidden="true" />
          {printLabel}
        </Button>
      </div>

      <div className="flex flex-wrap items-center justify-between gap-3">
        <div
          role="group"
          aria-label="Tampilan rapor"
          className="inline-flex rounded-lg bg-white p-0.5 ring-1 ring-slate-200"
        >
          {VIEWS.map(({ id, label, icon: Icon }) => (
            <button
              key={id}
              type="button"
              aria-pressed={view === id}
              onClick={() => setView(id)}
              className={`inline-flex items-center gap-1.5 rounded-md px-3 py-1.5 text-sm font-semibold transition ${
                view === id ? 'bg-brand-600 text-white' : 'text-slate-600 hover:bg-slate-50'
              }`}
            >
              <Icon className="size-4" aria-hidden="true" /> {label}
            </button>
          ))}
        </div>
        {view === 'digital' && (
          <button
            type="button"
            onClick={() => setOpened(allOpen ? new Set() : new Set(subjects.map((s) => s.name)))}
            className="text-sm font-medium text-brand-700 hover:underline"
          >
            {allOpen ? 'Tutup semua capaian' : 'Buka semua capaian'}
          </button>
        )}
      </div>
      {view === 'lembar' ? (
        <>
          <p className="text-sm text-slate-500">
            {data.copy
              ? 'Tekan Simpan Salinan PDF untuk menyimpan atau membagikannya.'
              : 'Pratinjau lembar rapor. QR verifikasi baru muncul saat dibuka di halaman cetak.'}
          </p>
          <PaperView
            template={data.template}
            label={`Lembar rapor semester ${report.semester_number}`}
          >
            {data.copy && <CopyNotice />}
            <ReportDocument data={data} student={student} />
          </PaperView>
        </>
      ) : (
        <>
          <PredicateSummary
            counts={predicateCounts(subjects, data.predicates)}
            total={subjects.length}
          />
          {student.groups.map((group) => (
            <section
              key={group.id}
              className="overflow-hidden rounded-xl bg-white ring-1 ring-slate-200"
            >
              <h4 className="bg-slate-50 px-3 py-2 text-sm font-semibold text-slate-700">
                {group.name}
              </h4>
              <ul className="divide-y divide-slate-100">
                {group.subjects.map((subject) => (
                  <SubjectRow
                    key={subject.name}
                    subject={subject}
                    change={subjectChange(trend, report.key, subject.name)}
                    predicates={data.predicates ?? []}
                    open={opened.has(subject.name)}
                    onToggle={() => toggle(subject.name)}
                  />
                ))}
              </ul>
            </section>
          ))}

          <div className="grid gap-3 md:grid-cols-2">
            <Note title="Ketidakhadiran">
              <dl className="grid grid-cols-3 gap-2 text-center">
                {[
                  ['Sakit', student.sick],
                  ['Izin', student.permit],
                  ['Tanpa ket.', student.absent],
                ].map(([label, days]) => (
                  <div key={label} className="rounded-lg bg-slate-50 py-2">
                    <dd className="text-xl font-bold text-slate-900 tabular-nums">{days}</dd>
                    <dt className="text-xs text-slate-500">{label} (hari)</dt>
                  </div>
                ))}
              </dl>
            </Note>
            <Note title="Catatan wali kelas">{student.homeroom_note || 'Belum ada catatan.'}</Note>
            <Note title="Ekstrakurikuler">
              {student.extras.length ? (
                <ul className="space-y-1.5">
                  {student.extras.map((e) => (
                    <li key={e.name}>
                      <b className="font-semibold text-slate-900">{e.name}</b>
                      {e.description && ` – ${e.description}`}
                    </li>
                  ))}
                </ul>
              ) : (
                'Belum ada ekstrakurikuler.'
              )}
            </Note>
            <Note title="Kokurikuler">
              {student.co_curricular ? (
                <details>
                  <summary className="cursor-pointer text-brand-700">
                    {student.co_curricular.slice(0, 90)}…
                  </summary>
                  <p className="mt-2">{student.co_curricular}</p>
                </details>
              ) : (
                'Belum ada keterangan.'
              )}
            </Note>
          </div>
        </>
      )}
    </div>
  )
}
