import { Check, Minus, ShieldCheck, Trash2 } from 'lucide-react'
import { Fragment, useState } from 'react'
import { accessApi } from '../../api/access'
import { usersApi } from '../../api/users'
import Alert from '../../components/Alert'
import Badge from '../../components/Badge'
import Button from '../../components/Button'
import DeleteDialog from '../../components/DeleteDialog'
import EmptyState from '../../components/EmptyState'
import PageHeader from '../../components/PageHeader'
import SelectField from '../../components/SelectField'
import Spinner from '../../components/Spinner'
import LeadershipPanel from './LeadershipPanel'
import useAuth from '../../hooks/useAuth'
import useFetch from '../../hooks/useFetch'
import { useTabs } from '../../hooks/useTabs'
import { groupModules, toggleModule } from '../../utils/access'
import { ALL, toOptions } from '../../utils/academic'
import { ROLES } from '../../utils/constants'
import { getErrorMessage } from '../../utils/errors'
import { formatDate } from '../../utils/media'

const TABS = [
  { id: 'jabatan', label: 'Per Jabatan' },
  { id: 'akun', label: 'Per Akun' },
  { id: 'riwayat', label: 'Riwayat' },
]

// Baris yang tidak bisa dicentang: [nama, keterangan, Super Admin, Admin, Guru & pimpinan].
const FIXED_ROWS = [
  {
    label: 'Bawaan akun guru',
    rows: [
      ['Kelas, materi, tugas, sesi & presensi', 'Hanya kelas yang ia ajar', false, false, true],
      ['Membuat & menilai soal ujian', 'Hanya mapel yang ia ajar', false, false, true],
      ['Nilai rapor mapelnya & kelas perwalian', 'Jika fitur Rapor menyala', true, true, true],
      ['Obrolan & pengumuman kelas', 'Tersedia untuk semua akun', true, true, true],
    ],
  },
  {
    label: 'Khusus Super Admin',
    rows: [
      ['Daftar Sekolah & saklar fitur', 'Tambah sekolah, nyalakan fitur', true, false, false],
      ['Masuk sebagai Pengguna', 'Membuka akun orang lain', true, false, false],
      ['Hak Akses', 'Halaman ini', true, false, false],
    ],
  },
]

// Kolom yang berlaku untuk semua akun satu peran, bukan pemegang jabatan.
const COLUMN_NOTES = { admin: 'setiap akun admin', guru: 'setiap akun guru' }

const checkboxClass =
  'size-5 rounded border-slate-300 text-brand-600 focus:ring-brand-600 disabled:opacity-50'

function Fixed({ on }) {
  return on ? (
    <Check className="mx-auto size-5 text-ok-600" aria-label="Bisa" />
  ) : (
    <Minus className="mx-auto size-4 text-slate-300" aria-label="Tidak bisa" />
  )
}

function GroupRow({ label, span }) {
  return (
    <tr className="bg-slate-50">
      <th
        colSpan={span}
        scope="colgroup"
        className="px-4 py-2 text-left text-xs font-semibold tracking-wide text-slate-500 uppercase"
      >
        {label}
      </th>
    </tr>
  )
}

function FeatureName({ label, info }) {
  return (
    <th
      scope="row"
      className="sticky left-0 z-10 min-w-44 bg-white px-4 py-2.5 text-left font-normal sm:min-w-60"
    >
      <span className="block font-medium text-slate-900">{label}</span>
      <span className="hidden text-xs text-slate-500 sm:block">{info}</span>
    </th>
  )
}

const sameAccess = (a, b) => a.is_full === b.is_full && a.modules.join() === b.modules.join()

