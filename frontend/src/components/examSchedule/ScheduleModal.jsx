import { CalendarCheck2, Clock, TriangleAlert } from 'lucide-react'
import { useRef, useState } from 'react'
import { assessmentsApi } from '../../api/assessments'
import useFormSubmit from '../../hooks/useFormSubmit'
import {
  addDays,
  commonSessions,
  dayLabel,
  daysFrom,
  findClashes,
  groupExams,
  groupsByDay,
  initialForm,
  minutesOf,
  addMinutes,
  weekStart,
  wibIso,
} from '../../utils/examCalendar'
import { hasScheduleChange, schedulePayload, scheduleSummary } from '../../utils/examSchedule'
import { dateKey } from '../../utils/sasSchedule'
import { getErrorMessage } from '../../utils/errors'
import Alert from '../Alert'
import Button from '../Button'
import Modal from '../Modal'
import TextField from '../TextField'

const DURATIONS = [45, 60, 90, 120]
const chip = (active) =>
  `rounded-lg px-3 py-2 text-sm font-semibold transition focus-visible:outline-2 focus-visible:outline-offset-1 focus-visible:outline-brand-600 ${
    active
      ? 'bg-brand-600 text-white shadow-sm'
      : 'bg-white text-slate-700 ring-1 ring-slate-300 hover:bg-brand-50'
  }`

function Step({ number, title, children }) {
  return (
    <fieldset>
      <legend className="mb-2 flex items-center gap-2 text-sm font-bold text-slate-900">
        <span className="flex size-6 items-center justify-center rounded-full bg-brand-600 text-xs text-white">
          {number}
        </span>
        {title}
      </legend>
      {children}
    </fieldset>
  )
}

/** Dua minggu yang bisa ditekan, dengan jumlah ujian per hari. */
function DayPicker({ value, today, counts, onChange }) {
  const [first, setFirst] = useState(() => weekStart(value && value >= today ? value : today))
  return (
    <div>
      <div className="mb-1.5 flex items-center justify-between text-sm">
        <Button
          size="sm"
          variant="ghost"
          disabled={first <= weekStart(today)}
          onClick={() => setFirst(addDays(first, -14))}
        >
          ‹ Sebelumnya
        </Button>
        <span className="font-semibold text-slate-700">
          {dayLabel(first).number} {dayLabel(first).month} – {dayLabel(addDays(first, 13)).number}{' '}
          {dayLabel(addDays(first, 13)).month}
        </span>
        <Button size="sm" variant="ghost" onClick={() => setFirst(addDays(first, 14))}>
          Berikutnya ›
        </Button>
      </div>
      <div className="grid grid-cols-7 gap-1">
        {daysFrom(first, 14).map((day) => {
          const label = dayLabel(day)
          const active = day === value
          return (
            <button
              key={day}
              type="button"
              disabled={day < today}
              aria-pressed={active}
              aria-label={`${label.title}, ${counts[day] ?? 0} ujian`}
              onClick={() => onChange(day)}
              className={`flex flex-col items-center rounded-lg py-1.5 transition focus-visible:outline-2 focus-visible:outline-brand-600 disabled:cursor-not-allowed disabled:opacity-35 ${
                active
                  ? 'bg-brand-600 text-white shadow'
                  : 'bg-slate-50 text-slate-600 enabled:hover:bg-brand-50'
              }`}
            >
              <span className="text-xs">{label.name}</span>
              <span className={`text-base font-extrabold ${active ? '' : 'text-slate-900'}`}>
                {label.number}
              </span>
              <span className="h-4 text-xs" aria-hidden="true">
                {counts[day]}
                {counts[day] ? <span className="hidden sm:inline"> ujian</span> : ''}
              </span>
            </button>
          )
        })}
      </div>
    </div>
  )
}

/**
 * Satu dialog untuk semua cara menjadwalkan: diseret, ditekan, atau banyak sekaligus.
 * `onSaved(items, message, { type, published })` dipanggil setelah tersimpan: `items` = keadaan SEBELUM
 * diubah, `published` = id yang ikut diterbitkan (harus ditarik lagi saat diurungkan).
 */
