import {
  AlarmClock,
  ArrowLeft,
  ArrowRight,
  CalendarDays,
  Eye,
  Hourglass,
  Lock,
  MonitorCheck,
  Radio,
  ShieldCheck,
  UserCheck,
  Users,
  X,
} from 'lucide-react'
import { useEffect, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { assessmentsApi } from '../api/assessments'
import Alert from '../components/Alert'
import Badge from '../components/Badge'
import EmptyState from '../components/EmptyState'
import PageHero from '../components/PageHero'
import SelectField from '../components/SelectField'
import Spinner from '../components/Spinner'
import useFetch from '../hooks/useFetch'
import {
  EMPTY_PROCTOR_FILTERS,
  PHASES,
  clock,
  countPhases,
  countdownText,
  dayKey,
  defaultDay,
  examDays,
  examPhase,
  filterExams,
  groupSessions,
  rowSession,
} from '../utils/proctoringList'
import { subjectStyle } from '../utils/subjectStyles'
import ProctorTab from './guru/ProctorTab'

const REFRESH_MS = 30000
const STORAGE_KEY = 'proctoring-filters'

// Penyaring diingat selama tab terbuka, agar kembali dari panel satu kelas tidak mengulang mencari.
function savedFilters() {
  try {
    return { ...EMPTY_PROCTOR_FILTERS, ...JSON.parse(sessionStorage.getItem(STORAGE_KEY)) }
  } catch {
    return EMPTY_PROCTOR_FILTERS
  }
}

const PHASE_STYLES = {
  live: { icon: Radio, tile: 'bg-brand-600', active: 'ring-brand-600', edge: 'bg-brand-500' },
  upcoming: { icon: Hourglass, tile: 'bg-sky-500', active: 'ring-sky-500', edge: 'bg-sky-400' },
  ended: { icon: Lock, tile: 'bg-slate-500', active: 'ring-slate-500', edge: 'bg-slate-300' },
}

const dayDate = (day) => new Date(`${day}T00:00:00`)
const longDay = (day) =>
  dayDate(day).toLocaleDateString('id-ID', { weekday: 'long', day: 'numeric', month: 'long' })
const options = (values, all) => [
  { value: '', label: all },
  ...values.map((value) => ({ value, label: value })),
]
const unique = (rows, pick) =>
  [...new Set(rows.map(pick).filter(Boolean))].sort((a, b) => a.localeCompare(b, 'id'))

function LiveDot() {
  return (
    <span className="relative flex size-2.5" aria-hidden="true">
      <span className="absolute inline-flex size-full rounded-full bg-brand-500 opacity-75 motion-safe:animate-ping" />
      <span className="relative inline-flex size-2.5 rounded-full bg-brand-600" />
    </span>
  )
}

function DayButton({ day, count, today, selected, onClick }) {
  const date = day && dayDate(day)
  return (
    <button
      type="button"
      onClick={onClick}
      aria-pressed={selected}
      className={`flex min-w-20 shrink-0 flex-col items-center rounded-xl px-3 py-2 transition hover:-translate-y-0.5 ${
        selected
          ? 'bg-brand-600 text-white shadow-md'
          : 'bg-white text-slate-700 shadow-sm ring-1 ring-slate-200 hover:ring-brand-300'
      }`}
    >
      <span className="text-xs font-medium opacity-80">
        {!day
          ? 'Semua'
          : today
            ? 'Hari ini'
            : date.toLocaleDateString('id-ID', { weekday: 'short' })}
      </span>
      <span className="text-lg leading-tight font-bold">
        {day ? date.toLocaleDateString('id-ID', { day: 'numeric', month: 'short' }) : 'Hari'}
      </span>
      <span className="text-xs opacity-80">{count} ujian</span>
    </button>
  )
}

function PhaseButton({ phase, count, selected, onClick }) {
  const style = PHASE_STYLES[phase]
  return (
    <button
      type="button"
      onClick={onClick}
      aria-pressed={selected}
      className={`flex flex-col items-center gap-2 rounded-xl bg-white p-3 text-center shadow-sm transition hover:-translate-y-0.5 hover:shadow-md sm:flex-row sm:p-4 sm:text-left ${
        selected ? `ring-2 ${style.active}` : 'ring-1 ring-slate-200'
      }`}
    >
      <span
        className={`flex size-11 shrink-0 items-center justify-center rounded-xl text-white ${style.tile}`}
      >
        <style.icon className="size-6" aria-hidden="true" />
      </span>
      <span>
        <span className="block text-2xl leading-none font-bold text-slate-900 tabular-nums">
          {count}
        </span>
        <span className="mt-1 block text-xs text-slate-600 sm:text-sm">{PHASES[phase].label}</span>
      </span>
    </button>
  )
}

function Chip({ selected, onClick, children }) {
  return (
    <button
      type="button"
      onClick={onClick}
      aria-pressed={selected}
      className={`inline-flex items-center gap-1.5 rounded-full px-3 py-1.5 text-sm font-medium ring-1 transition ${
        selected
          ? 'bg-brand-600 text-white ring-brand-600'
          : 'bg-white text-slate-700 ring-slate-300 hover:bg-brand-50 hover:ring-brand-300'
      }`}
    >
      {children}
    </button>
  )
}

function ExamCard({ row, now, to }) {
  const phase = examPhase(row, now)
  const { icon: SubjectIcon, tile } = subjectStyle(row.subject_name)
  const remedial = row.phase === 'remedial'
  // Peserta remedial tidak diketahui jumlahnya, jadi bilahnya dibandingkan dengan yang sudah mulai.
  const total = remedial ? row.started : row.student_count
  const working = Math.max(0, row.started - row.submitted)
  const width = (n) => ({ width: `${total ? Math.min(100, (n / total) * 100) : 0}%` })
  return (
    <Link
      to={to}
      className={`group relative flex h-full flex-col overflow-hidden rounded-xl bg-white p-4 pl-5 shadow-sm ring-1 ring-slate-200 transition hover:-translate-y-1 hover:shadow-lg hover:ring-brand-300 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brand-700 ${
        phase === 'ended' ? 'opacity-80 hover:opacity-100' : ''
      }`}
    >
      <span
        className={`absolute inset-y-0 left-0 w-1.5 ${PHASE_STYLES[phase].edge}`}
        aria-hidden="true"
      />
      <span className="flex items-start gap-3">
        <span
          className={`flex size-12 shrink-0 items-center justify-center rounded-xl text-white transition group-hover:scale-110 group-hover:-rotate-6 ${tile}`}
        >
          <SubjectIcon className="size-6" aria-hidden="true" />
        </span>
        <span className="min-w-0 flex-1">
          <span className="block text-lg leading-tight font-bold text-slate-900">
            {row.classroom_name}
          </span>
          <span className="line-clamp-2 text-sm text-slate-600">{row.subject_name}</span>
        </span>
      </span>

      <span className="mt-2 line-clamp-1 text-xs text-slate-500" title={row.title}>
        {row.title}
      </span>
      <span className="mt-2 flex flex-wrap items-center gap-1.5">
        <span
          className={`inline-flex items-center gap-1.5 rounded-full px-2.5 py-0.5 text-xs font-semibold ${
            phase === 'live'
              ? 'bg-brand-50 text-brand-800'
              : phase === 'upcoming'
                ? 'bg-sky-50 text-sky-800'
                : 'bg-slate-100 text-slate-600'
          }`}
        >
          {phase === 'live' && <LiveDot />}
          {countdownText(row, now)}
        </span>
        {remedial && <Badge color="amber">Remedial</Badge>}
        {row.is_proctor && <Badge color="blue">Anda pengawas</Badge>}
      </span>

      <span className="mt-3 block">
        <span className="flex h-2.5 overflow-hidden rounded-full bg-slate-100" aria-hidden="true">
          <span className="bg-brand-500 transition-all" style={width(row.submitted)} />
          <span className="bg-amber-400 transition-all" style={width(working)} />
        </span>
        <span className="mt-1.5 flex flex-wrap gap-x-3 text-xs text-slate-600">
          <span>
            <b className="text-brand-700">{row.submitted}</b> selesai
          </span>
          <span>
            <b className="text-amber-700">{working}</b> belum kumpul
          </span>
          {!remedial && (
            <span>
              <b>{Math.max(0, total - row.started)}</b> belum mulai
            </span>
          )}
        </span>
      </span>

      <span className="mt-auto flex items-end justify-between gap-2 pt-3 text-xs text-slate-500">
        <span className="min-w-0">
          <span className="block">
            {row.opens_at ? `${clock(row.opens_at)}-${clock(row.due_at)}` : 'Tanpa jam buka'}
            {row.duration_minutes ? ` · ${row.duration_minutes} menit` : ''}
          </span>
          <span className="line-clamp-1" title={row.proctor_names.join(', ')}>
            Pengawas: {row.proctor_names.join(', ') || 'belum ditunjuk'}
          </span>
        </span>
        <span className="inline-flex shrink-0 items-center gap-1 text-sm font-semibold text-brand-700">
          Awasi
          <ArrowRight className="size-4 transition group-hover:translate-x-1" aria-hidden="true" />
        </span>
      </span>
    </Link>
  )
}

function ProctoringList({ base }) {
  const { data, error, loading, reload } = useFetch(assessmentsApi.proctoring)
  const [now, setNow] = useState(() => Date.now())
  const [filters, setFilters] = useState(savedFilters)
  // null = belum memilih hari (ikut hari ini); '' = semua hari.
  const [pickedDay, setPickedDay] = useState(null)

  useEffect(() => {
    const tick = setInterval(() => setNow(Date.now()), 1000)
    const refresh = setInterval(() => !document.hidden && reload(), REFRESH_MS)
    return () => {
      clearInterval(tick)
      clearInterval(refresh)
    }
  }, [reload])

  const change = (patch) => {
    const next = { ...filters, ...patch }
    setFilters(next)
    sessionStorage.setItem(STORAGE_KEY, JSON.stringify({ ...next, day: '' }))
  }

  const rows = data ?? []
  const days = examDays(rows, now)
  const day = pickedDay ?? defaultDay(days, now)
  const active = { ...filters, day }
  const ofDay = filterExams(rows, { ...EMPTY_PROCTOR_FILTERS, day }, now)
  const counts = countPhases(filterExams(rows, active, now, 'phase'), now)
  const shown = filterExams(rows, active, now)
  const groups = groupSessions(shown, now)
  const today = filterExams(rows, { ...EMPTY_PROCTOR_FILTERS, day: dayKey(now) }, now)
  const working = today.reduce((sum, r) => sum + Math.max(0, r.started - r.submitted), 0)
  const mineCount = filterExams(rows, { ...active, mine: true }, now).length
  const sessions = unique(ofDay, rowSession)
  const grades = unique(ofDay, (r) => r.grade)
  const filtered = ['phase', 'grade', 'subject', 'session', 'search', 'mine'].some(
    (key) => filters[key],
  )

  const pickDay = (value) => {
    setPickedDay(value)
    // Jam & mapel tiap hari berbeda; pilihan lama akan membuat daftar tampak kosong.
    change({ session: '', subject: '', phase: '' })
  }

  return (
    <div className="space-y-5">
      <PageHero
        title="Pengawasan Ujian"
        description="Pilih kelas yang Anda awasi untuk memantau siswa secara langsung."
        icons={[Eye, MonitorCheck, AlarmClock, Users, ShieldCheck, UserCheck, Radio]}
        centerIcon={ShieldCheck}
        search={{
          value: filters.search,
          onChange: (search) => change({ search }),
          placeholder: 'Cari kelas, mapel, atau pengawas',
        }}
        stats={[
          { icon: CalendarDays, content: `${today.length} ujian hari ini` },
          { icon: Radio, content: `${countPhases(today, now).live} berlangsung` },
          { icon: Users, content: `${working} siswa belum mengumpulkan` },
        ]}
      />
      <Alert type="error">{error}</Alert>

      {loading && !data ? (
        <div className="py-10 text-center text-brand-600">
          <Spinner />
        </div>
      ) : !rows.length ? (
        !error && (
          <EmptyState title="Belum ada asesmen yang bisa Anda awasi">
            <p className="mt-1 text-sm text-slate-500">
              Guru mapel menunjuk pengawas lewat form asesmen (bagian Pengawasan ujian). Hanya
              asesmen yang sudah terbit yang tampil di sini.
            </p>
          </EmptyState>
        )
      ) : (
        <>
          <div className="-mx-1 flex gap-2 overflow-x-auto px-1 py-1" aria-label="Pilih hari ujian">
            {days.map((item) => (
              <DayButton
                key={item.day}
                {...item}
                today={item.day === dayKey(now)}
                selected={day === item.day}
                onClick={() => pickDay(item.day)}
              />
            ))}
            {days.length > 1 && (
              <DayButton
                day=""
                count={rows.length}
                selected={day === ''}
                onClick={() => pickDay('')}
              />
            )}
          </div>

          <div className="grid grid-cols-3 gap-2 sm:gap-3">
            {Object.keys(PHASES).map((phase) => (
              <PhaseButton
                key={phase}
                phase={phase}
                count={counts[phase]}
                selected={filters.phase === phase}
                onClick={() => change({ phase: filters.phase === phase ? '' : phase })}
              />
            ))}
          </div>

          <section
            className="flex flex-wrap items-end gap-x-6 gap-y-3 rounded-xl bg-white p-4 shadow-sm ring-1 ring-slate-200"
            aria-label="Penyaring"
          >
            {sessions.length > 0 && (
              <div>
                <p className="mb-1.5 text-sm font-medium text-slate-700">Sesi</p>
                <div className="flex flex-wrap gap-2">
                  {sessions.map((session) => (
                    <Chip
                      key={session}
                      selected={filters.session === session}
                      onClick={() =>
                        change({ session: filters.session === session ? '' : session })
                      }
                    >
                      {session}
                    </Chip>
                  ))}
                </div>
              </div>
            )}
            {grades.length > 1 && (
              <div>
                <p className="mb-1.5 text-sm font-medium text-slate-700">Tingkat</p>
                <div className="flex flex-wrap gap-2">
                  {grades.map((grade) => (
                    <Chip
                      key={grade}
                      selected={filters.grade === grade}
                      onClick={() => change({ grade: filters.grade === grade ? '' : grade })}
                    >
                      Kelas {grade}
                    </Chip>
                  ))}
                </div>
              </div>
            )}
            <SelectField
              label="Mata pelajaran"
              className="min-w-52 flex-1"
              value={filters.subject}
              onChange={(event) => change({ subject: event.target.value })}
              options={options(
                unique(ofDay, (r) => r.subject_name),
                'Semua mapel',
              )}
            />
            {(mineCount > 0 || filters.mine) && (
              <Chip selected={filters.mine} onClick={() => change({ mine: !filters.mine })}>
                <UserCheck className="size-4" aria-hidden="true" /> Tugas saya ({mineCount})
              </Chip>
            )}
            {filtered && (
              <button
                type="button"
                onClick={() => change(EMPTY_PROCTOR_FILTERS)}
                className="inline-flex items-center gap-1 py-1.5 text-sm font-medium text-red-700 hover:underline"
              >
                <X className="size-4" aria-hidden="true" /> Hapus penyaring
              </button>
            )}
          </section>

          {groups.length ? (
            groups.map((group) => (
              <section key={group.key}>
                <h2 className="mb-3 flex flex-wrap items-center gap-x-2 gap-y-1 text-lg font-semibold text-slate-900">
                  <AlarmClock className="size-5 text-brand-600" aria-hidden="true" />
                  {group.session ? `Sesi ${group.session}` : 'Tanpa jam buka'}
                  <span className="text-sm font-normal text-slate-500">
                    {day === '' && `${longDay(group.day)} · `}
                    {group.rows.length} ujian
                  </span>
                </h2>
                <ul className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
                  {group.rows.map((row) => (
                    <li key={`${row.id}-${row.phase}`}>
                      <ExamCard row={row} now={now} to={`${base}/${row.id}`} />
                    </li>
                  ))}
                </ul>
              </section>
            ))
          ) : (
            <EmptyState title="Tidak ada ujian yang cocok">
              <p className="mt-1 text-sm text-slate-500">
                Ubah kata pencarian atau penyaring, atau pilih hari lain.
              </p>
            </EmptyState>
          )}
        </>
      )}
    </div>
  )
}

/**
 * Menu Pengawasan Ujian (guru & admin): daftar asesmen yang boleh diawasi, lalu panel pengawas satu
 * asesmen. Guru pengawas yang bukan guru mapel hanya punya akses ke panel ini (lihat proctoring.py).
 * `base` = alamat menu, mis. "/guru/pengawasan".
 */
export default function ProctoringPage({ base }) {
  const { id } = useParams()
  if (!id) return <ProctoringList base={base} />
  return (
    <>
      <Link
        to={base}
        className="mb-3 inline-flex items-center gap-1.5 rounded-lg bg-white px-3 py-1.5 text-sm font-medium text-brand-700 shadow-sm ring-1 ring-slate-200 hover:bg-brand-50"
      >
        <ArrowLeft className="size-4" aria-hidden="true" /> Pilih kelas lain
      </Link>
      <ProctorTab key={id} assessment={{ id: Number(id) }} withHeader />
    </>
  )
}