// Tabel ceklis: baris = fitur, kolom = Super Admin (selalu semua), Admin, jabatan, dan Semua Guru.
function PositionTable({ data, onSave, saving }) {
  const [edits, setEdits] = useState({}) // { kode jabatan: { modules, is_full } }
  const codes = data.modules.map((module) => module.code)
  const columns = data.positions.map((position) => ({
    ...position,
    ...edits[position.code],
  }))
  const changed = columns.filter(
    (column, index) => edits[column.code] && !sameAccess(column, data.positions[index]),
  )
  const edit = (code, access) => setEdits({ ...edits, [code]: access })
  const span = columns.length + 2

  const save = async () => {
    const ok = await onSave(
      changed.map(({ code, modules, is_full }) => ({ position: code, modules, is_full })),
    )
    if (ok) setEdits({})
  }

  return (
    <>
      <div className="overflow-x-auto rounded-xl bg-white shadow-sm ring-1 ring-slate-200">
        <table className="w-full text-sm">
          <thead>
            <tr className="border-b border-slate-200 align-top">
              <th
                scope="col"
                className="sticky left-0 z-10 bg-white px-4 py-3 text-left font-semibold text-slate-900"
              >
                Fitur
              </th>
              {['Super Admin'].map((label) => (
                <th
                  key={label}
                  scope="col"
                  className="min-w-20 px-2 py-3 font-semibold text-slate-900"
                >
                  {label}
                  <span className="block text-xs font-normal text-slate-500">selalu semua</span>
                </th>
              ))}
              {columns.map((column) => (
                <th
                  key={column.code}
                  scope="col"
                  className="min-w-24 px-2 py-3 font-semibold text-slate-900"
                >
                  {column.label}
                  <span className="block text-xs font-normal text-slate-500">
                    {COLUMN_NOTES[column.code] ?? (column.holders.join(', ') || 'belum ada akun')}
                  </span>
                </th>
              ))}
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100 text-center">
            <tr>
              <FeatureName
                label="Semua fitur admin"
                info="Semua fitur di bawah, termasuk fitur baru nanti"
              />
              <td>
                <Fixed on />
              </td>
              {columns.map((column) => (
                <td key={column.code}>
                  <input
                    type="checkbox"
                    aria-label={`Semua fitur admin untuk ${column.label}`}
                    checked={column.is_full}
                    onChange={(event) =>
                      edit(column.code, {
                        is_full: event.target.checked,
                        modules: event.target.checked ? codes : [],
                      })
                    }
                    className={checkboxClass}
                  />
                </td>
              ))}
            </tr>
            {groupModules(data.modules).map((group) => (
              <Fragment key={group.label}>
                <GroupRow label={group.label} span={span} />
                {group.modules.map((module) => (
                  <tr key={module.code}>
                    <FeatureName {...module} />
                    <td>
                      <Fixed on />
                    </td>
                    {columns.map((column) => (
                      <td key={column.code}>
                        <input
                          type="checkbox"
                          aria-label={`${module.label} untuk ${column.label}`}
                          checked={column.modules.includes(module.code)}
                          onChange={() =>
                            edit(column.code, toggleModule(column, module.code, codes))
                          }
                          className={checkboxClass}
                        />
                      </td>
                    ))}
                  </tr>
                ))}
              </Fragment>
            ))}
            {FIXED_ROWS.map((group) => (
              <Fragment key={group.label}>
                <GroupRow label={`${group.label} (tidak perlu dicentang)`} span={span} />
                {group.rows.map(([label, info, superAdmin, admin, teacher]) => (
                  <tr key={label}>
                    <FeatureName label={label} info={info} />
                    <td>
                      <Fixed on={superAdmin} />
                    </td>
                    {columns.map((column) => (
                      <td key={column.code}>
                        <Fixed on={column.code === 'admin' ? admin : teacher} />
                      </td>
                    ))}
                  </tr>
                ))}
              </Fragment>
            ))}
          </tbody>
        </table>
      </div>
      {changed.length > 0 && (
        <div className="sticky bottom-4 z-20 mt-4 flex flex-wrap items-center justify-between gap-3 rounded-xl bg-slate-900 p-4 text-white shadow-lg">
          <p className="text-sm">
            Belum disimpan: <strong>{changed.map((column) => column.label).join(', ')}</strong>
          </p>
          <div className="flex gap-2">
            <Button variant="secondary" onClick={() => setEdits({})} disabled={saving}>
              Batal
            </Button>
            <Button onClick={save} loading={saving}>
              Simpan
            </Button>
          </div>
        </div>
      )}
      <p className="mt-3 text-sm text-slate-500">
        Monitoring Guru dan surat teguran punya aturan sendiri: Pengaturan Pembelajaran, tab
        Monitoring.
      </p>
    </>
  )
}

