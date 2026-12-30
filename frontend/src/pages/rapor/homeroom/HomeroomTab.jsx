import { CalendarCheck, Eye, Pencil } from 'lucide-react'
import { useRef, useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import { gradesApi, homeroomApi } from '../../../api/rapor'
import Alert from '../../../components/Alert'
import Badge from '../../../components/Badge'
import Button from '../../../components/Button'
import SelectField from '../../../components/SelectField'
import Spinner from '../../../components/Spinner'
import Tooltip from '../../../components/Tooltip'
import useFetch from '../../../hooks/useFetch'
import { getErrorMessage } from '../../../utils/errors'
import { attendanceSummaryText, REPORT_STATES, termLabel, noGroupsHint } from '../../../utils/rapor'
import { bulkRecords, homeroomProgress, missingParts, parseDays } from '../../../utils/homeroom'
import { caretEdges, moveFor } from '../../../utils/gradeGrid'
import BulkFillModal from './BulkFillModal'
import HomeroomStudentModal from './HomeroomStudentModal'
import InlineField from './InlineField'

// Data wali kelas per rombel (RPT-D01..D05): S/I/A (hari) & catatan diisi langsung di daftar, ekskul & catatan bisa
// sekaligus untuk banyak siswa, rincian (kokurikuler khusus, nilai ekskul) lewat jendela Rincian.
// Wali kelas mengubah; pengelola rapor & pimpinan melihat. Terkunci jika rapor diajukan/final.

const loadSheet = ({ class_group, term }) =>
  class_group ? homeroomApi.sheet({ class_group, term }) : Promise.resolve(null)

const DAY_FIELDS = [
  ['sick', 'S', 'Sakit'],
  ['permit', 'I', 'Izin'],
  ['absent', 'A', 'Tanpa keterangan'],
]

export default function HomeroomTab() {
  // Dibuka dari Progres Wali Kelas: ?semester=&rombel= langsung menampilkan rombel itu.
  const [params] = useSearchParams()
  const [selection, setSelection] = useState({
    term: params.get('semester') ?? '',
    class_group: params.get('rombel') ?? '',
  })
  const groups = useFetch(gradesApi.classGroups, selection.term ? { term: selection.term } : null)
  const options = (groups.data?.class_groups ?? []).filter((g) => g.access === 'all')
  const classGroup = selection.class_group || String(options[0]?.id ?? '')
  const term = selection.term || String(groups.data?.term ?? '')
  const sheet = useFetch(loadSheet, { class_group: classGroup, term })
  const [message, setMessage] = useState({ type: 'success', text: '' })
  const [busy, setBusy] = useState(false)
  const [editing, setEditing] = useState(null)
  const [picked, setPicked] = useState(() => new Set())
  const [onlyMissing, setOnlyMissing] = useState(() => params.has('rombel'))
  const [bulk, setBulk] = useState('') // extra | note
  const list = useRef(null)
  const queue = useRef(Promise.resolve())
  const data = sheet.data
  const rows = (data?.students ?? []).filter((s) => !onlyMissing || missingParts(s).length)
  const chosen = rows.filter((s) => picked.has(s.id))
  const choose = (next) => {
    setSelection(next)
    setPicked(new Set())
    setMessage({ type: 'success', text: '' })
  }
  const togglePick = (id) =>
    setPicked((current) => {
      const next = new Set(current)
      if (!next.delete(id)) next.add(id)
      return next
    })

  const save = async (records) => {
    await homeroomApi.save({ class_group: classGroup, term, records })
    setMessage({ type: 'success', text: 'Data wali kelas tersimpan.' })
    setEditing(null)
    sheet.reload()
  }

  // Isian langsung di daftar: pesan hanya muncul bila gagal, InlineField menandai kotaknya.
  // Diantrekan satu per satu: dua simpanan serentak untuk siswa yang sama bisa saling menimpa di server.
  const saveField = async (student, fields) => {
    const request = queue.current.then(() =>
      homeroomApi.save({ class_group: classGroup, term, records: [{ student, ...fields }] }),
    )
    queue.current = request.catch(() => {})
    try {
      await request
      setMessage({ type: 'success', text: '' })
      sheet.reload()
    } catch (err) {
      const errors = err?.response?.data?.records
      setMessage({
        type: 'error',
        text: Array.isArray(errors) ? errors.join(' ') : getErrorMessage(err),
      })
      throw err
    }
  }
  const fillZero = async () => {
    const { records } = bulkRecords('zero', chosen)
    if (!records.length)
      return setMessage({
        type: 'success',
        text: 'Tidak ada kotak kosong pada siswa yang dipilih.',
      })
    try {
      await save(records)
      setPicked(new Set())
    } catch (err) {
      setMessage({ type: 'error', text: getErrorMessage(err) })
    }
  }
  const onDayKey = (event, row, col) => {
    const { key, shiftKey, currentTarget } = event
    const move = moveFor({ key, shiftKey, ...caretEdges(currentTarget) })
    if (!move) return
    event.preventDefault()
    const target = list.current?.querySelector(`[data-cell="${row + move[0]}:${col + move[1]}"]`)
    if (target) target.focus()
    else event.currentTarget.blur()
  }

  const pull = async () => {
    setBusy(true)
    try {
      const summary = await homeroomApi.pullAttendance({ class_group: classGroup, term })
      setMessage({ type: 'success', text: attendanceSummaryText(summary) })
      sheet.reload()
    } catch (err) {
      setMessage({ type: 'error', text: getErrorMessage(err) })
    } finally {
      setBusy(false)
    }
  }

  if (groups.error) return <Alert type="error">{groups.error}</Alert>
  if (!groups.data)
    return (
      <div className="py-16 text-center text-brand-600">
        <Spinner className="size-8" />
      </div>
    )
  if (!groups.data.terms.length)
    return (
      <Alert type="warning">
        Belum ada tahun ajaran & semester (Pengaturan &gt; Tahun Ajaran & Semester).
      </Alert>
    )

  const state = REPORT_STATES[data?.state] ?? REPORT_STATES.draft

  return (
    <section className="space-y-4">
      <Alert type="info">{noGroupsHint(groups.data)}</Alert>
      <div className="flex flex-wrap items-end gap-3 rounded-xl bg-white p-4 shadow-sm ring-1 ring-slate-200">
        <SelectField
          label="Semester"
          value={term}
          onChange={(e) => choose({ term: e.target.value, class_group: '' })}
          options={groups.data.terms.map((t) => ({
            value: String(t.id),
            label: `${termLabel(t)}${t.is_active ? ' (aktif)' : ''}`,
          }))}
        />
        <SelectField
          label="Rombel"
          value={classGroup}
          onChange={(e) => choose({ term, class_group: e.target.value })}
          options={
            options.length
              ? options.map((g) => ({ value: String(g.id), label: g.name }))
              : [{ value: '', label: 'Tidak ada rombel untuk Anda' }]
          }
        />
        {data?.can_edit && (
          <Tooltip text="Hitung Sakit/Izin/Tanpa keterangan dalam HARI dari presensi LMS semester ini. Isian yang Anda ubah sendiri tidak ditimpa.">
            <Button onClick={pull} loading={busy} disabled={!data.class_group.has_classroom}>
              <CalendarCheck className="size-4" aria-hidden="true" /> Tarik S/I/A dari presensi
            </Button>
          </Tooltip>
        )}
        {data && <Badge color={state.color}>{state.label}</Badge>}
      </div>
      <Alert type={message.type}>{message.text}</Alert>
      <Alert type="error">{sheet.error}</Alert>
      {!options.length && (
        <Alert type="info">
          Data wali kelas hanya untuk wali kelas rombel itu dan pengelola rapor.
        </Alert>
      )}
      {data && !data.can_edit && data.state !== 'draft' && (
        <Alert type="info">{state.lockedText}</Alert>
      )}
      {sheet.loading && !data ? (
        <div className="py-10 text-center text-brand-600">
          <Spinner className="size-6" />
        </div>
      ) : !data ? null : (
        <>
          <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
            {homeroomProgress(data.students).map((p) => (
              <div key={p.id} className="rounded-xl bg-white p-3 shadow-sm ring-1 ring-slate-200">
                <p className="text-xs text-slate-500">{p.label}</p>
                <p className="text-lg font-bold text-slate-900 tabular-nums">
                  {p.done}
                  <span className="text-sm font-medium text-slate-500"> / {p.total} siswa</span>
                </p>
                <div className="mt-1.5 h-1.5 overflow-hidden rounded-full bg-slate-100">
                  <div
                    className="h-full rounded-full bg-brand-600 motion-safe:transition-all"
                    style={{ width: `${p.total ? (p.done * 100) / p.total : 0}%` }}
                  />
                </div>
              </div>
            ))}
          </div>
          <div ref={list} className="rounded-2xl bg-white shadow-sm ring-1 ring-slate-200">
            <div className="flex flex-wrap items-center gap-x-4 gap-y-2 border-b border-slate-100 px-4 py-3">
              {data.can_edit && (
                <label className="flex items-center gap-2 text-sm font-medium text-slate-700">
                  <input
                    type="checkbox"
                    checked={rows.length > 0 && chosen.length === rows.length}
                    onChange={(e) =>
                      setPicked(new Set(e.target.checked ? rows.map((s) => s.id) : []))
                    }
                  />
                  Pilih semua
                </label>
              )}
              <label className="flex items-center gap-2 text-sm text-slate-700">
                <input
                  type="checkbox"
                  checked={onlyMissing}
                  onChange={(e) => {
                    setOnlyMissing(e.target.checked)
                    setPicked(new Set())
                  }}
                />
                Hanya yang belum lengkap
              </label>
              {chosen.length > 0 && (
                <div className="flex flex-wrap items-center gap-2 sm:ml-auto">
                  <span className="text-sm text-slate-600">
                    <b>{chosen.length}</b> siswa dipilih:
                  </span>
                  <Button size="sm" variant="secondary" onClick={() => setBulk('extra')}>
                    Isi ekskul
                  </Button>
                  <Button size="sm" variant="secondary" onClick={() => setBulk('note')}>
                    Isi catatan
                  </Button>
                  <Tooltip text="Kotak Sakit/Izin/Tanpa keterangan yang masih kosong diisi 0 hari. Angka yang sudah ada tidak berubah.">
                    <Button size="sm" variant="secondary" onClick={fillZero}>
                      Kosong = 0 hari
                    </Button>
                  </Tooltip>
                </div>
              )}
            </div>
            {rows.length === 0 ? (
              <p className="px-4 py-10 text-center text-sm text-slate-500">
                {data.students.length
                  ? 'Semua siswa sudah lengkap.'
                  : 'Rombel ini belum punya anggota (Pengaturan > Rombel > Anggota).'}
              </p>
            ) : (
              <ul className="divide-y divide-slate-100">
                {rows.map((s, row) => {
                  const missing = missingParts(s)
                  return (
                    <li
                      key={s.id}
                      className="grid gap-3 px-4 py-3 focus-within:bg-brand-50/60 lg:grid-cols-[minmax(0,14rem)_auto_minmax(0,1fr)_minmax(0,13rem)_auto] lg:items-start"
                    >
                      <div className="flex items-start gap-2.5">
                        {data.can_edit && (
                          <input
                            type="checkbox"
                            className="mt-1"
                            aria-label={`Pilih ${s.full_name}`}
                            checked={picked.has(s.id)}
                            onChange={() => togglePick(s.id)}
                          />
                        )}
                        <div className="min-w-0">
                          <p className="font-semibold text-slate-900">
                            <span className="mr-1.5 font-normal text-slate-400">{s.number}</span>
                            {s.full_name}
                          </p>
                          <p
                            className={`text-xs ${missing.length ? 'text-amber-700' : 'text-ok-700'}`}
                          >
                            {missing.length ? `Belum: ${missing.join(', ')}` : 'Lengkap'}
                          </p>
                        </div>
                      </div>
                      <div className="flex gap-2">
                        {DAY_FIELDS.map(([field, label, title], col) => (
                          <label key={field} className="text-center text-xs text-slate-500">
                            {data.can_edit ? (
                              <InlineField
                                value={s[field]}
                                parse={parseDays}
                                onSave={(value) => saveField(s.id, { [field]: value })}
                                label={`${title} ${s.full_name} (hari)`}
                                errorText="Isi jumlah hari 0-200"
                                inputMode="numeric"
                                data-cell={`${row}:${col}`}
                                onFocus={(e) => e.target.select()}
                                onKeyDown={(e) => onDayKey(e, row, col)}
                                className="block h-9 w-12 text-center tabular-nums"
                              />
                            ) : (
                              <span className="block h-9 w-12 pt-1.5 text-sm font-semibold text-slate-800">
                                {s[field] ?? '-'}
                              </span>
                            )}
                            {label}
                          </label>
                        ))}
                      </div>
                      {data.can_edit ? (
                        <InlineField
                          multiline
                          rows={2}
                          value={s.homeroom_note}
                          parse={(text) => ({ ok: true, value: text.trim() })}
                          onSave={(value) => saveField(s.id, { homeroom_note: value })}
                          label={`Catatan wali kelas ${s.full_name}`}
                          errorText="Catatan belum tersimpan"
                          maxLength={data.note_limit}
                          placeholder="Tulis catatan wali kelas…"
                          className="w-full px-3 py-2"
                        />
                      ) : (
                        <p className="text-sm text-slate-700">{s.homeroom_note || '-'}</p>
                      )}
                      <div className="space-y-1.5 text-xs text-slate-600">
                        <div className="flex flex-wrap gap-1">
                          {s.extras.length === 0 && 'Belum ada ekskul'}
                          {s.extras.map((e) => (
                            <Badge key={e.id} color="blue">
                              {e.name}
                              {e.score !== null && ` ${e.score}`}
                            </Badge>
                          ))}
                        </div>
                        <p title={s.co_curricular}>
                          Kokurikuler:{' '}
                          {s.co_curricular ? s.co_curricular_predicate || 'terisi' : '-'}
                          {s.co_curricular_edited && ' (diedit)'}
                        </p>
                      </div>
                      <Button size="sm" variant="secondary" onClick={() => setEditing(s)}>
                        {data.can_edit ? (
                          <Pencil className="size-3.5" aria-hidden="true" />
                        ) : (
                          <Eye className="size-3.5" aria-hidden="true" />
                        )}
                        Rincian
                      </Button>
                    </li>
                  )
                })}
              </ul>
            )}
            <p className="border-t border-slate-100 px-4 py-3 text-xs text-slate-500">
              S = Sakit, I = Izin, A = Tanpa keterangan, dalam hari; kosong dicetak &quot;0
              Hari&quot;.{' '}
              {data.can_edit && 'Tersimpan otomatis saat pindah kotak; Enter ke siswa berikutnya.'}
            </p>
          </div>
        </>
      )}
      {bulk && data && (
        <BulkFillModal
          kind={bulk}
          students={chosen}
          sheet={data}
          onClose={() => setBulk('')}
          onSave={async (records) => {
            await save(records)
            setBulk('')
            setPicked(new Set())
          }}
        />
      )}
      {editing && data && (
        <HomeroomStudentModal
          student={editing}
          sheet={data}
          onClose={() => setEditing(null)}
          onSave={save}
        />
      )}
    </section>
  )
}
