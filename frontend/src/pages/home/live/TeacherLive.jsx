import { Inbox, School, Star } from 'lucide-react'
import { useState } from 'react'
import { Link } from 'react-router-dom'
import Badge from '../../../components/Badge'
import { DashboardState } from '../../../components/Dashboard'
import LiveAnnouncements from '../../../components/home/live/LiveAnnouncements'
import LiveCard, { Chips, LiveEmpty } from '../../../components/home/live/LiveCard'
import LiveHero from '../../../components/home/live/LiveHero'
import NowCard from '../../../components/home/live/NowCard'
import QuickLinks from '../../../components/home/live/QuickLinks'
import WeekAgenda from '../../../components/home/live/WeekAgenda'
import ProgressBar from '../../../components/ProgressBar'
import SubjectIcon from '../../../components/SubjectIcon'
import useLiveHome from '../../../hooks/useLiveHome'
import { ROLES } from '../../../utils/constants'
import { missingAttendance, secondsOfDay } from '../../../utils/liveHome'
import { dueLabel } from '../../../utils/tasks'
import { HOME_CARDS } from '../cards'
import { cardShortcuts } from './shortcuts'

const REFRESH_MS = 5 * 60 * 1000
const CLASS_LIMIT = 6
const QUEUE_LIMIT = 5

// Satu langkah terpenting guru: presensi yang belum diisi, lalu jawaban yang menunggu dinilai.
function focusOf(data, live) {
  const missing = missingAttendance(
    live.days[0].lessons,
    secondsOfDay(new Date(live.server_time).getTime()),
  )
  if (missing.length) {
    const lesson = missing[missing.length - 1]
    return {
      text: `Presensi ${lesson.subject_name} di ${lesson.classrooms.join(', ')} hari ini belum diisi.`,
      label: 'Isi presensi',
      to: `/guru/kelas/${lesson.teaching_assignment}?tab=presensi`,
    }
  }
  if (data.stats.to_grade) {
    return {
      text: `${data.stats.to_grade} jawaban siswa menunggu dinilai.`,
      label: 'Mulai menilai',
      to: '/guru/tugas?filter=perlu-dinilai',
    }
  }
  return {
    text: 'Semua jawaban sudah dinilai.',
    label: 'Bagikan materi baru',
    to: '/guru/materi?baru=1',
  }
}

function GradeQueue({ items, total }) {
  const [classroom, setClassroom] = useState('all')
  const names = [...new Set(items.map((item) => item.classroom_name))]
  // Kelas yang dipilih bisa habis dinilai saat data disegarkan.
  const active = names.includes(classroom) ? classroom : 'all'
  const rows = items.filter((item) => active === 'all' || item.classroom_name === active)
  return (
    <LiveCard
      title="Antrean penilaian"
      icon={Star}
      action={
        total > 0 && (
          <Link
            to="/guru/tugas?filter=perlu-dinilai"
            className="text-sm font-semibold text-brand-700 hover:underline"
          >
            Semua ({total})
          </Link>
        )
      }
    >
      {items.length === 0 ? (
        <LiveEmpty icon={Inbox}>Tidak ada jawaban yang menunggu dinilai.</LiveEmpty>
      ) : (
        <>
          {names.length > 1 && (
            <Chips
              label="Saring kelas"
              options={[
                { id: 'all', label: 'Semua kelas' },
                ...names.map((name) => ({ id: name, label: name })),
              ]}
              value={active}
              onChange={setClassroom}
            />
          )}
          <ul key={active} className="mt-3 space-y-2 motion-safe:animate-menu-in">
            {rows.slice(0, QUEUE_LIMIT).map((item) => (
              <li key={item.submission_id}>
                <Link
                  to={`/guru/tugas/${item.task_id}`}
                  className="flex items-center gap-3 rounded-xl p-3 ring-1 ring-slate-200 transition hover:bg-brand-50 hover:ring-brand-300 focus-visible:outline-2 focus-visible:outline-brand-600"
                >
                  <SubjectIcon name={item.subject_name} size="md" />
                  <span className="min-w-0 flex-1">
                    <span className="block truncate text-sm font-bold text-slate-900">
                      {item.student_name}
                    </span>
                    <span className="block truncate text-xs text-slate-600">
                      {item.task_title} · {item.classroom_name}
                    </span>
                  </span>
                  <span className="shrink-0 text-right text-xs text-slate-500">
                    {item.is_late && <Badge color="amber">Terlambat</Badge>}
                    <span className="block">{dueLabel(item.submitted_at)}</span>
                  </span>
                </Link>
              </li>
            ))}
          </ul>
        </>
      )}
    </LiveCard>
  )
}

