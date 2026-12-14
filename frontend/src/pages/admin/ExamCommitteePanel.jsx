import { Trash2, UserPlus, UsersRound } from 'lucide-react'
import { useState } from 'react'
import { examCommitteeApi } from '../../api/exams'
import { usersApi } from '../../api/users'
import Alert from '../../components/Alert'
import Button from '../../components/Button'
import SelectField from '../../components/SelectField'
import Spinner from '../../components/Spinner'
import TextField from '../../components/TextField'
import useFetch from '../../hooks/useFetch'
import { ALL } from '../../utils/academic'
import { getErrorMessage } from '../../utils/errors'

const loadTeachers = () => usersApi.list({ ...ALL, role: 'teacher', is_active: true })

/**
 * Panitia Ujian (khusus admin, di halaman Jadwal Ujian): guru yang dipilih di sini mendapat menu Jadwal
 * Ujian, Rekap Soal Guru, Rekap Peserta Ujian, dan bisa mengawasi semua asesmen sekolah.
 */
export default function ExamCommitteePanel() {
  const members = useFetch(examCommitteeApi.list)
  const teachers = useFetch(loadTeachers)
  const [form, setForm] = useState({ user: '', note: '' })
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  const memberIds = new Set((members.data ?? []).map((m) => m.user))
  const options = (teachers.data?.results ?? []).filter((t) => !memberIds.has(t.id))

  const run = async (task) => {
    setBusy(true)
    setError('')
    try {
      await task()
      members.reload()
    } catch (err) {
      setError(getErrorMessage(err))
    } finally {
      setBusy(false)
    }
  }
  const add = (event) => {
    event.preventDefault()
    run(async () => {
      await examCommitteeApi.add({ user: Number(form.user), note: form.note })
      setForm({ user: '', note: '' })
    })
  }

  return (
    <section className="mb-4 space-y-3 rounded-xl bg-white p-4 shadow-sm ring-1 ring-slate-200">
      <h2 className="flex items-center gap-2 font-semibold text-slate-900">
        <UsersRound className="size-5 text-brand-600" aria-hidden="true" />
        Panitia Ujian
      </h2>
      <p className="text-sm text-slate-600">
        Guru yang ditambahkan di sini mendapat menu <strong>Jadwal Ujian</strong>,{' '}
        <strong>Rekap Soal Guru</strong>, dan <strong>Rekap Peserta Ujian</strong>, serta bisa
        mengawasi semua ujian di Pengawasan Ujian. Admin selalu termasuk panitia.
      </p>
      <Alert type="error">{error || members.error || teachers.error}</Alert>
      {members.loading && !members.data ? (
        <Spinner />
      ) : members.data?.length ? (
        <ul className="divide-y divide-slate-100 rounded-lg ring-1 ring-slate-200">
          {members.data.map((m) => (
            <li key={m.id} className="flex items-center gap-3 px-3 py-2 text-sm">
              <span className="min-w-0 flex-1">
                <span className="font-medium text-slate-900">{m.full_name}</span>
                {m.note && <span className="text-slate-500"> · {m.note}</span>}
              </span>
              <Button
                size="sm"
                variant="ghost"
                onClick={() => run(() => examCommitteeApi.remove(m.id))}
                disabled={busy}
                aria-label={`Hapus ${m.full_name} dari panitia`}
              >
                <Trash2 className="size-4 text-red-600" aria-hidden="true" />
                Hapus
              </Button>
            </li>
          ))}
        </ul>
      ) : (
        <p className="text-sm text-slate-500">Belum ada guru panitia.</p>
      )}
      <form onSubmit={add} className="grid gap-3 sm:grid-cols-[1fr_1fr_auto] sm:items-end">
        <SelectField
          label="Tambah guru sebagai panitia"
          value={form.user}
          onChange={(event) => setForm({ ...form, user: event.target.value })}
          options={[
            { value: '', label: teachers.loading ? 'Memuat...' : 'Pilih guru' },
            ...options.map((t) => ({ value: String(t.id), label: t.full_name })),
          ]}
        />
        <TextField
          label="Tugas (opsional)"
          value={form.note}
          maxLength={100}
          placeholder="mis. Ketua, Sekretaris"
          onChange={(event) => setForm({ ...form, note: event.target.value })}
        />
        <Button type="submit" loading={busy} disabled={!form.user}>
          <UserPlus className="size-4" aria-hidden="true" />
          Tambah
        </Button>
      </form>
    </section>
  )
}
