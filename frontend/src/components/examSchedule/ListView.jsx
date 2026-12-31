import {
  CalendarClock,
  Eye,
  EyeOff,
  LockKeyhole,
  LockKeyholeOpen,
  Pencil,
  SlidersHorizontal,
  X,
} from 'lucide-react'
import { dayLabel, PHASES, phaseOf, slotOf } from '../../utils/examCalendar'
import { settingsSummary } from '../../utils/examSchedule'
import { formatDate } from '../../utils/media'
import { windowLabel } from '../../utils/sasSchedule'
import Button from '../Button'
import EmptyState from '../EmptyState'
import SubjectIcon from '../SubjectIcon'

/** Baris dikelompokkan per hari ujian; yang belum dijadwalkan paling atas. */
function byDate(list) {
  const groups = {}
  for (const a of list) (groups[slotOf(a)?.date ?? ''] ??= []).push(a)
  return Object.entries(groups)
    .sort(([x], [y]) => x.localeCompare(y))
    .map(([date, items]) => ({
      date,
      items: items.sort(
        (x, y) =>
          (x.opens_at ?? '').localeCompare(y.opens_at ?? '') ||
          x.classroom_name.localeCompare(y.classroom_name, 'id', { numeric: true }),
      ),
    }))
}

function Row({ a, now, checked, onToggle, onEdit }) {
  const phase = PHASES[phaseOf([a], now)]
  return (
    <li
      className={`flex flex-wrap items-center gap-x-4 gap-y-2 px-3 py-2.5 transition sm:px-4 ${checked ? 'bg-brand-50' : 'hover:bg-slate-50'}`}
    >
      <label className="flex min-w-0 flex-1 basis-72 items-center gap-3">
        <input
          type="checkbox"
          checked={checked}
          onChange={() => onToggle([a.id])}
          aria-label={`Pilih ${a.title} ${a.classroom_name}`}
          className="size-5 shrink-0 rounded border-slate-300 text-brand-600"
        />
        <SubjectIcon name={a.subject_name} size="md" />
        <span className="min-w-0">
          <span className="block truncate font-bold text-slate-900">{a.title}</span>
          <span className="block text-xs text-slate-600">
            {a.classroom_name} · {a.subject_name} · {a.question_count} soal
          </span>
          {settingsSummary(a) && (
            <span className="block text-xs text-slate-500">{settingsSummary(a)}</span>
          )}
        </span>
      </label>
      <span className="w-40 text-sm text-slate-700">
        <span className="block font-semibold tabular-nums">
          {a.opens_at ? windowLabel(a) : `Tenggat ${formatDate(a.due_at)}`}
        </span>
        <span className="block text-xs text-slate-600">
          {a.duration_minutes ? `${a.duration_minutes} menit` : 'Tanpa batas durasi'}
        </span>
      </span>
      <span className="flex w-44 flex-wrap items-center gap-1.5">
        <span className={`rounded-full px-2 py-0.5 text-xs font-semibold ${phase.pill}`}>
          {phase.label}
        </span>
        <span
          className="inline-flex items-center gap-1 text-xs text-slate-600"
          title={
            a.schedule_locked
              ? 'Diatur panitia: guru hanya bisa mengubah soal'
              : 'Guru masih bisa mengubah info ujian ini'
          }
        >
          {a.schedule_locked ? (
            <LockKeyhole className="size-3.5" aria-hidden="true" />
          ) : (
            <LockKeyholeOpen className="size-3.5" aria-hidden="true" />
          )}
          {a.schedule_locked ? 'Panitia' : 'Guru'}
        </span>
      </span>
      <Button size="sm" variant="secondary" onClick={() => onEdit([a])}>
        <Pencil className="size-4" aria-hidden="true" /> Ubah
      </Button>
    </li>
  )
}

