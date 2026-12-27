import { Pencil, Plus, Trash2 } from 'lucide-react'
import { useState } from 'react'
import { pklApi } from '../../../api/rapor'
import Alert from '../../../components/Alert'
import Button from '../../../components/Button'
import DeleteDialog from '../../../components/DeleteDialog'
import FormModal from '../../../components/FormModal'
import SelectField from '../../../components/SelectField'
import Spinner from '../../../components/Spinner'
import TextAreaField from '../../../components/TextAreaField'
import TextField from '../../../components/TextField'
import useFetch from '../../../hooks/useFetch'
import useFormSubmit from '../../../hooks/useFormSubmit'

// Tujuan pembelajaran (TP) PKL per program keahlian + deskripsi capaian per predikat (sheet CAPAIAN PKL).
// Jumlah TP bebas; deskripsi nilai TP siswa dipilih otomatis dari predikat nilainya.

const loadObjectives = ({ program }) =>
  program ? pklApi.objectives({ program }) : Promise.resolve(null)

export default function PklObjectivesPanel({ canEdit, programs }) {
  const [program, setProgram] = useState('')
  const selected = program || String(programs?.[0]?.id ?? '')
  const list = useFetch(loadObjectives, { program: selected })
  const [editing, setEditing] = useState(null)
  const [deleting, setDeleting] = useState(null)
  const data = list.data

  return (
    <div className="space-y-4 rounded-xl bg-white p-4 shadow-sm ring-1 ring-slate-200 sm:p-5">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h2 className="text-lg font-semibold text-slate-900">Tujuan Pembelajaran PKL</h2>
          <p className="text-sm text-slate-500">
            TP dan deskripsi capaian per predikat untuk Rapor PKL. Bisa juga dibuat otomatis saat
            impor Leger PKL yang berisi sheet CAPAIAN PKL.
          </p>
        </div>
        <div className="flex flex-wrap items-end gap-2">
          <SelectField
            label="Program keahlian"
            value={selected}
            onChange={(e) => setProgram(e.target.value)}
            options={
              programs?.length
                ? programs.map((p) => ({
                    value: String(p.id),
                    label: `${p.code} – ${p.concentration}`,
                  }))
                : [{ value: '', label: 'Belum ada program' }]
            }
          />
          {canEdit && selected && (
            <Button onClick={() => setEditing({})}>
              <Plus className="size-4" aria-hidden="true" /> Tambah TP
            </Button>
          )}
        </div>
      </div>
      <Alert type="error">{list.error}</Alert>
      {list.loading && !data ? (
        <Spinner className="size-6 text-brand-600" />
      ) : !data ? null : data.objectives.length === 0 ? (
        <p className="py-6 text-center text-sm text-slate-500">
          Belum ada TP PKL untuk program ini.
        </p>
      ) : (
        <ol className="space-y-3">
          {data.objectives.map((objective, index) => (
            <li key={objective.id} className="rounded-lg p-3 ring-1 ring-slate-200">
              <div className="flex items-start justify-between gap-2">
                <p className="text-sm font-medium text-slate-800">
                  TP{index + 1}. {objective.statement}
                </p>
                {canEdit && (
                  <div className="flex shrink-0 gap-1">
                    <button
                      type="button"
                      onClick={() => setEditing(objective)}
                      className="rounded-lg p-2 text-slate-500 hover:bg-slate-100 hover:text-brand-700"
                      aria-label={`Ubah TP${index + 1}`}
                    >
                      <Pencil className="size-4" />
                    </button>
                    <button
                      type="button"
                      onClick={() => setDeleting(objective)}
                      className="rounded-lg p-2 text-slate-500 hover:bg-red-50 hover:text-red-600"
                      aria-label={`Hapus TP${index + 1}`}
                    >
                      <Trash2 className="size-4" />
                    </button>
                  </div>
                )}
              </div>
              <dl className="mt-2 grid gap-2 text-xs sm:grid-cols-3">
                {data.predicates.map((p) => (
                  <div key={p.id} className="rounded bg-slate-50 p-2">
                    <dt className="font-semibold text-slate-600">
                      {p.name} ({p.min_score}–{p.max_score})
                    </dt>
                    <dd className="text-slate-600">{objective.descriptions[p.id] || '-'}</dd>
                  </div>
                ))}
              </dl>
            </li>
          ))}
        </ol>
      )}
      {editing && data && (
        <ObjectiveForm
          objective={editing}
          program={selected}
          predicates={data.predicates}
          onClose={() => setEditing(null)}
          onSaved={() => {
            setEditing(null)
            list.reload()
          }}
        />
      )}
      <DeleteDialog
        item={deleting}
        title="Hapus TP PKL"
        message={
          deleting &&
          `Hapus "${deleting.statement}"? TP yang sudah punya nilai siswa tidak bisa dihapus.`
        }
        onDelete={(item) => pklApi.deleteObjective(item.id)}
        onDeleted={() => {
          setDeleting(null)
          list.reload()
        }}
        onClose={() => setDeleting(null)}
      />
    </div>
  )
}

function ObjectiveForm({ objective, program, predicates, onClose, onSaved }) {
  const [statement, setStatement] = useState(objective.statement ?? '')
  const [order, setOrder] = useState(objective.order ?? '')
  const [descriptions, setDescriptions] = useState(objective.descriptions ?? {})
  const { submit, submitting, errors, generalError } = useFormSubmit(async () => {
    const data = { statement, descriptions, ...(order !== '' && { order }) }
    if (objective.id) await pklApi.updateObjective(objective.id, data)
    else await pklApi.addObjective({ ...data, program })
    onSaved()
  })
  return (
    <FormModal
      title={objective.id ? 'Ubah TP PKL' : 'Tambah TP PKL'}
      onClose={onClose}
      onSubmit={submit}
      submitting={submitting}
      error={generalError}
    >
      <TextAreaField
        label="Rumusan tujuan pembelajaran"
        rows={3}
        value={statement}
        error={errors.statement}
        onChange={(e) => setStatement(e.target.value)}
      />
      {objective.id && (
        <TextField
          label="Urutan"
          type="number"
          min={0}
          value={order}
          onChange={(e) => setOrder(e.target.value)}
        />
      )}
      {predicates.length === 0 && (
        <Alert type="info">Belum ada predikat (Pengaturan &gt; Predikat).</Alert>
      )}
      {predicates.map((p) => (
        <TextAreaField
          key={p.id}
          label={`Deskripsi ${p.name} (${p.min_score}–${p.max_score})`}
          rows={2}
          value={descriptions[p.id] ?? ''}
          error={errors.descriptions}
          onChange={(e) => setDescriptions({ ...descriptions, [p.id]: e.target.value })}
        />
      ))}
    </FormModal>
  )
}
