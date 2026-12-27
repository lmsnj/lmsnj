import { Camera, ChevronDown, FileUp, Plus, Printer, Search } from 'lucide-react'
import { useEffect, useState } from 'react'
import { classGroupsApi, studentsApi } from '../../../api/rapor'
import Alert from '../../../components/Alert'
import Button from '../../../components/Button'
import DeleteDialog from '../../../components/DeleteDialog'
import Dropdown, { DropdownItem } from '../../../components/Dropdown'
import Pagination from '../../../components/Pagination'
import SelectField from '../../../components/SelectField'
import Spinner from '../../../components/Spinner'
import useAuth from '../../../hooks/useAuth'
import useDebounce from '../../../hooks/useDebounce'
import useFetch from '../../../hooks/useFetch'
import useQueryFlag from '../../../hooks/useQueryFlag'
import { getErrorMessage } from '../../../utils/errors'
import { STUDENT_STATUSES } from '../../../utils/rapor'
import { completeness, neighbour } from '../../../utils/studentProfile'
import PhotoImportModal from './PhotoImportModal'
import StudentFormModal from './StudentFormModal'
import StudentImportModal from './StudentImportModal'
import CompletenessRing from './CompletenessRing'
import StudentAvatar from './StudentAvatar'
import StudentProfile from './StudentProfile'

// Buku Induk Siswa (RPT-B01..B07): daftar siswa di kiri, profil lengkap di kanan (di HP menutupi layar). Data pribadi hanya dikirim backend untuk operator & wali kelas.
// Pilih rombel -> jumlah pas foto + tombol Cetak Buku Induk / Cover (admin & wali kelas rombel itu).

function PrintBar({ group, canPrint }) {
  const photos = useFetch(studentsApi.photoSummary, { year: group.academic_year })
  const count = photos.data?.class_groups.find((g) => g.id === group.id)
  const open = (kind) => window.open(`/cetak/${kind}/${group.id}`)
  return (
    <div className="mt-2 space-y-2">
      <p className="text-xs text-slate-500">
        Pas foto{' '}
        {count ? (
          <b className={count.photos === count.students ? 'text-brand-700' : 'text-amber-700'}>
            {count.photos} dari {count.students}
          </b>
        ) : (
          '-'
        )}
      </p>
      {canPrint && (
        <div className="flex gap-2">
          <Button size="sm" onClick={() => open('buku-induk')}>
            <Printer className="size-4" aria-hidden="true" /> Cetak {group.name}
          </Button>
          <Button variant="secondary" size="sm" onClick={() => open('cover-buku-induk')}>
            Cover
          </Button>
        </div>
      )}
    </div>
  )
}

