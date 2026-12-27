import { ArrowDown, ArrowUp, Pencil, Plus, RefreshCw, Trash2 } from 'lucide-react'
import { useEffect, useState } from 'react'
import { conversionApi } from '../../../api/rapor'
import Alert from '../../../components/Alert'
import Badge from '../../../components/Badge'
import Button from '../../../components/Button'
import DeleteDialog from '../../../components/DeleteDialog'
import FormModal from '../../../components/FormModal'
import SelectField from '../../../components/SelectField'
import Spinner from '../../../components/Spinner'
import TextField from '../../../components/TextField'
import useDebounce from '../../../hooks/useDebounce'
import useFetch from '../../../hooks/useFetch'
import useFormSubmit from '../../../hooks/useFormSubmit'
import { getErrorMessage } from '../../../utils/errors'
import { CONVERSION_DEFAULTS, formatDay, recomputeSummaryText } from '../../../utils/rapor'

// Pengaturan > Aturan Konversi Nilai (RPT-I01..I03): nilai murni -> nilai rapor resmi (untuk dinas).
// Satu aturan = cakupan + tanggal berlaku + rangkaian langkah (dijalankan berurutan). Cakupan paling khusus yang
// dipakai (mapel > jurusan > jenjang > sekolah). Tanpa aturan = resmi sama dengan murni.

const PARAM_FIELDS = {
  min_threshold: [
    ['threshold', 'Jika murni kurang dari'],
    ['replacement', 'maka resmi menjadi'],
  ],
  scale: [
    ['from_min', 'Murni dari'],
    ['from_max', 'Murni sampai'],
    ['to_min', 'Resmi dari'],
    ['to_max', 'Resmi sampai'],
  ],
  round: [['step', 'Kelipatan']],
}

const today = () => new Date().toISOString().slice(0, 10)

function targetOf(set) {
  return {
    scope: set.scope,
    grade: set.grade,
    program: set.program,
    subject: set.subject,
    effective_from: set.effective_from,
  }
}

function StepEditor({ step, index, count, kinds, roundModes, onChange, onMove, onRemove }) {
  const setParam = (key, value) => onChange({ ...step, params: { ...step.params, [key]: value } })
  return (
    <div className="space-y-2 rounded-lg bg-slate-50 p-3 ring-1 ring-slate-200">
      <div className="flex flex-wrap items-end gap-2">
        <SelectField
          className="min-w-48 flex-1"
          label={`Langkah ${index + 1}`}
          value={step.kind}
          onChange={(e) =>
            onChange({ kind: e.target.value, params: { ...CONVERSION_DEFAULTS[e.target.value] } })
          }
          options={kinds.map((k) => ({ value: k.value, label: k.label }))}
        />
        <Button
          size="sm"
          variant="secondary"
          disabled={index === 0}
          onClick={() => onMove(-1)}
          aria-label="Naikkan langkah"
        >
          <ArrowUp className="size-3.5" aria-hidden="true" />
        </Button>
        <Button
          size="sm"
          variant="secondary"
          disabled={index === count - 1}
          onClick={() => onMove(1)}
          aria-label="Turunkan langkah"
        >
          <ArrowDown className="size-3.5" aria-hidden="true" />
        </Button>
        <Button
          size="sm"
          variant="secondary"
          disabled={count === 1}
          onClick={onRemove}
          aria-label="Hapus langkah"
        >
          <Trash2 className="size-3.5" aria-hidden="true" />
        </Button>
      </div>
      <div className="grid grid-cols-2 gap-2 sm:grid-cols-4">
        {step.kind === 'round' && (
          <SelectField
            label="Bulatkan"
            value={step.params.mode ?? 'nearest'}
            onChange={(e) => setParam('mode', e.target.value)}
            options={roundModes.map((m) => ({ value: m.value, label: m.label }))}
          />
        )}
        {(PARAM_FIELDS[step.kind] ?? []).map(([key, label]) => (
          <TextField
            key={key}
            label={label}
            inputMode="numeric"
            value={step.params[key] ?? ''}
            onChange={(e) => setParam(key, e.target.value === '' ? '' : Number(e.target.value))}
          />
        ))}
      </div>
    </div>
  )
}

