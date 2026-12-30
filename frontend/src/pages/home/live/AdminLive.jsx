import {
  Activity,
  BookOpen,
  ChartColumn,
  ChevronRight,
  CircleCheck,
  ClipboardList,
  GraduationCap,
  Library,
  ListChecks,
  School,
  UserCog,
} from 'lucide-react'
import { useState } from 'react'
import { Link } from 'react-router-dom'
import Badge from '../../../components/Badge'
import ChartCard from '../../../components/charts/ChartCard'
import ColumnChart from '../../../components/charts/ColumnChart'
import { DashboardState, StatCard } from '../../../components/Dashboard'
import AttendanceToday from '../../../components/home/live/AttendanceToday'
import ClassBoard from '../../../components/home/live/ClassBoard'
import LiveAnnouncements from '../../../components/home/live/LiveAnnouncements'
import LiveCard, { Chips, LiveEmpty } from '../../../components/home/live/LiveCard'
import LiveHero from '../../../components/home/live/LiveHero'
import QuickLinks from '../../../components/home/live/QuickLinks'
import Ring from '../../../components/home/live/Ring'
import SetupGuide from '../../../components/home/live/SetupGuide'
import useLiveHome from '../../../hooks/useLiveHome'
import useServerClock from '../../../hooks/useServerClock'
import { ROLES } from '../../../utils/constants'
import { boardAt, clockText, percentOf, secondsOfDay, setupSteps } from '../../../utils/liveHome'
import { formatNumber, shortWeekLabel, weekLabel } from '../../../utils/statistics'
import { dueLabel } from '../../../utils/tasks'
import { ATTENTION } from '../attention'
import { HOME_CARDS } from '../cards'
import { cardShortcuts } from './shortcuts'

const REFRESH_MS = 2 * 60 * 1000

function SchoolNow({ classrooms, attendance, offset }) {
  const now = secondsOfDay(useServerClock(offset))
  const active = boardAt(classrooms, now).filter((item) => item.lesson).length
  return (
    <div>
      <p className="flex items-center justify-between text-xs font-bold tracking-wide uppercase">
        Sekolah saat ini
        <span className="text-lg tabular-nums">{clockText(now)}</span>
      </p>
      <div className="mt-3 flex items-center gap-4">
        <Ring
          percent={percentOf(active, classrooms.length)}
          label={`${active} dari ${classrooms.length} kelas sedang belajar`}
          className="size-24"
          track="stroke-white/20"
          bar="stroke-accent-light"
        >
          <span className="text-xl font-extrabold tabular-nums">
            {active}/{classrooms.length}
          </span>
        </Ring>
        <div>
          <p className="text-lg leading-snug font-bold">
            {!classrooms.length
              ? 'Belum ada kelas'
              : active
                ? 'kelas sedang belajar'
                : 'Tidak ada kelas yang sedang belajar'}
          </p>
          <p className="mt-1 text-sm text-brand-100">
            {attendance?.rate == null
              ? 'Presensi hari ini belum diisi'
              : `Kehadiran hari ini ${formatNumber(attendance.rate)}%`}
          </p>
        </div>
      </div>
    </div>
  )
}

const CHARTS = [
  { id: 'attendance', label: 'Kehadiran' },
  { id: 'submissions', label: 'Pengumpulan tugas' },
]

function TrendChart({ submissions, attendance }) {
  const [kind, setKind] = useState('attendance')
  const isAttendance = kind === 'attendance'
  const items = (isAttendance ? attendance : submissions).map((row) => ({
    key: row.week_start,
    label: `Minggu ${weekLabel(row.week_start)}`,
    axisLabel: shortWeekLabel(row.week_start),
    value: isAttendance ? row.rate : row.count,
    detail: isAttendance && row.recorded ? `${row.present} dari ${row.recorded} hadir` : undefined,
  }))
  const format = (value) => (isAttendance ? `${formatNumber(value)}%` : formatNumber(value))
  return (
    <ChartCard
      title="Tren 8 minggu"
      description={
        isAttendance ? 'Persentase siswa hadir per minggu' : 'Jumlah tugas terkumpul per minggu'
      }
      icon={ChartColumn}
      table={{
        columns: ['Minggu', isAttendance ? 'Kehadiran' : 'Pengumpulan'],
        rows: items.map((item) => [item.label, item.value == null ? '–' : format(item.value)]),
      }}
    >
      <div className="mb-3">
        <Chips label="Pilih grafik" options={CHARTS} value={kind} onChange={setKind} />
      </div>
      <ColumnChart
        key={kind}
        items={items}
        max={isAttendance ? 100 : undefined}
        format={format}
        label={CHARTS.find((chart) => chart.id === kind).label}
      />
    </ChartCard>
  )
}

function Attention({ attention }) {
  const issues = ATTENTION.filter((item) => attention[item.key] > 0)
  const done = ATTENTION.length - issues.length
  return (
    <LiveCard
      title="Kelengkapan data"
      icon={ListChecks}
      action={
        <span className="text-sm font-semibold text-slate-600 tabular-nums">
          {done} dari {ATTENTION.length} beres
        </span>
      }
    >
      <ul className="space-y-2">
        {issues.map((item) => (
          <li key={item.key}>
            <Link
              to={item.to}
              className="group flex items-center gap-3 rounded-xl bg-amber-50 p-3 ring-1 ring-amber-200 transition hover:bg-amber-100 focus-visible:outline-2 focus-visible:outline-brand-600"
            >
              <span className="min-w-8 text-center text-xl font-extrabold text-amber-800 tabular-nums">
                {attention[item.key]}
              </span>
              <span className="flex-1 text-sm text-slate-800">{item.label}</span>
              <ChevronRight
                className="size-5 text-amber-700 transition motion-safe:group-hover:translate-x-0.5"
                aria-hidden="true"
              />
            </Link>
          </li>
        ))}
        {ATTENTION.filter((item) => !attention[item.key]).map((item) => (
          <li key={item.key} className="flex items-center gap-3 px-3 py-1.5 text-sm text-slate-600">
            <CircleCheck className="size-5 shrink-0 text-ok-600" aria-hidden="true" />
            {item.done}
          </li>
        ))}
      </ul>
    </LiveCard>
  )
}

