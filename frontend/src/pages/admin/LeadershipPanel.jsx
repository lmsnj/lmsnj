import { Plus, ShieldCheck, Trash2 } from 'lucide-react'
import { useState } from 'react'
import { leadersApi } from '../../api/monitoring'
import { usersApi } from '../../api/users'
import Alert from '../../components/Alert'
import Button from '../../components/Button'
import DeleteDialog from '../../components/DeleteDialog'
import Spinner from '../../components/Spinner'
import { inputClass } from '../../components/TextField'
import useFetch from '../../hooks/useFetch'
import { getErrorMessage } from '../../utils/errors'

// Akses Pimpinan (Monitoring, Tahap 8) di tab Monitoring Pengaturan Pembelajaran: menempelkan
// jabatan (Kepala Sekolah, Waka, ...) ke akun guru/admin. Akun tetap berperan seperti biasa.

const fieldClass = `${inputClass} ring-slate-300`
const POSITIONS = [
  { value: 'kepala_sekolah', label: 'Kepala Sekolah' },
  { value: 'waka_kurikulum', label: 'Waka Kurikulum' },
  { value: 'waka_kesiswaan', label: 'Waka Kesiswaan' },
  { value: 'lainnya', label: 'Jabatan lainnya' },
]
const loadStaff = () =>
  usersApi
    .list({ role: 'teacher', is_active: true, page_size: 500 })
    .then((data) => data.results ?? data)

function PositionSelect({ value, onChange, label }) {
  return (
    <select
      aria-label={label}
      value={value}
      onChange={(e) => onChange(e.target.value)}
      className={`${fieldClass} max-w-48`}
    >
      {POSITIONS.map((position) => (
        <option key={position.value} value={position.value}>
          {position.label}
        </option>
      ))}
    </select>
  )
}

export default function LeadershipPanel({ onChanged }) {
  const leaders = useFetch(leadersApi.list)
  const staff = useFetch(loadStaff)
  const [draft, setDraft] = useState({ user: '', position: 'kepala_sekolah', note: '' })
  const [error, setError] = useState('')
  const [saving, setSaving] = useState(false)
  const [removing, setRemoving] = useState(null)

  const run = async (action, message) => {
    setSaving(true)
    setError('')
    try {
      await action()
      leaders.reload()
      onChanged(message)
      return true
    } catch (err) {
      setError(getErrorMessage(err))
      return false
    } finally {
      setSaving(false)
    }
  }
  const add = async () => {
    const ok = await run(() => leadersApi.create(draft), 'Akses pimpinan ditambahkan.')
    if (ok) setDraft({ user: '', position: 'kepala_sekolah', note: '' })
  }
  const taken = new Set((leaders.data ?? []).map((row) => row.user))
  const candidates = (staff.data ?? []).filter((user) => !taken.has(user.id))

  return (
    <section className="rounded-xl bg-white p-4 shadow-sm ring-1 ring-slate-200">
      <h3 className="flex items-center gap-2 font-semibold text-slate-900">
        <ShieldCheck className="size-5 text-brand-600" aria-hidden="true" /> Akses Pimpinan
      </h3>
      <p className="mb-3 text-sm text-slate-500">
        Akun guru yang menjabat Kepala Sekolah / Waka. Yang boleh membuka Monitoring = jabatan yang
        dicentang di "Jabatan yang boleh membuka Monitoring" di atas.
      </p>
      {error && (
        <Alert type="error" className="mb-3">
          {error}
        </Alert>
      )}
      {leaders.loading && !leaders.data ? (
        <Spinner className="size-5 text-brand-600" />
      ) : (
        <ul className="mb-4 space-y-2">
          {(leaders.data ?? []).length === 0 && (
            <li className="text-sm text-slate-500">Belum ada jabatan pimpinan.</li>
          )}
          {(leaders.data ?? []).map((row) => (
            <li
              key={row.id}
              className="flex flex-wrap items-center gap-3 rounded-lg p-2 ring-1 ring-slate-200"
            >
              <span className="min-w-40 flex-1 text-sm">
                <span className="font-medium text-slate-800">{row.user_name}</span>
                <span className="ml-1 text-xs text-slate-400">{row.user_role}</span>
              </span>
              <PositionSelect
                label={`Jabatan ${row.user_name}`}
                value={row.position}
                onChange={(position) =>
                  run(() => leadersApi.update(row.id, { position }), 'Jabatan diubah.')
                }
              />
              <label className="flex items-center gap-2 text-sm text-slate-600">
                <input
                  type="checkbox"
                  checked={row.is_active}
                  disabled={saving}
                  onChange={(e) =>
                    run(
                      () => leadersApi.update(row.id, { is_active: e.target.checked }),
                      'Status akses diubah.',
                    )
                  }
                  className="size-5 rounded border-slate-300 text-brand-600 focus:ring-brand-600"
                />
                Aktif
              </label>
              <button
                type="button"
                onClick={() => setRemoving(row)}
                className="rounded-lg p-2 text-slate-400 hover:bg-red-50 hover:text-red-600"
                aria-label={`Hapus akses ${row.user_name}`}
              >
                <Trash2 className="size-4" />
              </button>
            </li>
          ))}
        </ul>
      )}
      <div className="flex flex-wrap items-center gap-2">
        <select
          aria-label="Akun guru"
          value={draft.user}
          onChange={(e) => setDraft({ ...draft, user: e.target.value })}
          className={`${fieldClass} max-w-64`}
        >
          <option value="">Pilih akun guru...</option>
          {candidates.map((user) => (
            <option key={user.id} value={user.id}>
              {user.full_name}
            </option>
          ))}
        </select>
        <PositionSelect
          label="Jabatan baru"
          value={draft.position}
          onChange={(position) => setDraft({ ...draft, position })}
        />
        <Button size="sm" onClick={add} disabled={!draft.user} loading={saving}>
          <Plus className="size-3.5" aria-hidden="true" /> Tambah
        </Button>
      </div>
      <DeleteDialog
        item={removing}
        title="Hapus akses pimpinan"
        message={(row) => `Akses Monitoring ${row.user_name} dihapus. Akunnya tetap ada.`}
        onDelete={(row) => leadersApi.remove(row.id)}
        onDeleted={() => {
          setRemoving(null)
          leaders.reload()
          onChanged('Akses pimpinan dihapus.')
        }}
        onClose={() => setRemoving(null)}
      />
    </section>
  )
}
