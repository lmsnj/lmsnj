import { ArrowDown, ArrowUp, ListChecks, Pencil, Plus, Trash2 } from 'lucide-react'
import { useState } from 'react'
import { examRequirementsApi } from '../../api/exams'
import { usersApi } from '../../api/users'
import Alert from '../../components/Alert'
import Badge from '../../components/Badge'
import Button from '../../components/Button'
import DeleteDialog from '../../components/DeleteDialog'
import FormModal from '../../components/FormModal'
import SelectField from '../../components/SelectField'
import TextField from '../../components/TextField'
import useFetch from '../../hooks/useFetch'
import useFormSubmit from '../../hooks/useFormSubmit'
import {
  checkerLabel,
  REQUIREMENT_CHECKERS,
  REQUIREMENT_KINDS,
  requirementLabel,
} from '../../utils/exams'

const TEACHERS = { role: 'teacher', is_active: true, page_size: 500, ordering: 'full_name' }

function requirementToForm(requirement) {
  return {
    label: requirement?.label ?? '',
    description: requirement?.description ?? '',
    kind: requirement?.kind ?? 'check',
    minimum: requirement?.minimum ?? '',
    unit: requirement?.unit ?? '',
    allow_not_applicable: requirement?.allow_not_applicable ?? false,
    checker: requirement?.checker ?? 'admin',
    checkers: requirement?.checkers ?? [],
  }
}

// Tambah/ubah satu syarat tambahan (nama, jenis centang/angka, pemeriksa).
function RequirementFormModal({ eventId, requirement, onClose, onSaved }) {
  const [form, setForm] = useState(() => requirementToForm(requirement))
  const teachers = useFetch(usersApi.list, TEACHERS)
  const locked = requirement?.result_count > 0
  const { submit, submitting, errors, generalError } = useFormSubmit(async () => {
    const payload = {
      ...form,
      minimum: form.kind === 'number' && form.minimum !== '' ? form.minimum : null,
    }
    if (requirement) await examRequirementsApi.update(requirement.id, payload)
    else await examRequirementsApi.create({ ...payload, event: eventId })
    onSaved(requirement ? 'Syarat diperbarui.' : 'Syarat ditambahkan.')
  })
  const set = (name, value) => setForm({ ...form, [name]: value })
  const toggleChecker = (id) =>
    set(
      'checkers',
      form.checkers.includes(id) ? form.checkers.filter((c) => c !== id) : [...form.checkers, id],
    )
  const teacherList = teachers.data?.results ?? []

  return (
    <FormModal
      title={requirement ? 'Ubah Syarat Tambahan' : 'Tambah Syarat Tambahan'}
      onClose={onClose}
      onSubmit={submit}
      submitting={submitting}
      error={generalError}
    >
      <TextField
        label="Nama syarat"
        value={form.label}
        onChange={(e) => set('label', e.target.value)}
        error={errors.label}
        placeholder="Lunas Kos Makan Santri Wilayah Pusat sampai Desember 2026"
        maxLength={150}
        required
      />
      <TextField
        label="Keterangan (opsional)"
        value={form.description}
        onChange={(e) => set('description', e.target.value)}
        error={errors.description}
        placeholder="Mis. dicek dari buku kas wilayah"
        maxLength={255}
      />
      <SelectField
        label="Jenis isian"
        value={form.kind}
        onChange={(e) => set('kind', e.target.value)}
        options={REQUIREMENT_KINDS}
        error={errors.kind}
        hint={locked ? 'Jenis tidak bisa diubah karena sudah ada isian siswa.' : undefined}
        disabled={locked}
      />
      {form.kind === 'number' && (
        <div className="grid gap-4 sm:grid-cols-2">
          <TextField
            label="Batas minimal"
            type="number"
            min="0"
            step="any"
            value={form.minimum}
            onChange={(e) => set('minimum', e.target.value)}
            error={errors.minimum}
            placeholder="90"
            required
          />
          <TextField
            label="Satuan (opsional)"
            value={form.unit}
            onChange={(e) => set('unit', e.target.value)}
            error={errors.unit}
            placeholder="%"
            maxLength={10}
          />
        </div>
      )}
      <label className="flex items-start gap-2 text-sm text-slate-700">
        <input
          type="checkbox"
          checked={form.allow_not_applicable}
          onChange={(e) => set('allow_not_applicable', e.target.checked)}
          className="mt-0.5 size-4 rounded text-brand-600"
        />
        <span>
          Boleh ditandai &quot;Tidak berlaku&quot;
          <span className="block text-xs text-slate-500">
            Untuk syarat yang hanya berlaku bagi sebagian siswa, mis. lunas Kos Makan hanya untuk
            santri Wilayah Pusat.
          </span>
        </span>
      </label>
      <SelectField
        label="Pemeriksa (yang mengisi)"
        value={form.checker}
        onChange={(e) => set('checker', e.target.value)}
        options={REQUIREMENT_CHECKERS}
        error={errors.checker}
        hint="Admin selalu boleh mengisi semua syarat."
      />
      {form.checker === 'users' && (
        <fieldset>
          <legend className="mb-1 text-sm font-medium text-slate-700">Petugas</legend>
          {teachers.loading && !teachers.data ? (
            <p className="text-sm text-slate-500">Memuat daftar guru…</p>
          ) : (
            <div className="max-h-48 space-y-1 overflow-y-auto rounded-lg p-2 ring-1 ring-slate-300">
              {teacherList.map((teacher) => (
                <label key={teacher.id} className="flex items-center gap-2 text-sm text-slate-700">
                  <input
                    type="checkbox"
                    checked={form.checkers.includes(teacher.id)}
                    onChange={() => toggleChecker(teacher.id)}
                    className="size-4 rounded text-brand-600"
                  />
                  {teacher.full_name}
                </label>
              ))}
            </div>
          )}
          {errors.checkers && <p className="mt-1 text-xs text-red-600">{errors.checkers}</p>}
          <p className="mt-1 text-xs text-slate-500">
            Petugas membuka acara ini dari menu Kartu Ujian dan hanya bisa mengisi syarat ini, di
            semua kelas.
          </p>
        </fieldset>
      )}
    </FormModal>
  )
}

