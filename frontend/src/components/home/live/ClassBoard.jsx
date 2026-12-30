import { CalendarOff, CircleCheck, Clock, RotateCcw, School } from 'lucide-react'
import { useState } from 'react'
import { Link } from 'react-router-dom'
import useServerClock from '../../../hooks/useServerClock'
import { boardAt, boardRange, clockText, secondsOfDay, toSeconds } from '../../../utils/liveHome'
import SubjectIcon from '../../SubjectIcon'
import LiveCard, { Chips, LiveEmpty } from './LiveCard'

const STEP = 300 // penggeser bergerak per 5 menit
const LIMIT = 12

/**
 * Papan "Kelas saat ini" (admin): mapel & guru di setiap kelas. Penggeser waktu = melihat kelas pada
 * jam lain hari ini; "Sekarang" kembali mengikuti jam server.
 */
export default function ClassBoard({ classrooms, hasTimetable, offset, className }) {
  const now = secondsOfDay(useServerClock(offset))
  const [picked, setPicked] = useState(null)
  const [grade, setGrade] = useState('all')
  const [showAll, setShowAll] = useState(false)
  const range = boardRange(classrooms)

  if (!range) {
    return (
      <LiveCard title="Kelas saat ini" icon={School} className={className}>
        <LiveEmpty icon={CalendarOff}>
          {hasTimetable
            ? 'Tidak ada pelajaran terjadwal hari ini.'
            : 'Impor jadwal pelajaran untuk memantau kelas yang sedang berlangsung.'}
          {!hasTimetable && (
            <Link
              to="/admin/jadwal"
              className="mt-3 font-semibold text-brand-700 underline underline-offset-2"
            >
              Buka Jadwal Pelajaran
            </Link>
          )}
        </LiveEmpty>
      </LiveCard>
    )
  }

  const time = picked ?? now
  const board = boardAt(classrooms, time)
  const grades = [...new Set(classrooms.map((item) => item.grade))]
  // Kelas yang sedang belajar lebih dulu, urutan kelas di dalamnya tetap.
  const rows = board
    .filter((item) => grade === 'all' || item.grade === grade)
    .sort((a, b) => Number(Boolean(b.lesson)) - Number(Boolean(a.lesson)))
  const shown = showAll ? rows : rows.slice(0, LIMIT)
  const active = rows.filter((item) => item.lesson).length

  return (
    <LiveCard
      title={picked == null ? 'Kelas saat ini' : `Kelas pukul ${clockText(time)}`}
      icon={School}
      className={className}
      action={
        <Chips
          label="Saring tingkat"
          options={[
            { id: 'all', label: 'Semua' },
            ...grades.map((item) => ({ id: item, label: item })),
          ]}
          value={grade}
          onChange={setGrade}
        />
      }
    >
      <div className="mb-4 rounded-xl bg-slate-50 p-3">
        <div className="flex flex-wrap items-center justify-between gap-2 text-sm">
          <label htmlFor="jam-papan" className="flex items-center gap-1.5 text-slate-600">
            <Clock className="size-4" aria-hidden="true" />
            Geser untuk melihat jam lain
          </label>
          <span className="font-semibold text-slate-900 tabular-nums">
            {active} dari {rows.length} kelas belajar
          </span>
        </div>
        <div className="mt-2 flex items-center gap-3">
          <span className="text-xs text-slate-600 tabular-nums">{clockText(range.start)}</span>
          <input
            id="jam-papan"
            type="range"
            min={range.start}
            max={range.end}
            step={STEP}
            value={Math.min(range.end, Math.max(range.start, time))}
            onChange={(event) => setPicked(Number(event.target.value))}
            aria-valuetext={`Pukul ${clockText(time)}`}
            className="h-6 min-w-0 flex-1 cursor-pointer accent-brand-600"
          />
          <span className="text-xs text-slate-600 tabular-nums">{clockText(range.end)}</span>
          <button
            type="button"
            onClick={() => setPicked(null)}
            disabled={picked == null}
            className="flex items-center gap-1 rounded-lg bg-white px-2.5 py-1.5 text-xs font-semibold text-brand-700 ring-1 ring-slate-200 hover:bg-brand-50 disabled:text-slate-400 disabled:hover:bg-white"
          >
            <RotateCcw className="size-3.5" aria-hidden="true" /> Sekarang
          </button>
        </div>
      </div>

      <ul className="grid gap-2 sm:grid-cols-2 xl:grid-cols-3">
        {shown.map(({ id, name, lesson }) => (
          <li key={id}>
            <Link
              to={`/admin/kelas/${id}`}
              className={`flex h-full items-center gap-3 rounded-xl p-3 ring-1 transition hover:shadow-md focus-visible:outline-2 focus-visible:outline-brand-600 ${
                lesson ? 'bg-white ring-slate-200' : 'bg-slate-50 ring-slate-200/60'
              }`}
            >
              {lesson ? (
                <SubjectIcon name={lesson.subject_name} size="md" />
              ) : (
                <span className="flex size-10 shrink-0 items-center justify-center rounded-xl bg-slate-200 text-slate-500">
                  <School className="size-5" aria-hidden="true" />
                </span>
              )}
              <span className="min-w-0 flex-1">
                <span className="block truncate text-sm font-bold text-slate-900">{name}</span>
                {lesson ? (
                  <>
                    <span className="block truncate text-xs text-slate-700">
                      {lesson.subject_name}
                    </span>
                    <span className="block truncate text-xs text-slate-500">
                      {lesson.teacher_name}
                    </span>
                    {/* Presensi hanya dinilai untuk pelajaran yang memang sudah dimulai. */}
                    {toSeconds(lesson.starts_at) <= now && (
                      <span
                        className={`mt-1 inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-[11px] font-semibold ${
                          lesson.recorded ? 'bg-ok-100 text-ok-800' : 'bg-amber-100 text-amber-800'
                        }`}
                      >
                        {lesson.recorded && <CircleCheck className="size-3" aria-hidden="true" />}
                        {lesson.recorded ? 'Presensi terisi' : 'Belum presensi'}
                      </span>
                    )}
                  </>
                ) : (
                  <span className="block text-xs text-slate-500">Tidak ada pelajaran</span>
                )}
              </span>
            </Link>
          </li>
        ))}
      </ul>
      {rows.length > LIMIT && (
        <button
          type="button"
          onClick={() => setShowAll((value) => !value)}
          className="mt-3 self-start text-sm font-semibold text-brand-700 hover:underline"
        >
          {showAll ? 'Tampilkan lebih sedikit' : `Lihat semua ${rows.length} kelas`}
        </button>
      )}
    </LiveCard>
  )
}
