import {
  CalendarDays,
  ChevronLeft,
  ChevronRight,
  ClipboardCheck,
  Hand,
  Inbox,
  Rows3,
} from 'lucide-react'
import { useMemo, useState } from 'react'
import {
  addDays,
  dayLabel,
  daysFrom,
  findClashes,
  groupExams,
  groupsByDay,
  needsSchedule,
  PHASES,
  phaseOf,
  startDate,
  weekStart,
  weekTitle,
} from '../../utils/examCalendar'
import { dateKey } from '../../utils/sasSchedule'
import Button from '../Button'
import DayTimeline from './DayTimeline'
import ExamCard from './ExamCard'

const dot = (time) => time.replace(':', '.')

/** Kartu satu hari, dikelompokkan per jam (sesi). */
function DaySessions({ groups, render }) {
  const sessions = {}
  for (const g of groups) (sessions[`${dot(g.slot.start)}–${dot(g.slot.end)}`] ??= []).push(g)
  return Object.entries(sessions).map(([time, items]) => (
    <div key={time} className="space-y-1.5">
      <p className="px-0.5 text-xs font-bold text-slate-600 tabular-nums">{time}</p>
      {items.map(render)}
    </div>
  ))
}

function ViewSwitch({ view, onChange }) {
  const options = [
    ['week', 'Per minggu', CalendarDays],
    ['day', 'Per kelas', Rows3],
  ]
  return (
    <div className="inline-flex rounded-lg bg-slate-100 p-1" role="group" aria-label="Tampilan">
      {options.map(([id, label, Icon]) => (
        <button
          key={id}
          type="button"
          aria-pressed={view === id}
          onClick={() => onChange(id)}
          className={`inline-flex items-center gap-1.5 rounded-md px-3 py-1.5 text-sm font-semibold transition focus-visible:outline-2 focus-visible:outline-brand-600 ${
            view === id
              ? 'bg-white text-brand-800 shadow-sm'
              : 'text-slate-600 hover:text-slate-900'
          }`}
        >
          <Icon className="size-4" aria-hidden="true" /> {label}
        </button>
      ))}
    </div>
  )
}

/**
 * Kalender ujian. Kartu diseret ke hari lain (tetikus) atau ditekan (HP, keyboard); keduanya hanya
 * MEMBUKA dialog, jadi jadwal siswa tidak berubah sebelum panitia menekan Simpan.
 */
