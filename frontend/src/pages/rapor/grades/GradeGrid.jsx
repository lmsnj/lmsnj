import {
  ArrowDownToDot,
  CircleAlert,
  CloudCheck,
  LoaderCircle,
  MessageSquareText,
  Undo2,
} from 'lucide-react'
import { useRef, useState } from 'react'
import Button from '../../../components/Button'
import SelectField from '../../../components/SelectField'
import Tooltip from '../../../components/Tooltip'
import useGradeDrafts from '../../../hooks/useGradeDrafts'
import {
  averageOf,
  caretEdges,
  cellKey,
  moveFor,
  nextEmpty,
  parsePasted,
  pasteSummary,
  pasteTargets,
} from '../../../utils/gradeGrid'
import {
  compareCell,
  formatAverage,
  overriddenText,
  parseScore,
  weightsSummary,
} from '../../../utils/rapor'

// Tabel isian nilai gaya lembar kerja (RPT-C06): Enter / panah pindah sel, tempel dari Excel, simpan otomatis, Urungkan.
// Diberi `key` rombel + semester oleh pemanggil.

const TONES = {
  invalid: 'bg-red-50 ring-2 ring-red-500',
  failed: 'bg-red-50 ring-2 ring-red-500',
  pending: 'bg-sky-50 ring-1 ring-sky-300',
  saving: 'bg-sky-50 ring-1 ring-sky-300',
}

function SaveStatus({ status, invalid, onRetry }) {
  if (status === 'failed')
    return (
      <span className="inline-flex items-center gap-2 text-sm font-medium text-red-700">
        <CircleAlert className="size-4" aria-hidden="true" /> Gagal disimpan
        <Button size="sm" variant="secondary" onClick={onRetry}>
          Coba lagi
        </Button>
      </span>
    )
  if (status === 'saving')
    return (
      <span className="inline-flex items-center gap-1.5 text-sm text-slate-600">
        <LoaderCircle className="size-4 motion-safe:animate-spin" aria-hidden="true" /> Menyimpan…
      </span>
    )
  if (invalid)
    return (
      <span className="inline-flex items-center gap-1.5 text-sm font-medium text-red-700">
        <CircleAlert className="size-4" aria-hidden="true" /> {invalid} isian salah, belum disimpan
      </span>
    )
  return (
    <span className="inline-flex items-center gap-1.5 text-sm text-brand-700">
      <CloudCheck className="size-4" aria-hidden="true" /> Semua tersimpan
    </span>
  )
}

