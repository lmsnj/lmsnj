import { Pencil, Plus, Trash2 } from 'lucide-react'
import { useState } from 'react'
import useFetch from '../../hooks/useFetch'
import useFormSubmit from '../../hooks/useFormSubmit'
import Alert from '../Alert'
import Button from '../Button'
import DataTable from '../DataTable'
import DeleteDialog from '../DeleteDialog'
import FormModal from '../FormModal'
import SelectField from '../SelectField'
import TextAreaField from '../TextAreaField'
import TextField from '../TextField'

/**
 * Panel daftar + tambah/ubah/hapus untuk data pengaturan rapor yang bentuknya sederhana.
 *
 * - `fields`: [{ name, label, type: text|number|date|select|textarea|custom, options, hint,
 *              nullable (kosong dikirim null), render(form, setValue, errors) untuk custom }]
 * - `emptyForm`: isian awal saat Tambah; `toForm(row)`: isian saat Ubah (bawaan = row).
 * - `canEdit`: false = hanya lihat (tombol disembunyikan; backend tetap memeriksa).
 * - `rowActions(row, reload)`: tombol tambahan per baris; `headerActions(reload)`: tombol di atas tabel.
 */
export default function CrudPanel({
  title,
  description,
  api,
  params = null,
  columns,
  fields,
  emptyForm,
  toForm = (row) => row,
  canEdit,
  rowActions,
  headerActions,
  deleteMessage = (row) => `Data "${row.name ?? row.id}" akan dihapus.`,
  onChanged,
}) {
  const list = useFetch(api.list, params)
  const [editing, setEditing] = useState(null) // { id?, form }
  const [removing, setRemoving] = useState(null)
  const [notice, setNotice] = useState('')

  const changed = (message) => {
    list.reload()
    setNotice(message)
    onChanged?.()
  }

  const { submit, submitting, errors, generalError } = useFormSubmit(async () => {
    const data = { ...editing.form }
    for (const field of fields) {
      if (field.nullable && data[field.name] === '') data[field.name] = null
      if (field.type === 'number' && data[field.name] !== null && data[field.name] !== '') {
        data[field.name] = Number(data[field.name])
      }
    }
    if (editing.id) await api.update(editing.id, data)
    else await api.create(data)
    setEditing(null)
    changed(editing.id ? 'Perubahan disimpan.' : 'Data ditambahkan.')
  })

  const setValue = (name, value) =>
    setEditing((current) => ({ ...current, form: { ...current.form, [name]: value } }))

  const renderField = (field) => {
    const value = editing.form[field.name] ?? ''
    const common = {
      label: field.label,
      hint: field.hint,
      error: errors[field.name],
      value: value === null ? '' : String(value),
      onChange: (e) => setValue(field.name, e.target.value),
      required: field.required,
    }
    if (field.type === 'custom')
      return <div key={field.name}>{field.render(editing.form, setValue, errors)}</div>
    if (field.type === 'select')
      return <SelectField key={field.name} {...common} options={field.options} />
    if (field.type === 'textarea')
      return <TextAreaField key={field.name} {...common} rows={field.rows ?? 3} />
    return (
      <TextField
        key={field.name}
        {...common}
        type={field.type ?? 'text'}
        min={field.min}
        max={field.max}
      />
    )
  }

  const tableColumns = [
    ...columns,
    ...(canEdit || rowActions
      ? [
          {
            header: '',
            className: 'text-right whitespace-nowrap',
            cell: (row) => (
              <div className="flex justify-end gap-1">
                {rowActions?.(row, list.reload, setNotice)}
                {canEdit && (
                  <>
                    <button
                      type="button"
                      onClick={() => setEditing({ id: row.id, form: toForm(row) })}
                      className="rounded-lg p-2 text-slate-500 hover:bg-slate-100 hover:text-brand-700"
                      aria-label="Ubah"
                    >
                      <Pencil className="size-4" />
                    </button>
                    <button
                      type="button"
                      onClick={() => setRemoving(row)}
                      className="rounded-lg p-2 text-slate-400 hover:bg-red-50 hover:text-red-600"
                      aria-label="Hapus"
                    >
                      <Trash2 className="size-4" />
                    </button>
                  </>
                )}
              </div>
            ),
          },
        ]
      : []),
  ]

  return (
    <section className="rounded-xl bg-white p-4 shadow-sm ring-1 ring-slate-200 sm:p-5">
      <div className="mb-4 flex flex-wrap items-start justify-between gap-3">
        <div>
          <h2 className="text-lg font-semibold text-slate-900">{title}</h2>
          {description && <p className="text-sm text-slate-500">{description}</p>}
        </div>
        <div className="flex flex-wrap gap-2">
          {headerActions?.(list.reload, setNotice)}
          {canEdit && (
            <Button size="sm" onClick={() => setEditing({ form: { ...emptyForm } })}>
              <Plus className="size-3.5" aria-hidden="true" /> Tambah
            </Button>
          )}
        </div>
      </div>
      <Alert type="success" className="mb-3">
        {notice}
      </Alert>
      <Alert type="error" className="mb-3">
        {list.error}
      </Alert>
      <div className="overflow-x-auto">
        <DataTable columns={tableColumns} rows={list.data} loading={list.loading} />
      </div>
      {editing && (
        <FormModal
          title={editing.id ? `Ubah ${title}` : `Tambah ${title}`}
          onClose={() => setEditing(null)}
          onSubmit={submit}
          submitting={submitting}
          error={generalError || errors.detail}
        >
          {fields.map(renderField)}
        </FormModal>
      )}
      <DeleteDialog
        item={removing}
        title={`Hapus ${title}`}
        message={deleteMessage}
        onDelete={(row) => api.remove(row.id)}
        onDeleted={() => {
          setRemoving(null)
          changed('Data dihapus.')
        }}
        onClose={() => setRemoving(null)}
      />
    </section>
  )
}