export default function CalendarView({ list, all, now, onOpen, onSchedule, onReadiness }) {
  const today = dateKey(now)
  const [picked, setPicked] = useState(null) // null = tanggal yang paling relevan
  const [view, setView] = useState('week')
  const [dragged, setDragged] = useState(null)
  const [over, setOver] = useState(null)

  const { days, waiting, clashIds } = useMemo(() => {
    const groups = groupExams(list)
    const clashing = new Set()
    for (const g of groups) {
      if (g.slot && findClashes(g.items, all, g.slot).length) clashing.add(g.key)
    }
    return {
      days: groupsByDay(groups),
      waiting: groups.filter((g) => !g.slot && g.items.some(needsSchedule)),
      clashIds: clashing,
    }
  }, [list, all])

  const date = picked ?? startDate(days, today)
  const monday = weekStart(date)
  const week = daysFrom(monday, 7)
  const drop = (day) => {
    if (dragged) onSchedule(dragged.items, day)
    setDragged(null)
    setOver(null)
  }
  const card = (group, tray = false) => (
    <ExamCard
      key={group.key}
      group={group}
      tray={tray}
      phase={phaseOf(group.items, now)}
      clash={clashIds.has(group.key)}
      onOpen={tray ? () => onSchedule(group.items) : onOpen}
      onDrag={setDragged}
      dragging={dragged?.key === group.key}
    />
  )

  return (
    <div className="space-y-4">
      {waiting.length > 0 && (
        <section
          aria-labelledby="belum-dijadwalkan"
          className="rounded-2xl bg-amber-50 p-4 ring-1 ring-amber-200"
        >
          <h2
            id="belum-dijadwalkan"
            className="flex flex-wrap items-center gap-2 font-bold text-amber-950"
          >
            <Inbox className="size-5" aria-hidden="true" />
            {waiting.length} ujian belum dijadwalkan
          </h2>
          <p className="mt-0.5 mb-3 flex items-center gap-1.5 text-sm text-amber-900">
            <Hand className="size-4 shrink-0" aria-hidden="true" />
            <span className="lg:hidden">Tekan kartunya, lalu pilih hari dan jam.</span>
            <span className="hidden lg:inline">
              Seret kartunya ke salah satu hari di kalender, atau tekan untuk memilih hari dan jam.
            </span>
          </p>
          <ul className="flex gap-3 overflow-x-auto pt-1 pb-2">
            {waiting.map((group) => (
              <li key={group.key} className="w-60 shrink-0">
                {card(group, true)}
              </li>
            ))}
          </ul>
        </section>
      )}

      <section
        aria-label="Kalender ujian"
        className="rounded-2xl bg-white p-3 shadow-sm ring-1 ring-slate-200 sm:p-4"
      >
        <div className="mb-3 flex flex-wrap items-center gap-2">
          <Button
            variant="secondary"
            aria-label="Minggu sebelumnya"
            onClick={() => setPicked(addDays(date, -7))}
          >
            <ChevronLeft className="size-4" aria-hidden="true" />
          </Button>
          <Button
            variant="secondary"
            aria-label="Minggu berikutnya"
            onClick={() => setPicked(addDays(date, 7))}
          >
            <ChevronRight className="size-4" aria-hidden="true" />
          </Button>
          <Button variant="secondary" onClick={() => setPicked(today)}>
            Hari ini
          </Button>
          <h2 className="mr-auto text-base font-bold text-slate-900 sm:text-lg" aria-live="polite">
            {view === 'week' ? weekTitle(monday) : dayLabel(date).title}
          </h2>
          <ViewSwitch view={view} onChange={setView} />
        </div>

        <div
          className={`grid grid-cols-7 gap-1 sm:gap-2 ${view === 'week' ? 'lg:hidden' : ''}`}
          role="group"
          aria-label="Pilih hari"
        >
          {week.map((day) => {
            const label = dayLabel(day)
            const count = days[day]?.length ?? 0
            const active = day === date
            return (
              <button
                key={day}
                type="button"
                aria-pressed={active}
                aria-label={`${label.title}: ${count} ujian`}
                onClick={() => setPicked(day)}
                className={`flex flex-col items-center rounded-xl py-2 transition focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brand-600 ${
                  active
                    ? 'bg-brand-600 text-white shadow-md'
                    : `bg-slate-50 text-slate-600 hover:bg-brand-50 ${day === today ? 'ring-2 ring-brand-500' : ''}`
                }`}
              >
                <span className="text-xs font-medium">{label.name}</span>
                <span className={`text-lg font-extrabold ${active ? '' : 'text-slate-900'}`}>
                  {label.number}
                </span>
                <span className="h-4 text-xs font-semibold" aria-hidden="true">
                  {count || ''}
                </span>
              </button>
            )
          })}
        </div>

        {view === 'day' ? (
          <div className="mt-4">
            <DayTimeline
              key={date}
              list={list}
              date={date}
              now={now}
              onOpen={(assessment) =>
                onOpen(days[date].find((g) => g.items.some((a) => a.id === assessment.id)))
              }
            />
          </div>
        ) : (
          <>
            {/* HP: hari yang dipilih saja. */}
            <div className="mt-4 space-y-3 lg:hidden">
              <h3 className="text-sm font-bold text-slate-900">{dayLabel(date).title}</h3>
              {days[date] ? (
                <DaySessions groups={days[date]} render={(g) => card(g)} />
              ) : (
                <p className="py-6 text-center text-sm text-slate-600">
                  Belum ada ujian di hari ini.
                </p>
              )}
            </div>
            {/* Layar lebar: papan tujuh hari. */}
            <div className="hidden overflow-x-auto lg:block">
              <div className="grid min-w-[60rem] grid-cols-7 gap-2">
                {week.map((day) => {
                  const label = dayLabel(day)
                  const past = day < today
                  const target = Boolean(dragged) && !past
                  return (
                    <div
                      key={day}
                      onDragOver={(event) => {
                        if (!target) return
                        event.preventDefault()
                        setOver(day)
                      }}
                      onDragLeave={(event) => {
                        if (!event.currentTarget.contains(event.relatedTarget)) setOver(null)
                      }}
                      onDrop={(event) => {
                        event.preventDefault()
                        drop(day)
                      }}
                      className={`flex min-h-72 flex-col rounded-xl p-1.5 transition ${
                        over === day && target
                          ? 'bg-brand-100 ring-2 ring-brand-600'
                          : target
                            ? 'bg-brand-50 ring-2 ring-brand-300'
                            : 'bg-slate-50 ring-1 ring-slate-200/70'
                      } ${dragged && past ? 'opacity-40' : ''}`}
                    >
                      <button
                        type="button"
                        onClick={() => {
                          setPicked(day)
                          setView('day')
                        }}
                        title="Lihat hari ini per kelas"
                        className={`mb-2 flex items-center gap-2 rounded-lg px-2 py-1.5 text-left transition focus-visible:outline-2 focus-visible:outline-brand-600 ${
                          day === today
                            ? 'bg-brand-600 text-white'
                            : 'text-slate-700 hover:bg-slate-200/70'
                        }`}
                      >
                        <span className="text-xl font-extrabold">{label.number}</span>
                        <span className="text-xs leading-tight font-semibold">
                          {label.name}
                          <span className="block font-normal">
                            {day === today ? 'Hari ini' : label.month}
                          </span>
                        </span>
                      </button>
                      <div className="flex-1 space-y-3">
                        {days[day] && <DaySessions groups={days[day]} render={(g) => card(g)} />}
                        {target && over === day && (
                          <p className="rounded-xl border-2 border-dashed border-brand-600 p-3 text-center text-xs font-bold text-brand-800">
                            Lepas di sini
                          </p>
                        )}
                      </div>
                    </div>
                  )
                })}
              </div>
            </div>
          </>
        )}

        <div className="mt-4 flex flex-wrap items-center gap-x-4 gap-y-2 border-t border-slate-100 pt-3 text-xs text-slate-600">
          {['ready', 'draft', 'empty', 'live', 'done'].map((id) => (
            <span key={id} className="flex items-center gap-1.5">
              <span className={`size-2 rounded-full ${PHASES[id].dot}`} aria-hidden="true" />
              {PHASES[id].label}
            </span>
          ))}
          <Button
            size="sm"
            variant="secondary"
            className="ml-auto"
            onClick={() => onReadiness(date)}
          >
            <ClipboardCheck className="size-4" aria-hidden="true" /> Cek kesiapan{' '}
            {dayLabel(date).name}, {dayLabel(date).number} {dayLabel(date).month}
          </Button>
        </div>
      </section>
    </div>
  )
}