const ACTIVITY_KINDS = {
  task: { label: 'Tugas', icon: ClipboardList, tone: 'bg-sky-100 text-sky-800' },
  material: { label: 'Materi', icon: BookOpen, tone: 'bg-brand-100 text-brand-800' },
}

function RecentActivity({ items }) {
  const [kind, setKind] = useState('all')
  const rows = items.filter((item) => kind === 'all' || item.type === kind)
  return (
    <LiveCard
      title="Aktivitas guru"
      icon={Activity}
      action={
        <Chips
          label="Saring aktivitas"
          options={[
            { id: 'all', label: 'Semua' },
            { id: 'material', label: 'Materi' },
            { id: 'task', label: 'Tugas' },
          ]}
          value={kind}
          onChange={setKind}
        />
      }
    >
      {rows.length === 0 ? (
        <LiveEmpty icon={Activity}>Belum ada materi atau tugas baru.</LiveEmpty>
      ) : (
        <ul key={kind} className="divide-y divide-slate-100 motion-safe:animate-menu-in">
          {rows.map((item) => {
            const style = ACTIVITY_KINDS[item.type]
            return (
              <li key={`${item.type}-${item.id}`} className="flex items-center gap-3 py-2.5">
                <span
                  className={`flex size-9 shrink-0 items-center justify-center rounded-lg ${style.tone}`}
                >
                  <style.icon className="size-5" aria-hidden="true" />
                </span>
                <span className="min-w-0 flex-1">
                  <span className="block truncate text-sm font-semibold text-slate-900">
                    {item.title}
                  </span>
                  <span className="block truncate text-xs text-slate-600">
                    {item.created_by ?? 'Guru'} · {item.subject_name} · {item.classroom_name}
                  </span>
                </span>
                <span className="shrink-0 text-right text-xs text-slate-500">
                  {!item.is_published && <Badge color="amber">Draf</Badge>}
                  <span className="block">{dueLabel(item.created_at)}</span>
                </span>
              </li>
            )
          })}
        </ul>
      )}
    </LiveCard>
  )
}

export default function AdminLive() {
  const { data, live, ready, error } = useLiveHome(REFRESH_MS)
  return (
    <DashboardState loading={!ready} error={error}>
      {ready && <AdminContent data={data} live={live} />}
    </DashboardState>
  )
}

function AdminContent({ data, live }) {
  const { stats, attention } = data
  const firstIssue = ATTENTION.find((item) => attention[item.key] > 0)
  const steps = setupSteps(stats, live.has_timetable)
  const nextStep = steps.find((step) => !step.done)
  // Sekolah baru: arahkan ke langkah persiapan; peringatan kelengkapan belum berarti apa-apa.
  const isNew = steps.some((step) => !step.done && step.id !== 'timetable')
  const focus = isNew
    ? {
        text: `Langkah berikutnya untuk menyiapkan sekolah: ${nextStep.label.toLowerCase()}.`,
        label: nextStep.label,
        to: nextStep.to,
      }
    : firstIssue
      ? {
          text: `${attention[firstIssue.key]} ${firstIssue.label}.`,
          label: 'Bereskan sekarang',
          to: firstIssue.to,
        }
      : { text: 'Data sekolah sudah lengkap.', label: 'Lihat statistik', to: '/admin/statistik' }
  const figures = [
    { label: 'Siswa aktif', icon: GraduationCap, tone: 'brand', value: stats.students, to: '/admin/pengguna' },
    { label: 'Guru aktif', icon: UserCog, tone: 'blue', value: stats.teachers, to: '/admin/pengguna' },
    { label: 'Kelas', icon: School, tone: 'amber', value: stats.classrooms, to: '/admin/kelas' },
    { label: 'Mapel', icon: Library, tone: 'violet', value: stats.subjects, to: '/admin/mapel' },
  ] // prettier-ignore
  return (
    <div className="space-y-5 lg:space-y-6">
      <LiveHero subtitle={data.academic_year && `Tahun ajaran ${data.academic_year}`} focus={focus}>
        <SchoolNow
          classrooms={live.classrooms}
          attendance={live.attendance_today}
          offset={live.offset}
        />
      </LiveHero>
      {nextStep && <SetupGuide steps={steps} />}
      <QuickLinks links={cardShortcuts(HOME_CARDS[ROLES.ADMIN])} />
      <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 xl:grid-cols-4">
        {figures.map((figure) => (
          <StatCard key={figure.label} {...figure} value={formatNumber(figure.value)} />
        ))}
      </div>
      <div className="grid gap-5 lg:gap-6 xl:grid-cols-3">
        <ClassBoard
          classrooms={live.classrooms}
          hasTimetable={live.has_timetable}
          offset={live.offset}
          className="xl:col-span-2"
        />
        <AttendanceToday data={live.attendance_today} />
      </div>
      <div className="grid gap-5 lg:grid-cols-2 lg:gap-6">
        <TrendChart
          submissions={data.trends.submissions_by_week}
          attendance={live.attendance_by_week}
        />
        {!isNew && <Attention attention={attention} />}
        <RecentActivity items={data.recent_activity} />
        <LiveAnnouncements />
      </div>
    </div>
  )
}