// Daftar syarat tambahan satu acara (khusus admin): tambah, ubah, hapus, ubah urutan.
export default function ExamRequirementsPanel({ eventId, onChanged }) {
  const requirements = useFetch(examRequirementsApi.list, eventId)
  const [editing, setEditing] = useState(null) // {} = baru
  const [deleting, setDeleting] = useState(null)
  const [error, setError] = useState('')
  const list = requirements.data ?? []

  const changed = (message) => {
    setEditing(null)
    requirements.reload()
    onChanged(message)
  }
  const move = async (index, step) => {
    const ids = list.map((r) => r.id)
    ;[ids[index], ids[index + step]] = [ids[index + step], ids[index]]
    try {
      await examRequirementsApi.reorder(eventId, ids)
      changed('Urutan syarat diubah.')
    } catch {
      setError('Urutan gagal diubah. Coba lagi.')
    }
  }

  return (
    <section className="mb-6 rounded-xl bg-white p-4 shadow-sm ring-1 ring-slate-200">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="flex items-center gap-2 text-sm font-semibold text-slate-900">
            <ListChecks className="size-4 text-brand-600" aria-hidden="true" /> Syarat tambahan
          </h2>
          <p className="text-xs text-slate-500">
            Syarat yang diisi petugas per siswa (centang atau angka). Siswa yang belum diisi
            dianggap belum memenuhi.
          </p>
        </div>
        <Button size="sm" onClick={() => setEditing({})}>
          <Plus className="size-4" aria-hidden="true" /> Tambah Syarat
        </Button>
      </div>
      <Alert type="error" className="mt-3">
        {requirements.error || error}
      </Alert>
      {list.length > 0 && (
        <ol className="mt-3 divide-y divide-slate-100">
          {list.map((requirement, index) => (
            <li key={requirement.id} className="flex flex-wrap items-center gap-3 py-2">
              <span className="w-6 text-sm text-slate-400">{index + 1}.</span>
              <div className="min-w-0 flex-1">
                <p className="text-sm font-medium text-slate-900">
                  {requirementLabel(requirement)}
                </p>
                <p className="text-xs text-slate-500">
                  Diisi: {checkerLabel(requirement)}
                  {requirement.allow_not_applicable && ' • boleh "Tidak berlaku"'}
                  {requirement.description && ` • ${requirement.description}`}
                </p>
              </div>
              <Badge color="gray">{requirement.result_count} isian</Badge>
              <div className="flex items-center">
                <Button
                  variant="ghost"
                  size="sm"
                  disabled={index === 0}
                  onClick={() => move(index, -1)}
                  title="Naikkan"
                >
                  <ArrowUp className="size-4" aria-hidden="true" />
                  <span className="sr-only">Naikkan {requirement.label}</span>
                </Button>
                <Button
                  variant="ghost"
                  size="sm"
                  disabled={index === list.length - 1}
                  onClick={() => move(index, 1)}
                  title="Turunkan"
                >
                  <ArrowDown className="size-4" aria-hidden="true" />
                  <span className="sr-only">Turunkan {requirement.label}</span>
                </Button>
                <Button
                  variant="ghost"
                  size="sm"
                  onClick={() => setEditing(requirement)}
                  title="Ubah"
                >
                  <Pencil className="size-4" aria-hidden="true" />
                  <span className="sr-only">Ubah {requirement.label}</span>
                </Button>
                <Button
                  variant="ghost"
                  size="sm"
                  onClick={() => setDeleting(requirement)}
                  title="Hapus"
                >
                  <Trash2 className="size-4 text-red-600" aria-hidden="true" />
                  <span className="sr-only">Hapus {requirement.label}</span>
                </Button>
              </div>
            </li>
          ))}
        </ol>
      )}
      {editing && (
        <RequirementFormModal
          eventId={eventId}
          requirement={editing.id ? editing : null}
          onClose={() => setEditing(null)}
          onSaved={changed}
        />
      )}
      <DeleteDialog
        item={deleting}
        title="Hapus Syarat"
        message={(r) =>
          `Hapus syarat "${r.label}"?${r.result_count ? ` ${r.result_count} isian siswa ikut terhapus.` : ''}`
        }
        onDelete={(r) => examRequirementsApi.remove(r.id)}
        onDeleted={() => {
          setDeleting(null)
          changed('Syarat dihapus.')
        }}
        onClose={() => setDeleting(null)}
      />
    </section>
  )
}
