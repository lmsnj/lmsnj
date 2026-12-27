import { ArrowLeft, ChevronLeft, ChevronRight, CircleAlert, Pencil, Trash2 } from 'lucide-react'
import { useState } from 'react'
import { reportPrintApi, studentsApi } from '../../../api/rapor'
import Alert from '../../../components/Alert'
import Badge from '../../../components/Badge'
import Button from '../../../components/Button'
import EmptyState from '../../../components/EmptyState'
import Spinner from '../../../components/Spinner'
import useFetch from '../../../hooks/useFetch'
import { formatDay, PRINT_VERSIONS, STUDENT_SECTIONS } from '../../../utils/rapor'
import { completeness, highlights, reportTimeline } from '../../../utils/studentProfile'
import { changeText, formatScore } from '../../../utils/trend'
import TrendView from '../trend/TrendView'
import DigitalReport from './DigitalReport'
import BukuIndukSheet from './BukuIndukSheet'
import JourneyChart from './JourneyChart'
import StudentAvatar from './StudentAvatar'

// Profil satu siswa di Buku Induk (RPT-B07): Ringkasan, Rapor digital, Perkembangan nilai, Biodata. Nilai & rapor hanya
// untuk yang berhak (`can_view_grades`), biodata hanya bila dikirim backend. Diberi `key` = id siswa oleh pemanggil.

const nothing = () => Promise.resolve(null)

function Stat({ label, note, children }) {
  return (
    <div>
      <dt className="text-xs text-brand-200">{label}</dt>
      <dd className="text-3xl leading-tight font-bold tabular-nums">{children}</dd>
      <dd className="text-xs text-brand-200">{note}</dd>
    </div>
  )
}

function ChangeNote({ value }) {
  const text = changeText(value)
  if (text === null) return 'semester terakhir'
  return value === 0 ? 'sama seperti sebelumnya' : `${text} dari sebelumnya`
}

function Loading() {
  return (
    <div className="py-12 text-center text-brand-600">
      <Spinner className="size-8" />
    </div>
  )
}