function MyClasses({ assignments, classes }) {
  const [showAll, setShowAll] = useState(false)
  const shown = showAll ? assignments : assignments.slice(0, CLASS_LIMIT)
  return (
    <LiveCard title="Kelas saya" icon={School}>
      {assignments.length === 0 ? (
        <LiveEmpty icon={School}>
          Anda belum terdaftar sebagai pengampu. Hubungi admin sekolah.
        </LiveEmpty>
      ) : (
        <ul className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
          {shown.map((item) => {
            const progress = classes[item.id]
            return (
              <li key={item.id}>
                <Link
                  to={`/guru/kelas/${item.id}`}
                  className="block h-full rounded-xl p-3 ring-1 ring-slate-200 transition hover:bg-brand-50 hover:ring-brand-300 focus-visible:outline-2 focus-visible:outline-brand-600"
                >
                  <span className="flex items-center gap-3">
                    <SubjectIcon name={item.subject_name} size="md" />
                    <span className="min-w-0">
                      <span className="block truncate text-sm font-bold text-slate-900">
                        {item.classroom_name}
                      </span>
                      <span className="block truncate text-xs text-slate-600">
                        {item.subject_name} · {item.student_count} siswa
                      </span>
                    </span>
                  </span>
                  {progress?.expected > 0 ? (
                    <ProgressBar
                      className="mt-3"
                      value={progress.submitted}
                      max={progress.expected}
                      label={`${progress.submitted} dari ${progress.expected} jawaban tugas terkumpul`}
                    />
                  ) : (
                    <span className="mt-3 block text-xs text-slate-500">
                      Belum ada tugas terbit
                    </span>
                  )}
                </Link>
              </li>
            )
          })}
        </ul>
      )}
      {assignments.length > CLASS_LIMIT && (
        <button
          type="button"
          onClick={() => setShowAll((value) => !value)}
          className="mt-3 self-start text-sm font-semibold text-brand-700 hover:underline"
        >
          {showAll ? 'Tampilkan lebih sedikit' : `Lihat semua ${assignments.length} kelas`}
        </button>
      )}
    </LiveCard>
  )
}

export default function TeacherLive() {
  const { data, live, ready, error } = useLiveHome(REFRESH_MS)
  return (
    <DashboardState loading={!ready} error={error}>
      {ready && (
        <div className="space-y-5 lg:space-y-6">
          <LiveHero
            subtitle={
              data.homeroom_classes.length
                ? `Wali kelas ${data.homeroom_classes.join(', ')}`
                : `${data.stats.teaching_assignments} kelas diampu, ${data.stats.students} siswa`
            }
            focus={focusOf(data, live)}
          >
            <NowCard
              lessons={live.days[0].lessons}
              hasTimetable={live.has_timetable}
              offset={live.offset}
              who={(lesson) => lesson.classrooms.join(', ')}
            />
          </LiveHero>
          <QuickLinks links={cardShortcuts(HOME_CARDS[ROLES.TEACHER])} />
          <div className="grid gap-5 lg:grid-cols-2 lg:gap-6">
            <GradeQueue items={data.to_grade} total={data.stats.to_grade} />
            <WeekAgenda days={live.days} role={ROLES.TEACHER} offset={live.offset} />
          </div>
          <MyClasses assignments={data.teaching_assignments} classes={live.classes} />
          <LiveAnnouncements />
        </div>
      )}
    </DashboardState>
  )
}
