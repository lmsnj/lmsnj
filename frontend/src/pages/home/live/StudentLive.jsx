import { ChartColumn, GraduationCap, Layers } from 'lucide-react'
import { useContext } from 'react'
import { Link } from 'react-router-dom'
import { DashboardState } from '../../../components/Dashboard'
import EmptyState from '../../../components/EmptyState'
import LiveAnnouncements from '../../../components/home/live/LiveAnnouncements'
import LiveCard, { LiveEmpty } from '../../../components/home/live/LiveCard'
import LiveHero from '../../../components/home/live/LiveHero'
import MissionList from '../../../components/home/live/MissionList'
import NowCard from '../../../components/home/live/NowCard'
import QuickLinks from '../../../components/home/live/QuickLinks'
import Ring from '../../../components/home/live/Ring'
import WeekAgenda from '../../../components/home/live/WeekAgenda'
import MediaSpotlight from '../../../components/home/MediaSpotlight'
import { SettingsContext } from '../../../context/settings-context'
import useLiveHome from '../../../hooks/useLiveHome'
import { ROLES } from '../../../utils/constants'
import { buildMissions, MISSION_KINDS, percentOf } from '../../../utils/liveHome'
import { formatNumber } from '../../../utils/statistics'
import { dueLabel, formatScore } from '../../../utils/tasks'

const REFRESH_MS = 10 * 60 * 1000
// Pintasan diambil dari menu siswa, jadi nama & fitur yang dimatikan selalu mengikuti sidebar.
const SHORTCUTS = [
  '/siswa/mapel',
  '/siswa/materi',
  '/siswa/tugas',
  '/siswa/asesmen',
  '/siswa/nilai',
  '/siswa/presensi',
  '/siswa/jadwal',
  '/obrolan',
]

function shortcutsFrom(nav) {
  const items = (nav?.groups ?? []).flatMap((group) =>
    group.items.map((item) => ({ ...item, color: group.color })),
  )
  return SHORTCUTS.map((to) => items.find((item) => item.to === to)).filter(Boolean)
}

function focusOf(mission) {
  if (!mission) return { text: 'Semua misi sudah tuntas. Waktunya mengulang materi favoritmu!' }
  const due = mission.at
    ? `, ${mission.late ? 'terlambat, ' : ''}tenggat ${dueLabel(mission.at)}`
    : ''
  return {
    text: `${MISSION_KINDS[mission.kind]} ${mission.subject}: ${mission.title}${due}.`,
    label: `${mission.action} sekarang`,
    to: mission.to,
  }
}

function SubjectProgress({ subjects, className }) {
  const rows = subjects.filter((subject) => subject.total > 0)
  return (
    <LiveCard title="Progres tiap mapel" icon={Layers} className={className}>
      {rows.length === 0 ? (
        <LiveEmpty icon={Layers}>Progres tampil setelah guru menerbitkan materi.</LiveEmpty>
      ) : (
        <ul className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
          {rows.map((subject) => {
            const percent = percentOf(subject.done, subject.total)
            return (
              <li key={subject.teaching_assignment}>
                <Link
                  to={`/siswa/mapel/${subject.teaching_assignment}?tab=materi`}
                  className="flex h-full items-center gap-3 rounded-xl p-3 ring-1 ring-slate-200 transition hover:bg-brand-50 hover:ring-brand-300 focus-visible:outline-2 focus-visible:outline-brand-600"
                >
                  <Ring percent={percent} label={`${percent}% materi tuntas`}>
                    <span className="text-xs font-extrabold text-slate-900 tabular-nums">
                      {percent}%
                    </span>
                  </Ring>
                  <span className="min-w-0 flex-1">
                    <span className="line-clamp-2 text-sm font-bold text-slate-900">
                      {subject.subject_name}
                    </span>
                    <span className="block text-xs text-slate-600">
                      {subject.done} dari {subject.total} materi tuntas
                    </span>
                    {subject.next && (
                      <span className="mt-0.5 block truncate text-xs font-semibold text-brand-700">
                        Berikutnya: {subject.next.title}
                      </span>
                    )}
                  </span>
                </Link>
              </li>
            )
          })}
        </ul>
      )}
    </LiveCard>
  )
}