function RuleFormModal({ initial, options, programs, subjects, onClose, onSaved }) {
  const [form, setForm] = useState(initial)
  const set = (key, value) => setForm((old) => ({ ...old, [key]: value }))
  const setStep = (index, step) =>
    set(
      'steps',
      form.steps.map((s, i) => (i === index ? step : s)),
    )
  const moveStep = (index, delta) => {
    const steps = [...form.steps]
    ;[steps[index], steps[index + delta]] = [steps[index + delta], steps[index]]
    set('steps', steps)
  }

  // Pratinjau dari server (aturan hitung sama persis dengan yang disimpan), ditunda agar tidak tiap ketukan.
  const [samples, setSamples] = useState('')
  const previewKey = useDebounce(JSON.stringify({ steps: form.steps, samples }), 400)
  const [preview, setPreview] = useState({ rows: [], error: '' })
  useEffect(() => {
    let alive = true
    const { steps, samples: extra } = JSON.parse(previewKey)
    const custom = extra
      .split(/[\s,;]+/)
      .map(Number)
      .filter((n) => Number.isInteger(n) && n >= 0 && n <= 100)
    conversionApi
      .preview({ steps, samples: custom.length ? [...options.samples, ...custom] : undefined })
      .then((data) => alive && setPreview({ rows: data.rows, error: '' }))
      .catch((err) => alive && setPreview({ rows: [], error: getErrorMessage(err) }))
    return () => {
      alive = false
    }
  }, [previewKey, options.samples])

  const { submit, submitting, errors, generalError } = useFormSubmit(async () => {
    const result = await conversionApi.save(form)
    onSaved(result)
  })

  return (
    <FormModal
      title={initial.original ? 'Ubah Aturan Konversi' : 'Tambah Aturan Konversi'}
      onClose={onClose}
      onSubmit={submit}
      submitting={submitting}
      error={generalError}
      size="lg"
    >
      <div className="grid gap-3 sm:grid-cols-2">
        <SelectField
          label="Cakupan"
          value={form.scope}
          error={errors.scope}
          onChange={(e) => set('scope', e.target.value)}
          options={options.scopes}
        />
        {form.scope === 'grade' && (
          <SelectField
            label="Tingkat"
            value={form.grade ?? ''}
            error={errors.grade}
            onChange={(e) => set('grade', e.target.value)}
            options={[
              { value: '', label: 'Pilih tingkat...' },
              ...options.grades.map((g) => ({ value: g, label: g })),
            ]}
          />
        )}
        {form.scope === 'program' && (
          <SelectField
            label="Jurusan"
            value={form.program ? String(form.program) : ''}
            error={errors.program}
            onChange={(e) => set('program', Number(e.target.value) || null)}
            options={[
              { value: '', label: 'Pilih jurusan...' },
              ...(programs ?? []).map((p) => ({ value: String(p.id), label: p.code })),
            ]}
          />
        )}
        {form.scope === 'subject' && (
          <SelectField
            label="Mapel"
            value={form.subject ? String(form.subject) : ''}
            error={errors.subject}
            onChange={(e) => set('subject', Number(e.target.value) || null)}
            options={[
              { value: '', label: 'Pilih mapel...' },
              ...(subjects ?? []).map((s) => ({
                value: String(s.id),
                label: `${s.name} (${s.code})`,
              })),
            ]}
          />
        )}
        <TextField
          label="Berlaku mulai"
          type="date"
          value={form.effective_from}
          error={errors.effective_from}
          hint="Berlaku untuk semester yang berakhir pada/sesudah tanggal ini."
          onChange={(e) => set('effective_from', e.target.value)}
        />
      </div>
      <div className="space-y-2">
        <p className="text-sm font-medium text-slate-700">
          Langkah aturan (dijalankan berurutan dari atas)
        </p>
        {form.steps.map((step, index) => (
          <StepEditor
            key={index}
            step={step}
            index={index}
            count={form.steps.length}
            kinds={options.kinds}
            roundModes={options.round_modes}
            onChange={(value) => setStep(index, value)}
            onMove={(delta) => moveStep(index, delta)}
            onRemove={() =>
              set(
                'steps',
                form.steps.filter((_, i) => i !== index),
              )
            }
          />
        ))}
        {errors.steps && <Alert type="error">{[].concat(errors.steps).join(' ')}</Alert>}
        <Button
          size="sm"
          variant="secondary"
          disabled={form.steps.length >= 10}
          onClick={() =>
            set('steps', [
              ...form.steps,
              { kind: 'round', params: { ...CONVERSION_DEFAULTS.round } },
            ])
          }
        >
          <Plus className="size-3.5" aria-hidden="true" /> Tambah langkah
        </Button>
      </div>
      <div className="space-y-2 rounded-lg p-3 ring-1 ring-slate-200">
        <p className="text-sm font-medium text-slate-700">Pratinjau (belum disimpan)</p>
        <TextField
          label="Coba nilai murni lain"
          placeholder="mis. 38, 64, 79"
          value={samples}
          onChange={(e) => setSamples(e.target.value)}
        />
        {preview.error ? (
          <Alert type="warning">{preview.error}</Alert>
        ) : (
          <div className="overflow-x-auto">
            <table className="text-sm">
              <tbody>
                <tr>
                  <th className="pr-3 text-left font-medium text-slate-500">Murni</th>
                  {preview.rows.map((r) => (
                    <td key={r.pure} className="px-2 text-center text-slate-600">
                      {r.pure}
                    </td>
                  ))}
                </tr>
                <tr>
                  <th className="pr-3 text-left font-medium text-slate-500">Resmi</th>
                  {preview.rows.map((r) => (
                    <td
                      key={r.pure}
                      className={`px-2 text-center font-semibold ${
                        r.official !== r.pure ? 'text-amber-700' : 'text-slate-800'
                      }`}
                    >
                      {r.official}
                    </td>
                  ))}
                </tr>
              </tbody>
            </table>
          </div>
        )}
      </div>
    </FormModal>
  )
}

