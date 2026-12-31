import { Building2, Contact, LogIn, RotateCcw, School, Search } from 'lucide-react'
import { useMemo, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { authApi } from '../../api/auth'
import AdminCard, { CardGrid } from '../../components/AdminCard'
import Alert from '../../components/Alert'
import Badge from '../../components/Badge'
import Button from '../../components/Button'
import { Avatar } from '../../components/ClassHero'
import EmptyState from '../../components/EmptyState'
import Pagination from '../../components/Pagination'
import Spinner from '../../components/Spinner'
import useAuth from '../../hooks/useAuth'
import useDebounce from '../../hooks/useDebounce'
import useFetch from '../../hooks/useFetch'
import { ROLE_HOME, ROLE_LABELS, ROLES } from '../../utils/constants'
import { getErrorMessage } from '../../utils/errors'

const ROLE_COLORS = { [ROLES.ADMIN]: 'amber', [ROLES.TEACHER]: 'blue', [ROLES.STUDENT]: 'gray' }
const ROLE_OPTIONS = [
  { value: '', label: 'Semua' },
  { value: ROLES.ADMIN, label: 'Admin' },
  { value: ROLES.TEACHER, label: 'Guru' },
  { value: ROLES.STUDENT, label: 'Siswa' },
]
const fieldClass =
  'rounded-lg border-0 bg-white px-3 py-2.5 text-base text-slate-900 shadow-sm ring-1 ring-slate-300 focus:ring-2 focus:ring-brand-600 sm:text-sm'

const EMPTY_FILTERS = { search: '', role: '', schools: '', grade: '', major: '', classroom: '' }

const GRADE_ORDER = ['I', 'II', 'III', 'IV', 'V', 'VI', 'VII', 'VIII', 'IX', 'X', 'XI', 'XII']
const unique = (values) => [...new Set(values.filter(Boolean))].sort((a, b) => a.localeCompare(b))
const byGrade = (a, b) => GRADE_ORDER.indexOf(a) - GRADE_ORDER.indexOf(b)

function FilterSelect({ label, value, onChange, className = '', children }) {
  return (
    <label className={className}>
      <span className="sr-only">{label}</span>
      <select
        value={value}
        onChange={(event) => onChange(event.target.value)}
        className={`${fieldClass} w-full`}
        aria-label={label}
      >
        {children}
      </select>
    </label>
  )
}

/**
 * Masuk ke akun lain tanpa password, untuk membantu atau memeriksa tampilannya. Super Admin: semua sekolah;
 * pemegang fitur di Hak Akses: guru & siswa sekolah yang dibuka (disaring backend). Kembali lewat pita kuning di atas (tanpa login ulang).
 */
export default function ImpersonatePage() {
  const { user: me, school, schools, impersonate } = useAuth()
  const everySchool = me.role === ROLES.FOUNDATION
  const navigate = useNavigate()
  const [filters, setFilters] = useState(EMPTY_FILTERS)
  const [page, setPage] = useState(1)
  const [entering, setEntering] = useState(null)
  const [error, setError] = useState('')

  const search = useDebounce(filters.search)
  const users = useFetch(authApi.impersonationCandidates, {
    page,
    search,
    role: filters.role,
    // Kosong = tidak dikirim: server menolak `schools=` tanpa nilai.
    schools: filters.schools || undefined,
    classroom: filters.classroom,
    classroom__grade: filters.grade,
    classroom__major: filters.major,
  })
  const list = users.data?.results ?? []

  const classrooms = useFetch(authApi.impersonationClassrooms, { school: filters.schools })
  const allClassrooms = useMemo(() => classrooms.data ?? [], [classrooms.data])
  const grades = useMemo(
    () => unique(allClassrooms.map((c) => c.grade)).sort(byGrade),
    [allClassrooms],
  )
  const majors = useMemo(
    () =>
      unique(
        allClassrooms
          .filter((c) => !filters.grade || c.grade === filters.grade)
          .map((c) => c.major),
      ),
    [allClassrooms, filters.grade],
  )
  const classOptions = allClassrooms.filter(
    (c) =>
      (!filters.grade || c.grade === filters.grade) &&
      (!filters.major || c.major === filters.major),
  )
  // Nama kelas sama di tahun ajaran/sekolah lain? tampilkan keterangannya agar tidak tertukar.
  const nameCount = classOptions.reduce(
    (acc, c) => ({ ...acc, [c.name]: (acc[c.name] ?? 0) + 1 }),
    {},
  )
  const classLabel = (c) =>
    nameCount[c.name] > 1
      ? `${c.name} · ${c.academic_year}${filters.schools || !everySchool ? '' : ` · ${c.school_name}`}`
      : c.name
  const filtered = Object.entries(filters).some(
    ([key, value]) => value && value !== EMPTY_FILTERS[key],
  )

  const change = (changes) => {
    setFilters((current) => ({ ...current, ...changes }))
    setPage(1)
  }
  // Kelas/tingkat/jurusan hanya dimiliki siswa, jadi peran ikut menjadi Siswa.
  const changeClassFilter = (changes) =>
    change({ ...changes, ...(filters.role === ROLES.STUDENT ? {} : { role: ROLES.STUDENT }) })

  const enter = async (target) => {
    setEntering(target.id)
    setError('')
    try {
      const user = await impersonate(target.id)
      navigate(ROLE_HOME[user.role], { replace: true })
    } catch (err) {
      setError(getErrorMessage(err))
      setEntering(null)
    }
  }

  return (
    <>
      <div className="mb-6">
        <h1 className="text-2xl font-extrabold text-slate-900 sm:text-3xl">
          Masuk sebagai Pengguna
        </h1>
        <p className="mt-1 max-w-3xl text-sm text-slate-500">
          Buka akun{' '}
          {everySchool ? 'admin sekolah, guru, atau siswa' : `guru atau siswa ${school.name}`} tanpa
          password untuk membantu atau memeriksa tampilannya. Selama di akun itu tampil pita kuning
          dengan tombol untuk kembali ke akun Anda. Setiap kali masuk dicatat.
        </p>
      </div>

      <div className="mb-6 grid gap-3 rounded-xl bg-white p-4 shadow-sm ring-1 ring-slate-200 sm:grid-cols-2 lg:grid-cols-6">
        <label className="relative sm:col-span-2 lg:col-span-3">
          <span className="sr-only">Cari pengguna</span>
          <Search
            className="pointer-events-none absolute top-1/2 left-3 size-4 -translate-y-1/2 text-slate-400"
            aria-hidden="true"
          />
          <input
            type="search"
            value={filters.search}
            onChange={(event) => change({ search: event.target.value })}
            placeholder="Cari nama, username, NIS, atau NIP..."
            className={`${fieldClass} w-full pl-9`}
          />
        </label>
        <FilterSelect
          label="Peran"
          value={filters.role}
          onChange={(role) =>
            change({
              role,
              ...(role === ROLES.STUDENT ? {} : { classroom: '', grade: '', major: '' }),
            })
          }
        >
          {ROLE_OPTIONS.filter((o) => everySchool || o.value !== ROLES.ADMIN).map((option) => (
            <option key={option.value} value={option.value}>
              {option.value ? option.label : 'Semua peran'}
            </option>
          ))}
        </FilterSelect>
        {everySchool && (
          <FilterSelect
            label="Sekolah"
            value={filters.schools}
            className="lg:col-span-2"
            onChange={(value) => change({ schools: value, classroom: '', grade: '', major: '' })}
          >
            <option value="">Semua sekolah</option>
            {schools.map((school) => (
              <option key={school.id} value={school.id}>
                {school.name}
              </option>
            ))}
          </FilterSelect>
        )}
        <FilterSelect
          label="Tingkat"
          value={filters.grade}
          onChange={(grade) => changeClassFilter({ grade, major: '', classroom: '' })}
        >
          <option value="">Semua tingkat</option>
          {grades.map((grade) => (
            <option key={grade} value={grade}>
              Kelas {grade}
            </option>
          ))}
        </FilterSelect>
        <FilterSelect
          label="Jurusan"
          value={filters.major}
          onChange={(major) => changeClassFilter({ major, classroom: '' })}
        >
          <option value="">Semua jurusan</option>
          {majors.map((major) => (
            <option key={major} value={major}>
              {major}
            </option>
          ))}
        </FilterSelect>
        <FilterSelect
          label="Kelas"
          value={filters.classroom}
          className="sm:col-span-2 lg:col-span-3"
          onChange={(classroom) => changeClassFilter({ classroom })}
        >
          <option value="">
            {classrooms.loading && !classrooms.data ? 'Memuat kelas...' : 'Semua kelas'}
          </option>
          {classOptions.map((c) => (
            <option key={c.id} value={c.id}>
              {classLabel(c)}
            </option>
          ))}
        </FilterSelect>
        <div className="flex items-center justify-between gap-3 sm:col-span-2 lg:col-span-1 lg:justify-end">
          <span className="text-sm text-slate-500 lg:hidden">
            {users.data ? `${users.data.count} akun` : ''}
          </span>
          {filtered && (
            <Button variant="secondary" size="sm" onClick={() => change(EMPTY_FILTERS)}>
              <RotateCcw className="size-4" aria-hidden="true" />
              Atur ulang
            </Button>
          )}
        </div>
      </div>

      <div className="mb-3 space-y-3">
        <Alert type="error">{error || users.error}</Alert>
      </div>

      {users.loading && !users.data ? (
        <div className="py-10 text-center text-brand-600">
          <Spinner />
        </div>
      ) : list.length === 0 ? (
        <EmptyState title="Tidak ada akun yang cocok.">
          Coba kata kunci lain atau ubah pilihan peran, sekolah, atau kelas.
        </EmptyState>
      ) : (
        <CardGrid>
          {list.map((user) => (
            <AdminCard
              key={user.id}
              icon={<Avatar name={user.full_name} className="size-12 text-lg" />}
              title={user.full_name}
              subtitle={`@${user.username}`}
              badges={<Badge color={ROLE_COLORS[user.role]}>{ROLE_LABELS[user.role]}</Badge>}
              meta={[
                (user.nis || user.nip) && {
                  icon: Contact,
                  content: user.nis ? `NIS ${user.nis}` : `NIP ${user.nip}`,
                },
                user.classroom_name && { icon: School, content: user.classroom_name },
                user.schools.length > 0 && {
                  icon: Building2,
                  content: user.schools.map((school) => school.name).join(', '),
                },
              ]}
              actions={
                <Button
                  size="sm"
                  onClick={() => enter(user)}
                  loading={entering === user.id}
                  disabled={entering !== null}
                >
                  {entering !== user.id && <LogIn className="size-4" aria-hidden="true" />}
                  Masuk sebagai {user.full_name.split(' ')[0]}
                </Button>
              }
            />
          ))}
        </CardGrid>
      )}

      <div className="mt-6">
        <Pagination page={page} count={users.data?.count ?? 0} onChange={setPage} />
      </div>
    </>
  )
}