function Results({ data, attendanceRate, className }) {
  const facts = [
    { label: 'Rata-rata nilai', value: formatScore(data.stats.average) ?? '–', to: '/siswa/nilai' },
    {
      label: 'Kehadiran',
      value: attendanceRate == null ? '–' : `${formatNumber(attendanceRate)}%`,
      to: '/siswa/presensi',
    },
  ]
  return (
    <LiveCard title="Hasil belajarmu" icon={ChartColumn} className={className}>
      <div className="grid grid-cols-2 gap-3">
        {facts.map((fact) => (
          <Link
            key={fact.label}
            to={fact.to}
            className="rounded-xl bg-slate-50 p-3 transition hover:bg-brand-50 focus-visible:outline-2 focus-visible:outline-brand-600"
          >
            <span className="block text-2xl font-extrabold text-slate-900">{fact.value}</span>
            <span className="text-xs text-slate-600">{fact.label}</span>
          </Link>
        ))}
      </div>
      <h3 className="mt-4 mb-2 text-sm font-bold text-slate-900">Nilai tugas terbaru</h3>
      {data.recent_grades.length === 0 ? (
        <LiveEmpty icon={GraduationCap}>Belum ada tugas yang dinilai.</LiveEmpty>
      ) : (
        <ul className="space-y-3">
          {data.recent_grades.map((grade) => (
            <li key={grade.task_id}>
              <Link to={`/siswa/tugas/${grade.task_id}`} className="group block">
                <span className="flex items-baseline justify-between gap-3 text-sm">
                  <span className="truncate font-medium text-slate-800 group-hover:underline">
                    {grade.task_title}
                  </span>
                  <span className="shrink-0 font-bold text-slate-900 tabular-nums">
                    {formatScore(grade.score)}
                    <span className="font-normal text-slate-500">/{grade.max_score}</span>
                  </span>
                </span>
                <span className="mt-1 block h-2 overflow-hidden rounded-full bg-slate-100">
                  <span
                    className="block h-full rounded-full bg-brand-600"
                    style={{ width: `${percentOf(grade.score, grade.max_score)}%` }}
                  />
                </span>
              </Link>
            </li>
          ))}
        </ul>
      )}
    </LiveCard>
  )
}

export default function StudentLive() {
  const { data, live, ready, error } = useLiveHome(REFRESH_MS)
  const nav = useContext(SettingsContext)?.nav
  return (
    <DashboardState loading={!ready} error={error}>
      {ready && !data.classroom_name && (
        <EmptyState title="Anda belum terdaftar di kelas mana pun">
          Hubungi admin sekolah agar dimasukkan ke kelas Anda.
        </EmptyState>
      )}
      {ready && data.classroom_name && (
        <StudentContent data={data} live={live} shortcuts={shortcutsFrom(nav)} />
      )}
    </DashboardState>
  )
}

function StudentContent({ data, live, shortcuts }) {
  const missions = buildMissions(live, data.pending_tasks)
  return (
    <div className="space-y-5 lg:space-y-6">
      <LiveHero subtitle={`Kelas ${data.classroom_name}`} focus={focusOf(missions[0])}>
        <NowCard
          lessons={live.days[0].lessons}
          hasTimetable={live.has_timetable}
          offset={live.offset}
          who={(lesson) => lesson.teachers.join(', ')}
        />
      </LiveHero>
      <QuickLinks links={shortcuts} />
      <div className="grid gap-5 lg:grid-cols-2 lg:gap-6">
        <MissionList missions={missions} doneToday={live.done_today} />
        <WeekAgenda days={live.days} role={ROLES.STUDENT} offset={live.offset} />
      </div>
      <SubjectProgress subjects={live.subjects} />
      <MediaSpotlight />
      <div className="grid gap-5 lg:grid-cols-2 lg:gap-6">
        <Results data={data} attendanceRate={live.attendance_rate} />
        <LiveAnnouncements />
      </div>
    </div>
  )
}