export default function GradeGrid({ data, locked, onReload, onNotice, onError, onDetail }) {
  const [only, setOnly] = useState('') // satu mapel saja (berguna di HP & untuk guru banyak mapel)
  const table = useRef(null)
  const focused = useRef([-1, 0])
  const grid = useGradeDrafts({
    classGroup: data.class_group.id,
    term: data.term.id,
    data,
    onSaved: onReload,
    onError,
  })
  const students = data.students
  const curricula = data.curricula
    .filter((c) => !only || String(c.id) === only)
    .map((c) => ({ ...c, can_edit: c.can_edit && !locked }))
  const editable = curricula.some((c) => c.can_edit)

  const draftOf = (student, curriculum) => {
    const draft = grid.drafts[cellKey(student.id, curriculum.id)]
    return draft?.status === 'saved' && draft.base !== data ? undefined : draft
  }
  const scoreOf = (student, curriculum) => {
    const draft = draftOf(student, curriculum)
    const parsed = draft && parseScore(draft.text)
    return parsed?.ok ? parsed.score : student.cells[String(curriculum.id)].score
  }

  const focusCell = (row, col) => {
    const input = table.current?.querySelector(`[data-cell="${row}:${col}"]`)
    input?.focus()
    input?.select()
    input?.scrollIntoView({ block: 'nearest', inline: 'nearest' })
    return Boolean(input)
  }
  const onKeyDown = (event, row, col) => {
    const { key, shiftKey, currentTarget } = event
    const move = moveFor({ key, shiftKey, ...caretEdges(currentTarget) })
    if (!move) return
    event.preventDefault()
    let [r, c] = [row + move[0], col + move[1]]
    while (move[1] && curricula[c] && !curricula[c].can_edit) c += move[1] // lompati mapel guru lain
    if (focusCell(r, c)) return
    // tepi tabel: nilai disimpan, kursor tetap di sel ini
    const { id: curriculum } = curricula[col]
    grid.commit(students[row].id, curriculum)
    event.currentTarget.select()
  }
  const onPaste = (event, row, col) => {
    const matrix = parsePasted(event.clipboardData.getData('text'))
    if (matrix.length < 2 && (matrix[0]?.length ?? 0) < 2) return // satu nilai: tempel biasa
    event.preventDefault()
    const result = pasteTargets({ matrix, students, curricula, row, col })
    grid.apply(result.cells)
    onNotice(pasteSummary(result))
  }
  const jump = () => {
    const [row, col] = focused.current
    const target = nextEmpty({
      students,
      curricula,
      scoreOf,
      row,
      col: Math.min(col, curricula.length - 1),
    })
    if (target) focusCell(...target)
    else onNotice('Semua nilai yang boleh Anda isi sudah lengkap.')
  }

  return (
    <div className="rounded-2xl bg-white shadow-sm ring-1 ring-slate-200">
      <div className="flex flex-wrap items-end justify-between gap-3 border-b border-slate-100 p-3 sm:p-4">
        <SelectField
          label="Tampilkan mapel"
          value={only}
          onChange={(e) => {
            focused.current = [-1, 0]
            setOnly(e.target.value)
          }}
          options={[
            { value: '', label: `Semua mapel (${data.curricula.length})` },
            ...data.curricula.map((c) => ({ value: String(c.id), label: c.subject_name })),
          ]}
          className="w-full sm:w-72"
        />
        {editable && (
          <div className="flex flex-wrap items-center gap-2" aria-live="polite">
            <SaveStatus status={grid.status} invalid={grid.invalid} onRetry={grid.retry} />
            <Button size="sm" variant="secondary" onClick={grid.undo} disabled={!grid.canUndo}>
              <Undo2 className="size-4" aria-hidden="true" /> Urungkan
            </Button>
            <Button size="sm" variant="secondary" onClick={jump}>
              <ArrowDownToDot className="size-4" aria-hidden="true" /> Kosong berikutnya
            </Button>
          </div>
        )}
      </div>
      <div ref={table} className="max-h-[75vh] overflow-auto [scrollbar-width:thin]">
        <table className="min-w-full border-separate border-spacing-0 text-sm">
          <thead>
            <tr className="text-xs text-slate-600">
              <th className="sticky top-0 left-0 z-20 min-w-40 border-r border-b border-slate-200 bg-slate-50 px-3 py-2 text-left font-semibold sm:min-w-56">
                Nama siswa
              </th>
              {curricula.map((c) => {
                const filled = students.filter((s) => scoreOf(s, c) !== null).length
                const complete = filled === students.length
                return (
                  <th
                    key={c.id}
                    className="sticky top-0 z-10 border-b border-slate-200 bg-slate-50 px-2 py-2 text-center align-top font-semibold"
                  >
                    <Tooltip
                      text={`${c.subject_name} · ${c.subject_group} · ${weightsSummary(c.weights)}`}
                    >
                      <span className="block cursor-help">
                        {c.leger_code}
                        <span className="mx-auto mt-0.5 block w-24 text-[11px] leading-tight font-normal">
                          {c.subject_name}
                        </span>
                        <span
                          className={`mt-1 inline-block rounded-full px-1.5 text-[11px] tabular-nums ${complete ? 'bg-brand-100 text-brand-800' : 'bg-slate-200 text-slate-700'}`}
                        >
                          {filled}/{students.length}
                        </span>
                      </span>
                    </Tooltip>
                  </th>
                )
              })}
              <th className="sticky top-0 z-10 border-b border-slate-200 bg-slate-50 px-3 py-2 text-center font-semibold">
                Rata-rata
              </th>
            </tr>
          </thead>
          <tbody>
            {students.length === 0 && (
              <tr>
                <td
                  colSpan={curricula.length + 2}
                  className="px-3 py-10 text-center text-slate-500"
                >
                  Rombel ini belum punya anggota (Pengaturan &gt; Rombel &gt; Anggota).
                </td>
              </tr>
            )}
            {students.map((s, row) => (
              <tr key={s.id} className="group">
                <th
                  scope="row"
                  className="sticky left-0 z-10 border-r border-b border-slate-100 bg-white px-3 py-1.5 text-left font-medium text-slate-800 group-focus-within:bg-brand-50 group-hover:bg-slate-50"
                >
                  <span className="flex items-baseline gap-2">
                    <span className="w-5 shrink-0 text-right text-xs text-slate-400 tabular-nums">
                      {s.number}
                    </span>
                    {s.full_name}
                  </span>
                </th>
                {curricula.map((c, col) => {
                  const cell = s.cells[String(c.id)]
                  const draft = draftOf(s, c)
                  const both = compareCell(cell)
                  return (
                    <td
                      key={c.id}
                      className={`border-b border-slate-100 px-1 py-1 text-center group-focus-within:bg-brand-50 ${
                        cell.is_overridden ? 'bg-amber-50' : ''
                      }`}
                    >
                      <div className="flex items-center justify-center">
                        {c.can_edit ? (
                          <input
                            data-cell={`${row}:${col}`}
                            aria-label={`Nilai ${c.subject_name} ${s.full_name}`}
                            aria-invalid={draft?.status === 'invalid' || undefined}
                            title={
                              draft?.status === 'invalid'
                                ? 'Isi bilangan bulat 0-100'
                                : cell.is_overridden
                                  ? overriddenText(cell)
                                  : undefined
                            }
                            inputMode="numeric"
                            autoComplete="off"
                            value={draft ? draft.text : (cell.score ?? '')}
                            onChange={(e) => grid.type(s.id, c.id, e.target.value)}
                            onFocus={(e) => {
                              focused.current = [row, col]
                              e.target.select()
                            }}
                            onBlur={() => grid.commit(s.id, c.id)}
                            onKeyDown={(e) => onKeyDown(e, row, col)}
                            onPaste={(e) => onPaste(e, row, col)}
                            className={`h-9 w-14 rounded-md border-0 bg-transparent px-1 text-center text-base tabular-nums outline-none hover:ring-1 hover:ring-slate-300 focus:bg-white focus:ring-2 focus:ring-brand-600 sm:text-sm ${
                              TONES[draft?.status] ?? 'ring-1 ring-slate-200'
                            }`}
                          />
                        ) : (
                          <span className="inline-block w-12 py-1.5 text-slate-800 tabular-nums">
                            {cell.score ?? '–'}
                          </span>
                        )}
                        <button
                          type="button"
                          tabIndex={-1}
                          onClick={() => onDetail(s, c)}
                          className={`rounded p-1 hover:bg-slate-100 ${
                            cell.description_edited ? 'text-brand-600' : 'text-slate-300'
                          }`}
                          aria-label={`Rincian ${c.subject_name} ${s.full_name}`}
                          title="Rincian & deskripsi capaian"
                        >
                          <MessageSquareText className="size-3.5" />
                        </button>
                      </div>
                      {!draft && both.differs && (
                        <span className="block text-[11px] text-amber-700">
                          Resmi: {cell.official_score ?? '-'}
                        </span>
                      )}
                    </td>
                  )
                })}
                <td className="border-b border-slate-100 px-3 py-1.5 text-center font-semibold text-slate-800 tabular-nums group-focus-within:bg-brand-50">
                  {formatAverage(averageOf(data.curricula.map((c) => scoreOf(s, c))))}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {editable && (
        <p className="border-t border-slate-100 px-4 py-3 text-xs leading-relaxed text-slate-500">
          <b>Enter</b> atau <b>↓</b> ke siswa berikutnya, <b>← →</b> ke mapel lain. Bisa menempel
          satu kolom dari Excel: klik sel paling atas lalu Ctrl+V. Kalau kolom nama ikut disalin,
          nilai dicocokkan lewat nama sehingga urutannya boleh berbeda. Tersimpan otomatis.
        </p>
      )}
    </div>
  )
}