export default function ScheduleModal({ items, all, date = '', now, onClose, onSaved }) {
  const [form, setForm] = useState(() => initialForm(items, all, date))
  const today = dateKey(now)
  const byDay = groupsByDay(groupExams(all))
  const counts = Object.fromEntries(Object.entries(byDay).map(([day, g]) => [day, g.length]))
  const sessions = commonSessions(all)
  const isDay = form.mode === 'day'
  const update = (changes) => setForm((prev) => ({ ...prev, ...changes }))
  const handleChange = ({ target: { name, value, type, checked } }) =>
    update({ [name]: type === 'checkbox' ? checked : value })

  const clashes = isDay ? findClashes(items, all, form) : []
  const window = isDay && form.start && form.end ? minutesOf(form.end) - minutesOf(form.start) : 0
  const tooShort = window > 0 && Number(form.duration_minutes) > window
  const wrongOrder = isDay && form.start && form.end && window <= 0
  const finished = items.some((a) => a.is_past_due && a.is_published)
  const drafts = items.filter((a) => !a.is_published)
  const canPublish = drafts.length > 0 && drafts.every((a) => a.question_count > 0)
  const classes = items.map((a) => a.classroom_name)
  const groups = groupExams(items)

  const save = async (publish) => {
    await assessmentsApi.schedule(schedulePayload(items.map((a) => a.id), form, wibIso))
    const summary = scheduleSummary(form) || 'Jadwal baru tersimpan.'
    if (!publish) return onSaved(items, `${items.length} asesmen dijadwalkan. ${summary}`)
    try {
      await assessmentsApi.publish(drafts.map((a) => a.id), true)
      onSaved(items, `${items.length} asesmen dijadwalkan & diterbitkan. ${summary}`, {
        published: drafts.map((a) => a.id),
      })
    } catch (error) {
      // Jadwalnya sudah tersimpan: katakan apa adanya, jangan seolah semuanya gagal.
      onSaved(items, `Jadwal tersimpan, tetapi belum terbit. ${getErrorMessage(error)}`, {
        type: 'warning',
      })
    }
  } // prettier-ignore
  const publishAfter = useRef(false) // tombol mana yang ditekan: dibaca saat form dikirim
  const { submit, submitting, errors, generalError } = useFormSubmit(() =>
    save(publishAfter.current),
  )
  const handleSubmit = (event) => {
    publishAfter.current = event.nativeEvent.submitter?.value === 'publish'
    submit(event)
  }
  const ready = hasScheduleChange(form) && !wrongOrder

  return (
    <Modal open title="Atur jadwal ujian" onClose={onClose} size="lg">
      <form onSubmit={handleSubmit} className="space-y-5">
        <div className="rounded-xl bg-slate-50 p-3 ring-1 ring-slate-200">
          <p className="font-bold text-slate-900">
            {groups.length === 1 ? groups[0].title : `${items.length} asesmen terpilih`}
          </p>
          <p className="line-clamp-3 text-sm text-slate-600">
            {groups.length === 1
              ? `${classes.length} kelas: ${classes.join(', ')}`
              : [...new Set(items.map((a) => a.subject_name))].join(', ')}
          </p>
        </div>

        {isDay ? (
          <>
            <Step number={1} title="Pilih hari">
              <DayPicker
                value={form.date}
                today={today}
                counts={counts}
                onChange={(day) => update({ date: day })}
              />
              {errors.due_at && (
                <Alert type="error" className="mt-2">
                  {errors.due_at}
                </Alert>
              )}
            </Step>
            <Step number={2} title="Pilih jam">
              {sessions.length > 0 && (
                <div className="mb-3 flex flex-wrap gap-2">
                  {sessions.map((s) => (
                    <button
                      key={`${s.start}${s.end}`}
                      type="button"
                      aria-pressed={form.start === s.start && form.end === s.end}
                      onClick={() => update({ start: s.start, end: s.end })}
                      className={chip(form.start === s.start && form.end === s.end)}
                    >
                      {s.start.replace(':', '.')} – {s.end.replace(':', '.')}
                    </button>
                  ))}
                </div>
              )}
              <div className="grid grid-cols-2 gap-3 sm:max-w-md">
                <TextField
                  label="Jam mulai"
                  name="start"
                  type="time"
                  value={form.start}
                  onChange={({ target: { value } }) =>
                    // Jam selesai ikut bergeser agar lamanya tetap.
                    update({
                      start: value,
                      ...(value && window > 0 ? { end: addMinutes(value, window) } : {}),
                    })
                  }
                  error={errors.opens_at}
                />
                <TextField
                  label="Jam selesai"
                  name="end"
                  type="time"
                  value={form.end}
                  onChange={handleChange}
                  error={wrongOrder ? 'Harus setelah jam mulai.' : ''}
                />
              </div>
            </Step>
          </>
        ) : (
          <Step number={1} title="Jam dibuka dan tenggat">
            <div className="grid gap-3 sm:grid-cols-2">
              <TextField
                label="Dibuka mulai (WIB)"
                name="opens_at"
                type="datetime-local"
                value={form.opens_at}
                onChange={handleChange}
                error={errors.opens_at}
                disabled={form.clearOpens}
              />
              <TextField
                label="Tenggat (WIB)"
                name="due_at"
                type="datetime-local"
                value={form.due_at}
                onChange={handleChange}
                error={errors.due_at}
              />
            </div>
            <label className="mt-3 flex items-start gap-2 text-sm text-slate-700">
              <input
                type="checkbox"
                name="clearOpens"
                checked={form.clearOpens}
                onChange={handleChange}
                className="mt-0.5 size-4 rounded border-slate-300"
              />
              Hapus jam dibuka: siswa langsung bisa mengerjakan begitu asesmen terbit
            </label>
          </Step>
        )}

        <Step number={isDay ? 3 : 2} title="Waktu mengerjakan (menit)">
          <div className="flex flex-wrap items-end gap-2">
            {DURATIONS.map((n) => (
              <button
                key={n}
                type="button"
                aria-pressed={form.duration_minutes === String(n)}
                onClick={() => update({ duration_minutes: String(n) })}
                className={chip(form.duration_minutes === String(n))}
              >
                {n}
              </button>
            ))}
            <TextField
              label="Lainnya"
              name="duration_minutes"
              type="number"
              min={5}
              max={300}
              value={form.duration_minutes}
              onChange={handleChange}
              error={errors.duration_minutes}
              placeholder="tidak diubah"
              className="w-36"
            />
          </div>
        </Step>

        <button
          type="button"
          onClick={() =>
            update(
              isDay
                ? {
                    mode: 'free',
                    opens_at: form.date ? `${form.date}T${form.start}` : '',
                    due_at: form.date ? `${form.date}T${form.end}` : '',
                  }
                : { mode: 'day' },
            )
          }
          className="text-sm font-semibold text-brand-700 hover:underline focus-visible:outline-2 focus-visible:outline-brand-600"
        >
          {isDay
            ? 'Dibuka beberapa hari, atau hanya mengubah durasi? Isi sendiri'
            : 'Kembali ke satu hari'}
        </button>

        {scheduleSummary(form) && !wrongOrder && (
          <p className="flex items-start gap-2 rounded-xl bg-brand-50 p-3 text-sm font-semibold text-brand-900 ring-1 ring-brand-100">
            <CalendarCheck2 className="size-5 shrink-0" aria-hidden="true" />
            <span>
              {scheduleSummary(form)}
              {form.duration_minutes && ` Waktu mengerjakan ${form.duration_minutes} menit.`}
            </span>
          </p>
        )}
        {clashes.length > 0 && (
          <Alert type="warning">
            <strong className="flex items-center gap-1.5">
              <TriangleAlert className="size-4" aria-hidden="true" />
              Bertumpuk dengan ujian lain di kelas yang sama
            </strong>
            {clashes
              .slice(0, 4)
              .map((a) => `${a.subject_name} (${a.classroom_name})`)
              .join(', ')}
            {clashes.length > 4 && ` dan ${clashes.length - 4} lainnya`}. Tetap bisa disimpan jika
            memang disengaja.
          </Alert>
        )}
        {tooShort && (
          <Alert type="warning">
            Waktu mengerjakan lebih lama dari jam ujian ({window} menit). Siswa hanya punya waktu
            sampai jam selesai.
          </Alert>
        )}
        {finished && (
          <Alert type="warning">
            Ada ujian yang sudah selesai. Jadwal baru membukanya lagi bagi siswa yang belum
            mengerjakan.
          </Alert>
        )}
        <Alert type="error">{generalError || errors.detail || errors.assessments}</Alert>

        <div className="sticky -bottom-4 -mx-5 -mb-4 flex flex-wrap items-center gap-2 border-t border-slate-200 bg-white px-5 py-3">
          <p className="mr-auto flex items-center gap-1.5 text-xs text-slate-600">
            <Clock className="size-4 shrink-0" aria-hidden="true" />
            Setelah disimpan, info ujian terkunci bagi guru; soal tetap bisa diubah.
          </p>
          {canPublish && (
            <Button
              type="submit"
              variant="secondary"
              value="publish"
              disabled={!ready || submitting}
            >
              Simpan & terbitkan
            </Button>
          )}
          <Button type="submit" loading={submitting} disabled={!ready}>
            Simpan jadwal
          </Button>
        </div>
      </form>
    </Modal>
  )
}