function ScoreList({ title, rows }) {
  if (!rows.length) return null
  return (
    <div>
      <h4 className="mb-1.5 text-sm font-semibold text-slate-900">{title}</h4>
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

function Summary({ student, info, trend, history, canEdit, onEdit }) {
  const { strong, weak } = highlights(trend)
  return (
    <div className="space-y-5">
      {strong.length > 0 && (
        <section className="grid gap-5 rounded-xl bg-white p-4 ring-1 ring-slate-200 sm:grid-cols-2">
          <ScoreList title="Nilai tertinggi" rows={strong} />
          <ScoreList title="Nilai terendah" rows={weak} />
        </section>
      )}
      {info && info.missing.length > 0 && (
        <section className="rounded-xl bg-amber-50 p-4 ring-1 ring-amber-200">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h3 className="flex items-center gap-2 text-sm font-semibold text-amber-900">
              <CircleAlert className="size-4" aria-hidden="true" />
              {info.missing.length} data belum diisi
            </h3>
            {canEdit && (
              <Button size="sm" variant="secondary" onClick={() => onEdit(student)}>
                Lengkapi
              </Button>
            )}
          </div>
          <p className="mt-1.5 text-sm text-amber-900">{info.missing.join(', ')}</p>
        </section>
      )}
      {history?.length > 0 && (
        <section>
          <h3 className="mb-2 font-semibold text-slate-900">Riwayat kelas</h3>
          <ol className="space-y-2 border-l-2 border-brand-200 pl-4">
            {history.map((h) => (
              <li key={h.class_group} className="text-sm">
                <b className="font-semibold text-slate-900">{h.name}</b>
                <span className="text-slate-500">
                  {' '}
                  · {h.academic_year}
                  {h.number ? ` · No. ${h.number}` : ''}
                </span>
              </li>
            ))}
          </ol>
        </section>
      )}
    </div>
  )
}

function Biodata({ student }) {
  const show = ([name, , type]) => {
    const value = student[name]
    if (value === null || value === undefined || value === '') return null
    if (type === 'date') return formatDay(value)
    if (type === 'gender') return value === 'L' ? 'Laki-laki' : 'Perempuan'
    return String(value)
  }
  return (
    <div className="space-y-4">
      {STUDENT_SECTIONS.map((section) => (
        <section key={section.title} className="rounded-xl bg-white p-4 ring-1 ring-slate-200">
          <h3 className="mb-3 font-semibold text-slate-900">{section.title}</h3>
          <dl className="grid gap-x-6 gap-y-3 sm:grid-cols-2">
            {section.fields.map((field) => {
              const value = show(field)
              return (
                <div key={field[0]} className={field[2] === 'textarea' ? 'sm:col-span-2' : ''}>
                  <dt className="text-xs text-slate-500">{field[1]}</dt>
                  <dd className={`text-sm ${value ? 'text-slate-900' : 'text-slate-400 italic'}`}>
                    {value ?? 'Belum diisi'}
                  </dd>
                </div>
              )
            })}
          </dl>
        </section>
      ))}
    </div>
  )
}

export default function StudentProfile({
  student,
  canEdit,
  previous,
  next,
  onSelect,
  onBack,
  onEdit,
  onRemove,
  initialTab,
  onTab,
  myGroups,
}) {
  const grades = student.can_view_grades
  const personal = 'birth_date' in student
  const tabs = [
    { id: 'ringkasan', label: 'Ringkasan' },
    ...(grades
      ? [
          { id: 'rapor', label: 'Rapor' },
          { id: 'perkembangan', label: 'Perkembangan' },
        ]
      : []),
    ...(personal ? [{ id: 'biodata', label: 'Biodata' }] : []),
    ...(personal ? [{ id: 'lembar', label: 'Lembar Buku Induk' }] : []),
  ]
  const tab = tabs.some((t) => t.id === initialTab) ? initialTab : 'ringkasan'
  const [reportKey, setReportKey] = useState('')
  const [versi, setVersi] = useState('resmi')
  const detail = useFetch(studentsApi.get, student.id)
  const trend = useFetch(grades ? studentsApi.trend : nothing, { id: student.id, versi: 'resmi' })
  const pure = useFetch(versi === 'murni' && grades ? studentsApi.trend : nothing, {
    id: student.id,
    versi,
  })
  const list = useFetch(grades ? studentsApi.reports : nothing, student.id)
  const reports = reportTimeline(list.data, trend.data)
  const readable = reports.filter((r) => r.can_open)
  const report = readable.find((r) => r.key === reportKey) ?? readable.at(-1)
  const info = completeness(student)
  const shownTrend = versi === 'murni' ? pure : trend
  const waiting = grades && (trend.loading || list.loading) && !(trend.error || list.error)

  // Rombel terbaru yang lembar buku induknya boleh dibuka pengguna ini
  const sheetGroup = detail.data?.history.find((h) => canEdit || myGroups.has(h.class_group))
  const last = trend.data?.semesters.at(-1)
  const openReport = (key) => {
    setReportKey(key)
    onTab('rapor')
  }

  let body
  if (tab === 'lembar')
    body = sheetGroup ? (
      <BukuIndukSheet classGroup={sheetGroup.class_group} studentId={student.id} />
    ) : detail.data ? (
      <EmptyState title="Lembar belum tersedia">
        Siswa ini belum tercatat di rombel yang boleh Anda buka.
      </EmptyState>
    ) : (
      <Loading />
    )
  else if (tab === 'biodata') body = <Biodata student={detail.data ?? student} />
  else if (waiting) body = <Loading />
  else if (tab === 'ringkasan')
    body = (
      <Summary
        student={student}
        info={info}
        trend={trend.data}
        history={detail.data?.history}
        canEdit={canEdit}
        onEdit={onEdit}
      />
    )
  else if (tab === 'rapor')
    body = report ? (
      <div className="space-y-5">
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
      </div>
    ) : (
      <EmptyState title={reports.length ? 'Rapor tidak bisa dibuka' : 'Belum ada rapor'}>
        {reports.length
          ? 'Rapor siswa ini hanya untuk wali kelas rombelnya, pimpinan, dan admin.'
          : 'Nilai rapor siswa ini belum diisi atau belum diimpor.'}
      </EmptyState>
    )
  else
    body = (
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
        <Alert type="error">{shownTrend.error}</Alert>
        {shownTrend.data ? <TrendView data={shownTrend.data} /> : !shownTrend.error && <Loading />}
      </div>
    )

  return (
    <article className="overflow-hidden rounded-2xl bg-surface shadow-sm ring-1 ring-slate-200">
      <header className="bg-brand-900 px-4 pt-4 text-white sm:px-6 sm:pt-5">
        <div className="mb-3 flex items-center justify-between gap-2">
          <button
            type="button"
            onClick={onBack}
            className="inline-flex items-center gap-1.5 rounded-lg px-2 py-1.5 text-sm font-medium hover:bg-white/10 xl:hidden"
          >
            <ArrowLeft className="size-4" aria-hidden="true" /> Daftar siswa
          </button>
          <div className="ml-auto flex items-center gap-1">
            {[
              [previous, ChevronLeft, 'Siswa sebelumnya'],
              [next, ChevronRight, 'Siswa berikutnya'],
            ].map(([target, Icon, label]) => (
              <button
                key={label}
                type="button"
                disabled={!target}
                onClick={() => onSelect(target)}
                aria-label={label}
                title={target ? `${label}: ${target.full_name}` : label}
                className="rounded-lg p-2 hover:bg-white/10 disabled:opacity-40"
              >
                <Icon className="size-5" aria-hidden="true" />
              </button>
            ))}
            {canEdit && (
              <>
                <button
                  type="button"
                  onClick={() => onEdit(student)}
                  className="inline-flex items-center gap-1.5 rounded-lg px-2.5 py-2 text-sm font-medium hover:bg-white/10"
                >
                  <Pencil className="size-4" aria-hidden="true" /> Ubah
                </button>
                <button
                  type="button"
                  onClick={() => onRemove(student)}
                  aria-label={`Hapus ${student.full_name}`}
                  title="Hapus dari buku induk"
                  className="rounded-lg p-2 hover:bg-white/10"
                >
                  <Trash2 className="size-4" aria-hidden="true" />
                </button>
              </>
            )}
          </div>
        </div>
        <div className="flex flex-wrap items-center gap-x-6 gap-y-4">
          <div className="flex min-w-0 flex-1 basis-80 items-center gap-4">
            <StudentAvatar
              student={student}
              className="size-20 text-2xl ring-4 ring-white/15 sm:size-24 sm:text-3xl"
            />
            <div className="min-w-0">
              <h2 className="text-xl font-bold text-balance sm:text-2xl">{student.full_name}</h2>
              <p className="mt-0.5 text-sm text-brand-100">
                {student.class_group_name || 'Belum di rombel'}
              </p>
              <p className="flex flex-wrap gap-x-4 text-sm text-brand-200 tabular-nums">
                <span className="whitespace-nowrap">No. induk {student.nis || 'belum diisi'}</span>
                <span className="whitespace-nowrap">NISN {student.nisn || 'belum diisi'}</span>
              </p>
              <div className="mt-2 flex flex-wrap items-center gap-2">
                <Badge color={student.status === 'aktif' ? 'green' : 'gray'}>
                  {student.status_label}
                </Badge>
                {student.left_date && (
                  <span className="text-xs text-brand-100">
                    sejak {formatDay(student.left_date)}
                  </span>
                )}
                {personal && !student.user && <Badge color="amber">Belum punya akun LMS</Badge>}
              </div>
            </div>
          </div>
          <dl className="flex gap-6">
            {last && (
              <Stat label="Rata-rata" note={<ChangeNote value={trend.data.summary.change} />}>
                {formatScore(last.average)}
              </Stat>
            )}
            {last?.rank && (
              <Stat label="Peringkat" note={`dari ${last.class_size} siswa`}>
                {last.rank}
              </Stat>
            )}
            {info && (
              <Stat
                label="Biodata"
                note={info.missing.length ? `${info.missing.length} belum diisi` : 'lengkap'}
              >
                {info.percent}%
              </Stat>
            )}
          </dl>
        </div>
        {reports.length > 0 && !waiting && (
          <div className="mt-3">
            <JourneyChart
              reports={reports}
              active={tab === 'rapor' ? report?.key : undefined}
              onOpen={openReport}
            />
          </div>
        )}
        <div role="tablist" className="mt-4 flex gap-1 overflow-x-auto [scrollbar-width:none]">
          {tabs.map((t) => (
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
        <Alert type="error">{detail.error || trend.error || list.error}</Alert>
        {body}
      </div>
    </article>
  )
}