export default function StudentsTab({ access }) {
  const [filters, setFilters] = useState({
    search: '',
    academic_year: '',
    class_group: '',
    status: '',
  })
  const [page, setPage] = useState(1)
  const search = useDebounce(filters.search)
  const params = { ...filters, search, page }
  const list = useFetch(studentsApi.list, params)
  const groups = useFetch(classGroupsApi.list)
  const [editing, setEditing] = useState(null) // {} = tambah, siswa = ubah
  const [selected, setSelected] = useState(null) // siswa yang profilnya dibuka
  const [profileTab, setProfileTab] = useState('ringkasan') // tetap sama saat pindah siswa
  const [removing, setRemoving] = useState(null)
  const [importing, setImporting] = useState(false)
  const [importingPhotos, setImportingPhotos] = useState(false)
  const [notice, setNotice] = useState('')
  const [problem, setProblem] = useState('')
  const { user } = useAuth()
  const canEdit = access.operator
  const selectedGroup = (groups.data ?? []).find((g) => String(g.id) === filters.class_group)

  const myGroups = new Set(
    (groups.data ?? []).filter((g) => g.homeroom_teacher === user?.id).map((g) => g.id),
  )
  const years = [...new Set((groups.data ?? []).map((g) => g.academic_year))].sort().reverse()
  const yearGroups = (groups.data ?? []).filter(
    (g) => !filters.academic_year || g.academic_year === filters.academic_year,
  )

  // Ganti tahun ajaran = pilihan rombel dikosongkan, karena rombel hanya milik satu tahun ajaran.
  const setYear = (value) => {
    setFilters({ ...filters, academic_year: value, class_group: '' })
    setPage(1)
    setSelected(null)
  }
  const setFilter = (name, value) => {
    setFilters({ ...filters, [name]: value })
    setPage(1)
    setSelected(null)
  }
  const openEdit = async (row) => {
    setEditing(await studentsApi.get(row.id))
  }
  // Tautan "Perbaiki" di Status & Validasi (?siswa=id): daftar disaring ke siswa itu, admin langsung ke formulirnya.
  const flagged = useQueryFlag('siswa')
  useEffect(() => {
    if (!flagged) return
    studentsApi
      .get(flagged)
      .then((student) => {
        setFilters((current) => ({ ...current, search: student.full_name }))
        if (canEdit) setEditing(student)
      })
      .catch((err) => setProblem(getErrorMessage(err)))
  }, [flagged, canEdit])
  const latestYear = groups.data?.[0]?.academic_year ?? ''

  const rows = list.data?.results ?? []
  // Baris terbaru dari server; di layar lebar siswa pertama langsung tampil agar panel tidak kosong.
  const shown = selected ? (rows.find((r) => r.id === selected.id) ?? selected) : rows[0]
  const select = (row) => row && setSelected(row)
  const onListKey = (event) => {
    const step = { ArrowDown: 1, ArrowUp: -1 }[event.key]
    const target = step && shown && neighbour(rows, shown.id, step)
    if (!target) return
    event.preventDefault()
    // di layar sempit profil menutupi daftar, jadi panah hanya memindahkan fokus
    if (window.matchMedia('(min-width: 80rem)').matches) select(target)
    document.getElementById(`siswa-${target.id}`)?.focus()
  }

  return (
    <section className="space-y-4">
      <div className="flex flex-wrap items-center gap-2 rounded-2xl bg-white p-2.5 shadow-sm ring-1 ring-slate-200">
        <div className="relative min-w-52 flex-1 basis-60">
          <Search
            className="pointer-events-none absolute top-1/2 left-3 size-4 -translate-y-1/2 text-slate-400"
            aria-hidden="true"
          />
          <input
            type="search"
            aria-label="Cari siswa"
            placeholder="Cari nama, nomor induk, atau NISN"
            value={filters.search}
            onChange={(e) => setFilter('search', e.target.value)}
            className="w-full rounded-lg border-0 bg-slate-50 py-2.5 pr-3 pl-9 text-base text-slate-900 ring-1 ring-slate-200 outline-none ring-inset placeholder:text-slate-500 focus:bg-white focus:ring-2 focus:ring-brand-600 sm:text-sm"
          />
        </div>
        <SelectField
          aria-label="Tahun ajaran"
          value={filters.academic_year}
          onChange={(e) => setYear(e.target.value)}
          options={[
            { value: '', label: 'Semua tahun' },
            ...years.map((year) => ({ value: year, label: year })),
          ]}
        />
        <SelectField
          aria-label="Rombel"
          value={filters.class_group}
          onChange={(e) => setFilter('class_group', e.target.value)}
          options={[
            { value: '', label: 'Semua rombel' },
            ...yearGroups.map((g) => ({
              value: String(g.id),
              label: filters.academic_year ? g.name : `${g.name} (${g.academic_year})`,
            })),
          ]}
        />
        <SelectField
          aria-label="Status"
          value={filters.status}
          onChange={(e) => setFilter('status', e.target.value)}
          options={[{ value: '', label: 'Semua status' }, ...STUDENT_STATUSES]}
        />
        {canEdit && (
          <>
            <Dropdown
              label="Impor data"
              button={() => (
                <>
                  <FileUp className="size-4" aria-hidden="true" /> Impor
                  <ChevronDown className="size-4 text-slate-400" aria-hidden="true" />
                </>
              )}
              buttonClassName="inline-flex items-center gap-2 rounded-lg bg-white px-3.5 py-2.5 text-sm font-semibold text-slate-700 ring-1 ring-slate-300 hover:bg-slate-50"
            >
              {(close) => (
                <>
                  <DropdownItem
                    icon={FileUp}
                    onClick={() => {
                      close()
                      setImporting(true)
                    }}
                  >
                    Biodata dari Excel
                  </DropdownItem>
                  <DropdownItem
                    icon={Camera}
                    onClick={() => {
                      close()
                      setImportingPhotos(true)
                    }}
                  >
                    Pas foto dari ZIP
                  </DropdownItem>
                </>
              )}
            </Dropdown>
            <Button onClick={() => setEditing({})}>
              <Plus className="size-4" aria-hidden="true" /> Tambah
            </Button>
          </>
        )}
      </div>
      <Alert type="success">{notice}</Alert>
      <Alert type="error">{problem || list.error}</Alert>
      <div className="grid grid-cols-[minmax(0,1fr)] items-start gap-4 xl:grid-cols-[21rem_minmax(0,1fr)]">
        <div className="rounded-2xl bg-white shadow-sm ring-1 ring-slate-200 xl:sticky xl:top-4 xl:flex xl:max-h-[calc(100vh-2rem)] xl:flex-col">
          <div className="border-b border-slate-100 px-4 py-3">
            <p className="text-sm text-slate-500">
              <b className="text-slate-900">{list.data?.count ?? '…'}</b> siswa
              <span className="hidden xl:inline"> · tombol ↑ ↓ untuk berpindah</span>
            </p>
            {selectedGroup && (
              <PrintBar
                key={selectedGroup.id}
                group={selectedGroup}
                canPrint={canEdit || selectedGroup.homeroom_teacher === user?.id}
              />
            )}
          </div>
          {list.loading && !list.data ? (
            <div className="py-10 text-center text-brand-600">
              <Spinner className="size-6" />
            </div>
          ) : !rows.length ? (
            <p className="px-4 py-10 text-center text-sm text-slate-500">
              {Object.values(filters).some(Boolean)
                ? 'Tidak ada siswa yang cocok dengan penyaring.'
                : canEdit
                  ? 'Belum ada siswa di buku induk. Tambahkan satu per satu atau impor dari Excel.'
                  : 'Buku induk hanya menampilkan siswa di rombel yang Anda walikan.'}
            </p>
          ) : (
            <ul
              onKeyDown={onListKey}
              className={`p-2 xl:overflow-y-auto xl:[scrollbar-width:thin] ${list.loading ? 'opacity-60' : ''}`}
            >
              {rows.map((row) => {
                const active = shown?.id === row.id
                const info = completeness(row)
                return (
                  <li key={row.id}>
                    <button
                      type="button"
                      id={`siswa-${row.id}`}
                      aria-current={active ? 'true' : undefined}
                      onClick={() => select(row)}
                      className={`flex w-full items-center gap-3 rounded-xl px-2.5 py-2 text-left transition focus-visible:outline-2 focus-visible:-outline-offset-2 focus-visible:outline-brand-600 ${
                        active ? 'xl:bg-brand-50 xl:ring-1 xl:ring-brand-300' : 'hover:bg-slate-50'
                      }`}
                    >
                      <StudentAvatar student={row} />
                      <span className="min-w-0 flex-1">
                        <span className="block truncate text-sm font-semibold text-slate-900">
                          {row.full_name}
                        </span>
                        <span className="block truncate text-xs text-slate-500">
                          {row.class_group_name || 'Belum di rombel'}
                          {row.status !== 'aktif' && ` · ${row.status_label}`}
                        </span>
                      </span>
                      {info && <CompletenessRing percent={info.percent} />}
                    </button>
                  </li>
                )
              })}
            </ul>
          )}
          <div className="border-t border-slate-100 px-3 py-2 empty:hidden">
            <Pagination
              page={page}
              count={list.data?.count ?? 0}
              onChange={(value) => {
                setPage(value)
                setSelected(null)
              }}
            />
          </div>
        </div>
        {shown && (
          <div
            className={
              selected
                ? 'fixed inset-0 z-40 overflow-y-auto bg-surface p-3 xl:static xl:z-auto xl:overflow-visible xl:bg-transparent xl:p-0'
                : 'hidden xl:block'
            }
          >
            <StudentProfile
              key={shown.id}
              student={shown}
              canEdit={canEdit}
              previous={neighbour(rows, shown.id, -1)}
              next={neighbour(rows, shown.id, 1)}
              onSelect={select}
              onBack={() => setSelected(null)}
              onEdit={openEdit}
              onRemove={setRemoving}
              initialTab={profileTab}
              onTab={setProfileTab}
              myGroups={myGroups}
            />
          </div>
        )}
      </div>
      {editing && (
        <StudentFormModal
          student={editing.id ? editing : null}
          onClose={() => setEditing(null)}
          onPhotoChange={() => list.reload()}
          onSaved={(_, message) => {
            setEditing(null)
            setNotice(message)
            list.reload()
          }}
        />
      )}
      {importing && (
        <StudentImportModal
          defaultYear={latestYear}
          onClose={() => setImporting(false)}
          onImported={(message) => {
            setNotice(`Impor selesai: ${message}`)
            list.reload()
          }}
        />
      )}
      {importingPhotos && (
        <PhotoImportModal
          onClose={() => setImportingPhotos(false)}
          onImported={(message) => {
            setNotice(message)
            list.reload()
          }}
        />
      )}
      <DeleteDialog
        item={removing}
        title="Hapus siswa dari buku induk"
        message={(row) =>
          `${row.full_name} dihapus dari buku induk. Akun LMS-nya tidak ikut terhapus.`
        }
        onDelete={(row) => studentsApi.remove(row.id)}
        onDeleted={() => {
          setRemoving(null)
          setSelected(null)
          setNotice('Siswa dihapus dari buku induk.')
          list.reload()
        }}
        onClose={() => setRemoving(null)}
      />
    </section>
  )
}