export default function ConversionRulesPanel({ canEdit, programs, subjects }) {
  const { data, error, reload } = useFetch(conversionApi.list)
  const [editing, setEditing] = useState(null)
  const [deleting, setDeleting] = useState(null)
  const [notice, setNotice] = useState('')
  const [busy, setBusy] = useState(false)

  const saved = (result) => {
    setEditing(null)
    setDeleting(null)
    setNotice(`Aturan disimpan. ${recomputeSummaryText(result.recompute)}`)
    reload()
  }
  const recompute = async () => {
    setBusy(true)
    try {
      setNotice(`Dihitung ulang: ${recomputeSummaryText(await conversionApi.recompute())}`)
    } catch (err) {
      setNotice(getErrorMessage(err))
    } finally {
      setBusy(false)
    }
  }

  if (error) return <Alert type="error">{error}</Alert>
  if (!data)
    return (
      <div className="py-10 text-center text-brand-600">
        <Spinner className="size-6" />
      </div>
    )

  const blank = {
    scope: 'school',
    grade: '',
    program: null,
    subject: null,
    effective_from: today(),
    steps: [{ kind: 'min_threshold', params: { ...CONVERSION_DEFAULTS.min_threshold } }],
  }

  return (
    <div className="space-y-4">
      <div className="rounded-xl bg-white p-4 shadow-sm ring-1 ring-slate-200">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div className="min-w-0">
            <p className="font-semibold text-slate-800">Aturan Konversi Nilai</p>
            <p className="mt-1 max-w-2xl text-sm text-slate-500">
              Sekolah memakai dua versi nilai: <b>Nilai Murni</b> (asli dari asesmen LMS / guru,
              untuk internal) dan <b>Nilai Rapor Resmi</b> (untuk dinas & siswa). Nilai resmi
              dihitung dari nilai murni dengan aturan di bawah; nilai murni tidak pernah diubah.
              Aturan paling khusus yang dipakai: mapel → jurusan → jenjang → seluruh sekolah. Tanpa
              aturan, nilai resmi sama dengan nilai murni.
            </p>
          </div>
          {canEdit && (
            <div className="flex flex-wrap gap-2">
              <Button variant="secondary" onClick={recompute} loading={busy}>
                <RefreshCw className="size-4" aria-hidden="true" /> Hitung Ulang
              </Button>
              <Button onClick={() => setEditing(blank)}>
                <Plus className="size-4" aria-hidden="true" /> Tambah Aturan
              </Button>
            </div>
          )}
        </div>
      </div>
      {notice && <Alert type="success">{notice}</Alert>}
      {!data.rule_sets.length ? (
        <Alert type="info">
          Belum ada aturan: nilai rapor resmi = nilai murni (aturan bawaan &quot;sama&quot;).
        </Alert>
      ) : (
        <ul className="space-y-3">
          {data.rule_sets.map((set) => (
            <li
              key={set.key}
              className="flex flex-wrap items-start justify-between gap-3 rounded-xl bg-white p-4 shadow-sm ring-1 ring-slate-200"
            >
              <div className="min-w-0 space-y-1">
                <div className="flex flex-wrap items-center gap-2">
                  <Badge color="blue">{set.scope_label}</Badge>
                  <span className="font-semibold text-slate-800">{set.target_label}</span>
                  <span className="text-sm text-slate-500">
                    berlaku mulai {formatDay(set.effective_from)}
                  </span>
                </div>
                <ol className="list-decimal pl-5 text-sm text-slate-700">
                  {set.summary.map((text, i) => (
                    <li key={i}>{text}</li>
                  ))}
                </ol>
                {set.created_by && (
                  <p className="text-xs text-slate-400">Dibuat {set.created_by}</p>
                )}
              </div>
              {canEdit && (
                <div className="flex gap-2">
                  <Button
                    size="sm"
                    variant="secondary"
                    onClick={() =>
                      setEditing({ ...targetOf(set), steps: set.steps, original: targetOf(set) })
                    }
                  >
                    <Pencil className="size-3.5" aria-hidden="true" /> Ubah
                  </Button>
                  <Button size="sm" variant="secondary" onClick={() => setDeleting(set)}>
                    <Trash2 className="size-3.5" aria-hidden="true" /> Hapus
                  </Button>
                </div>
              )}
            </li>
          ))}
        </ul>
      )}
      {editing && (
        <RuleFormModal
          initial={editing}
          options={data}
          programs={programs}
          subjects={subjects}
          onClose={() => setEditing(null)}
          onSaved={saved}
        />
      )}
      <DeleteDialog
        item={deleting}
        title="Hapus Aturan Konversi"
        message={(set) =>
          `Hapus aturan ${set.target_label} (berlaku mulai ${formatDay(set.effective_from)})? Nilai resmi dihitung ulang; nilai yang diubah manual tetap.`
        }
        onDelete={(set) => conversionApi.remove(targetOf(set))}
        onDeleted={() => {
          setDeleting(null)
          setNotice('Aturan dihapus dan nilai resmi dihitung ulang.')
          reload()
        }}
        onClose={() => setDeleting(null)}
      />
    </div>
  )
}
