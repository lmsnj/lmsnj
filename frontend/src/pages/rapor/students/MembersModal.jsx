import { ListOrdered, Plus, UserMinus } from 'lucide-react'
import { useState } from 'react'
import { classGroupsApi, studentsApi } from '../../../api/rapor'
import Alert from '../../../components/Alert'
import Button from '../../../components/Button'
import Modal from '../../../components/Modal'
import Spinner from '../../../components/Spinner'
import { inputClass } from '../../../components/TextField'
import useDebounce from '../../../hooks/useDebounce'
import useFetch from '../../../hooks/useFetch'
import { getErrorMessage } from '../../../utils/errors'

// Anggota rombel (RPT-A05): tambah dari buku induk, keluarkan, pindah rombel (riwayat tersimpan), nomor urut.

const fieldClass = `${inputClass} ring-slate-300`
const loadCandidates = ({ year, search }) =>
  studentsApi.list({ without_group_in: year, search, page_size: 50 }).then((data) => data.results)

export default function MembersModal({ group, canEdit, onClose, onChanged }) {
  const members = useFetch(classGroupsApi.members, group.id)
  const siblings = useFetch(classGroupsApi.list, { academic_year: group.academic_year })
  const [search, setSearch] = useState('')
  const term = useDebounce(search)
  const candidates = useFetch(canEdit ? loadCandidates : () => Promise.resolve([]), {
    year: group.academic_year,
    search: term,
  })
  const [picked, setPicked] = useState([])
  const [message, setMessage] = useState({ type: 'success', text: '' })
  const [busy, setBusy] = useState(false)

  const run = async (action, text) => {
    setBusy(true)
    try {
      await action()
      setMessage({ type: 'success', text })
      members.reload()
      candidates.reload()
      onChanged?.()
    } catch (err) {
      setMessage({ type: 'error', text: getErrorMessage(err) })
    } finally {
      setBusy(false)
    }
  }
  const others = (siblings.data ?? []).filter((g) => g.id !== group.id)

  return (
    <Modal
      open
      size="lg"
      title={`Anggota ${group.name} (${group.academic_year})`}
      onClose={onClose}
    >
      <div className="space-y-4">
        <Alert type={message.type}>{message.text}</Alert>
        {canEdit && (
          <section className="rounded-xl bg-slate-50 p-3 ring-1 ring-slate-200">
            <h3 className="mb-2 text-sm font-semibold text-slate-800">Tambah dari buku induk</h3>
            <input
              aria-label="Cari siswa"
              placeholder="Cari siswa yang belum punya rombel di tahun ajaran ini..."
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              className={fieldClass}
            />
            <ul className="mt-2 max-h-40 space-y-1 overflow-auto">
              {(candidates.data ?? []).map((s) => (
                <li key={s.id}>
                  <label className="flex items-center gap-2 text-sm">
                    <input
                      type="checkbox"
                      checked={picked.includes(s.id)}
                      onChange={(e) =>
                        setPicked(
                          e.target.checked ? [...picked, s.id] : picked.filter((id) => id !== s.id),
                        )
                      }
                      className="rounded border-slate-300 text-brand-600 focus:ring-brand-600"
                    />
                    {s.full_name} <span className="text-slate-400">{s.nisn}</span>
                  </label>
                </li>
              ))}
              {candidates.data?.length === 0 && (
                <li className="text-sm text-slate-500">Tidak ada siswa tanpa rombel yang cocok.</li>
              )}
            </ul>
            <Button
              size="sm"
              className="mt-2"
              disabled={!picked.length}
              loading={busy}
              onClick={() =>
                run(async () => {
                  const { added } = await classGroupsApi.addMembers(group.id, picked)
                  setPicked([])
                  return added
                }, 'Siswa ditambahkan.')
              }
            >
              <Plus className="size-3.5" aria-hidden="true" /> Tambahkan ({picked.length})
            </Button>
          </section>
        )}
        <div className="flex items-center justify-between">
          <h3 className="text-sm font-semibold text-slate-800">
            {members.data?.length ?? 0} anggota
          </h3>
          {canEdit && (
            <Button
              size="sm"
              variant="secondary"
              onClick={() =>
                run(
                  () => classGroupsApi.renumber(group.id),
                  'Nomor urut disusun ulang menurut nama.',
                )
              }
            >
              <ListOrdered className="size-3.5" aria-hidden="true" /> Urutkan nomor
            </Button>
          )}
        </div>
        {members.loading && !members.data ? (
          <Spinner className="size-6 text-brand-600" />
        ) : (
          <ul className="divide-y divide-slate-100 rounded-lg ring-1 ring-slate-200">
            {(members.data ?? []).map((m) => (
              <li key={m.id} className="flex flex-wrap items-center gap-2 px-3 py-2 text-sm">
                <span className="w-8 text-slate-400">{m.number}</span>
                <span className="min-w-40 flex-1 font-medium">{m.full_name}</span>
                <span className="text-slate-500">{m.nisn}</span>
                {canEdit && (
                  <>
                    {others.length > 0 && (
                      <select
                        aria-label={`Pindahkan ${m.full_name}`}
                        value=""
                        onChange={(e) =>
                          e.target.value &&
                          run(
                            () =>
                              classGroupsApi.moveMember(
                                group.id,
                                m.student,
                                Number(e.target.value),
                              ),
                            `${m.full_name} dipindahkan.`,
                          )
                        }
                        className={`${fieldClass} max-w-40`}
                      >
                        <option value="">Pindah ke...</option>
                        {others.map((g) => (
                          <option key={g.id} value={g.id}>
                            {g.name}
                          </option>
                        ))}
                      </select>
                    )}
                    <button
                      type="button"
                      onClick={() =>
                        run(
                          () => classGroupsApi.removeMembers(group.id, [m.student]),
                          `${m.full_name} dikeluarkan.`,
                        )
                      }
                      className="rounded-lg p-2 text-slate-400 hover:bg-red-50 hover:text-red-600"
                      aria-label={`Keluarkan ${m.full_name}`}
                    >
                      <UserMinus className="size-4" />
                    </button>
                  </>
                )}
              </li>
            ))}
            {members.data?.length === 0 && (
              <li className="px-3 py-6 text-center text-sm text-slate-500">Belum ada anggota.</li>
            )}
          </ul>
        )}
      </div>
    </Modal>
  )
}