// Ceklis satu akun guru / admin. `grant` = yang tersimpan (kosong untuk akun yang baru dipilih).
function AccountEditor({ grant, modules, onSave, onRemove, saving }) {
  const [draft, setDraft] = useState({ modules: grant.modules, is_full: grant.is_full })
  const codes = modules.map((module) => module.code)
  const dirty = !sameAccess(draft, grant)

  return (
    <section className="rounded-xl bg-white p-4 shadow-sm ring-1 ring-slate-200 sm:p-5">
      <div className="mb-3 flex flex-wrap items-center gap-3">
        <h3 className="flex-1 font-semibold text-slate-900">
          {grant.name}{' '}
          <span className="font-normal text-slate-500">
            {grant.username} · {grant.role}
          </span>
        </h3>
        <label className="flex items-center gap-2 text-sm font-medium text-slate-800">
          <input
            type="checkbox"
            checked={draft.is_full}
            onChange={(event) =>
              setDraft({
                is_full: event.target.checked,
                modules: event.target.checked ? codes : [],
              })
            }
            className={checkboxClass}
          />
          Semua fitur admin
        </label>
      </div>
      <div className="grid gap-x-6 gap-y-2 sm:grid-cols-2 lg:grid-cols-3">
        {modules.map((module) => (
          <label
            key={module.code}
            title={module.info}
            className="flex items-center gap-2.5 py-1 text-sm text-slate-700"
          >
            <input
              type="checkbox"
              checked={draft.modules.includes(module.code)}
              onChange={() => setDraft(toggleModule(draft, module.code, codes))}
              className={checkboxClass}
            />
            {module.label}
          </label>
        ))}
      </div>
      <div className="mt-4 flex flex-wrap justify-end gap-2">
        <Button variant="ghost" onClick={onRemove}>
          <Trash2 className="size-4" aria-hidden="true" /> {grant.isNew ? 'Batal' : 'Cabut'}
        </Button>
        <Button
          onClick={() => onSave([{ user: grant.user, ...draft }])}
          disabled={!dirty || (grant.isNew && !draft.modules.length)}
          loading={saving}
        >
          Simpan
        </Button>
      </div>
    </section>
  )
}

const loadStaff = () =>
  Promise.all(
    [ROLES.ADMIN, ROLES.TEACHER].map((role) => usersApi.list({ ...ALL, role, is_active: true })),
  ).then((pages) => pages.flatMap((page) => page.results))

function AccountsPanel({ data, onSave, saving }) {
  const staff = useFetch(loadStaff)
  const [added, setAdded] = useState(null)
  const [removing, setRemoving] = useState(null)
  const taken = new Set(data.accounts.map((account) => account.user))
  const candidates = (staff.data ?? []).filter((user) => !taken.has(user.id))

  const pick = (id) => {
    const user = candidates.find((item) => item.id === Number(id))
    setAdded(
      user
        ? {
            user: user.id,
            name: user.full_name,
            username: user.username,
            role: user.role_display,
            modules: [],
            is_full: false,
            isNew: true,
          }
        : null,
    )
  }
  const saveNew = async (rows) => (await onSave(rows)) && setAdded(null)

  return (
    <div className="space-y-4">
      <div className="max-w-md">
        <SelectField
          label="Beri akses ke satu akun"
          options={toOptions(
            candidates,
            (user) => `${user.full_name} (${user.username}, ${user.role_display})`,
            staff.loading ? 'Memuat...' : 'Pilih akun...',
          )}
          value={added?.user ?? ''}
          onChange={(event) => pick(event.target.value)}
        />
      </div>
      {added && (
        <AccountEditor
          key={added.user}
          grant={added}
          modules={data.modules}
          onSave={saveNew}
          onRemove={() => setAdded(null)}
          saving={saving}
        />
      )}
      {data.accounts.map((account) => (
        <AccountEditor
          key={`${account.user}-${account.is_full}-${account.modules.join()}`}
          grant={account}
          modules={data.modules}
          onSave={onSave}
          onRemove={() => setRemoving(account)}
          saving={saving}
        />
      ))}
      {!added && data.accounts.length === 0 && (
        <EmptyState title="Belum ada akun dengan akses khusus">
          Pilih akun guru atau admin di atas, lalu centang fiturnya.
        </EmptyState>
      )}
      <DeleteDialog
        item={removing}
        title="Cabut hak akses"
        message={(row) =>
          `Akses khusus ${row.name} dicabut sekarang juga. Akunnya tetap ada, begitu juga akses dari jabatannya.`
        }
        onDelete={(row) => accessApi.save({ user: row.user, modules: [] })}
        onDeleted={() => {
          setRemoving(null)
          onSave([])
        }}
        onClose={() => setRemoving(null)}
      />
    </div>
  )
}