/** Daftar + bilah tindakan yang muncul di bawah begitu ada yang dicentang. */
export default function ListView({
  list,
  selectedItems,
  onToggle,
  onClear,
  now,
  busy,
  onSchedule,
  onSettings,
  onPublish,
  onRelease,
}) {
  const selected = new Set(selectedItems.map((a) => a.id))
  // Pilih semua / batalkan semua untuk satu kumpulan baris.
  const toggleAll = (items) => {
    const all = items.every((a) => selected.has(a.id))
    onToggle(items.filter((a) => all || !selected.has(a.id)).map((a) => a.id))
  }
  const hidden = selectedItems.filter((a) => !list.includes(a)).length

  if (!list.length) return <EmptyState title="Tidak ada asesmen yang cocok dengan penyaring" />
  return (
    <div className="space-y-4">
      <label className="flex w-fit items-center gap-2 text-sm font-semibold text-slate-700">
        <input
          type="checkbox"
          checked={list.every((a) => selected.has(a.id))}
          onChange={() => toggleAll(list)}
          className="size-5 rounded border-slate-300 text-brand-600"
        />
        Pilih semua yang tampil ({list.length})
      </label>
      {byDate(list).map(({ date, items }) => (
        <section
          key={date}
          className="overflow-hidden rounded-2xl bg-white shadow-sm ring-1 ring-slate-200"
        >
          <div
            className={`flex flex-wrap items-center justify-between gap-2 px-4 py-2.5 ${date ? 'bg-slate-50' : 'bg-amber-50'}`}
          >
            <h2 className={`font-bold ${date ? 'text-slate-900' : 'text-amber-950'}`}>
              {date ? dayLabel(date).title : 'Belum dijadwalkan'}{' '}
              <span className="text-sm font-normal text-slate-600">({items.length})</span>
            </h2>
            <Button size="sm" variant="ghost" onClick={() => toggleAll(items)}>
              {items.every((a) => selected.has(a.id)) ? 'Batalkan pilihan' : 'Pilih semua'}
            </Button>
          </div>
          <ul className="divide-y divide-slate-100">
            {items.map((a) => (
              <Row
                key={a.id}
                a={a}
                now={now}
                checked={selected.has(a.id)}
                onToggle={onToggle}
                onEdit={onSchedule}
              />
            ))}
          </ul>
        </section>
      ))}

      {selectedItems.length > 0 && (
        <div
          role="toolbar"
          aria-label="Tindakan untuk yang dipilih"
          className="sticky bottom-3 z-20 flex flex-wrap items-center gap-2 rounded-2xl bg-slate-900 p-3 text-white shadow-xl motion-safe:animate-menu-in"
        >
          <button
            type="button"
            onClick={onClear}
            aria-label="Batalkan semua pilihan"
            className="rounded-lg p-1.5 hover:bg-white/15 focus-visible:outline-2 focus-visible:outline-white"
          >
            <X className="size-5" aria-hidden="true" />
          </button>
          <p className="mr-auto text-sm font-bold">
            {selectedItems.length} dipilih
            {hidden > 0 && (
              <span className="block text-xs font-normal text-slate-300">
                {hidden} di antaranya tidak tampil karena penyaring
              </span>
            )}
          </p>
          <Button onClick={() => onSchedule(selectedItems)} disabled={busy}>
            <CalendarClock className="size-4" aria-hidden="true" /> Atur jadwal
          </Button>
          <Button
            variant="secondary"
            onClick={() => onPublish(selectedItems, true)}
            disabled={busy}
          >
            <Eye className="size-4" aria-hidden="true" /> Terbitkan
          </Button>
          <Button
            variant="secondary"
            onClick={() => onPublish(selectedItems, false)}
            disabled={busy}
          >
            <EyeOff className="size-4" aria-hidden="true" /> Jadikan draf
          </Button>
          <Button variant="secondary" onClick={() => onSettings(selectedItems)} disabled={busy}>
            <SlidersHorizontal className="size-4" aria-hidden="true" /> Pengaturan
          </Button>
          <Button
            variant="secondary"
            onClick={() => onRelease(selectedItems)}
            disabled={busy}
            title="Buka kuncinya agar guru bisa mengubah info ujian; jadwal tidak berubah"
          >
            <LockKeyholeOpen className="size-4" aria-hidden="true" /> Serahkan ke guru
          </Button>
        </div>
      )}
    </div>
  )
}