function HistoryList({ history }) {
  if (!history.length) return <EmptyState title="Belum ada perubahan hak akses" />
  return (
    <ul className="divide-y divide-slate-100 rounded-xl bg-white shadow-sm ring-1 ring-slate-200">
      {history.map((row) => (
        <li key={row.id} className="px-4 py-3 text-sm">
          <p className="font-medium text-slate-900">
            {row.target}{' '}
            {row.description === 'Dicabut' ? (
              <Badge color="red">Dicabut</Badge>
            ) : (
              <span className="font-normal text-slate-600">{row.description}</span>
            )}
          </p>
          <p className="text-xs text-slate-500">
            {formatDate(row.changed_at)} oleh {row.changed_by ?? 'akun terhapus'}
          </p>
        </li>
      ))}
    </ul>
  )
}

/** Hak Akses (Super Admin, sekolah yang sedang dibuka): fitur admin untuk jabatan pimpinan & akun guru. */
export default function AccessPage() {
  const { school } = useAuth()
  const matrix = useFetch(accessApi.matrix)
  const [tab, tabsBar] = useTabs(TABS)
  const [message, setMessage] = useState('')
  const [error, setError] = useState('')
  const [saving, setSaving] = useState(false)
  const { data } = matrix

  // `rows` kosong = hanya memuat ulang (mis. setelah akses dicabut lewat dialog).
  const save = async (rows) => {
    setSaving(true)
    setError('')
    setMessage('')
    try {
      for (const row of rows) await accessApi.save(row)
      setMessage(
        'Hak akses disimpan dan langsung berlaku. Menunya muncul setelah halaman dimuat ulang.',
      )
      return true
    } catch (err) {
      setError(getErrorMessage(err))
      return false
    } finally {
      setSaving(false)
      matrix.reload()
    }
  }

  return (
    <div>
      <PageHeader
        title="Hak Akses"
        description={`Fitur yang boleh dipakai admin, pimpinan, dan guru di ${school.name}.`}
      />
      <Alert className="mb-4">
        <span className="flex gap-2">
          <ShieldCheck className="size-5 shrink-0" aria-hidden="true" />
          <span>
            Guru yang diberi akses mendapat tombol <strong>Guru | Admin</strong> di bar atas, tanpa
            akun baru. Admin hanya melihat fitur yang dicentang di kolom Admin. Hak dari jabatan dan
            dari akun digabung.
          </span>
        </span>
      </Alert>
      {tabsBar}
      {(error || matrix.error) && (
        <Alert type="error" className="mb-4">
          {error || matrix.error}
        </Alert>
      )}
      <Alert type="success" className="mb-4">
        {message}
      </Alert>
      {!data && !matrix.error && (
        <div className="py-12 text-center text-brand-600">
          <Spinner className="size-8" />
        </div>
      )}
      {data && tab === 'jabatan' && (
        <div className="space-y-6">
          <PositionTable data={data} onSave={save} saving={saving} />
          <LeadershipPanel
            onChanged={(text) => {
              setMessage(text)
              matrix.reload()
            }}
          />
        </div>
      )}
      {data && tab === 'akun' && <AccountsPanel data={data} onSave={save} saving={saving} />}
      {data && tab === 'riwayat' && <HistoryList history={data.history} />}
    </div>
  )
}
