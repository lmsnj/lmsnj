import { ArrowLeft, ChevronLeft, ChevronRight, Search } from 'lucide-react'
import Alert from '../../../components/Alert'
import Pagination from '../../../components/Pagination'
import SelectField from '../../../components/SelectField'
import Spinner from '../../../components/Spinner'
import { STUDENT_STATUSES } from '../../../utils/rapor'
import { neighbour } from '../../../utils/studentProfile'
import StudentAvatar from './StudentAvatar'

// Daftar siswa di kiri + isi siswa di kanan (di HP isinya menutupi layar). Dipakai halaman Buku Induk (identitas)
// dan Rapor Siswa (nilai); yang berbeda hanya `children` (panel kanan), `listHeader`, dan `rowExtra`.

function Filters({ browser }) {
  const { filters, setFilter, groups } = browser
  const years = [...new Set(groups.map((g) => g.academic_year))].sort().reverse()
  const yearGroups = groups.filter(
    (g) => !filters.academic_year || g.academic_year === filters.academic_year,
  )
  return (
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
        onChange={(e) => setFilter('academic_year', e.target.value)}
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
    </div>
  )
}

export default function StudentBrowser({ browser, emptyText, listHeader, rowExtra, children }) {
  const { list, rows, shown, selected, select, filters } = browser
  const onListKey = (event) => {
    const step = { ArrowDown: 1, ArrowUp: -1 }[event.key]
    const target = step && shown && neighbour(rows, shown.id, step)
    if (!target) return
    event.preventDefault()
    // di layar sempit isi siswa menutupi daftar, jadi panah hanya memindahkan fokus
    if (window.matchMedia('(min-width: 80rem)').matches) select(target)
    document.getElementById(`siswa-${target.id}`)?.focus()
  }

  return (
    <section className="space-y-4">
      <Filters browser={browser} />
      <Alert type="error">{browser.error}</Alert>
      <div className="grid grid-cols-[minmax(0,1fr)] items-start gap-4 xl:grid-cols-[20rem_minmax(0,1fr)]">
        <div className="rounded-2xl bg-white shadow-sm ring-1 ring-slate-200 xl:sticky xl:top-4 xl:flex xl:max-h-[calc(100vh-2rem)] xl:flex-col">
          <div className="border-b border-slate-100 px-4 py-3">
            <p className="text-sm text-slate-500">
              <b className="text-slate-900">{list.data?.count ?? '…'}</b> siswa
              <span className="hidden xl:inline"> · tombol ↑ ↓ untuk berpindah</span>
            </p>
            {listHeader}
          </div>
          {list.loading && !list.data ? (
            <div className="py-10 text-center text-brand-600">
              <Spinner className="size-6" />
            </div>
          ) : !rows.length ? (
            <p className="px-4 py-10 text-center text-sm text-slate-500">
              {Object.values(filters).some(Boolean)
                ? 'Tidak ada siswa yang cocok dengan penyaring.'
                : emptyText}
            </p>
          ) : (
            <ul
              onKeyDown={onListKey}
              className={`p-2 xl:overflow-y-auto xl:[scrollbar-width:thin] ${list.loading ? 'opacity-60' : ''}`}
            >
              {rows.map((row) => {
                const active = shown?.id === row.id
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
                      {rowExtra?.(row)}
                    </button>
                  </li>
                )
              })}
            </ul>
          )}
          <div className="border-t border-slate-100 px-3 py-2 empty:hidden">
            <Pagination
              page={browser.page}
              count={list.data?.count ?? 0}
              onChange={browser.setPage}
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
            {children}
          </div>
        )}
      </div>
    </section>
  )
}

// Baris atas panel siswa: kembali ke daftar (HP), siswa sebelumnya / berikutnya, lalu tombol lain (`children`).
// `dark` = di atas latar hijau tua.
export function StudentPager({ browser, dark = false, children }) {
  const hover = dark ? 'hover:bg-white/10' : 'text-slate-600 hover:bg-slate-100'
  return (
    <div className="flex flex-wrap items-center justify-between gap-2">
      <button
        type="button"
        onClick={browser.close}
        className={`inline-flex items-center gap-1.5 rounded-lg px-2 py-1.5 text-sm font-medium xl:hidden ${hover}`}
      >
        <ArrowLeft className="size-4" aria-hidden="true" /> Daftar siswa
      </button>
      <div className="ml-auto flex flex-wrap items-center justify-end gap-1">
        {[
          [browser.previous, ChevronLeft, 'Siswa sebelumnya'],
          [browser.next, ChevronRight, 'Siswa berikutnya'],
        ].map(([target, Icon, label]) => (
          <button
            key={label}
            type="button"
            disabled={!target}
            onClick={() => browser.select(target)}
            aria-label={label}
            title={target ? `${label}: ${target.full_name}` : label}
            className={`rounded-lg p-2 disabled:opacity-40 ${hover}`}
          >
            <Icon className="size-5" aria-hidden="true" />
          </button>
        ))}
        {children}
      </div>
    </div>
  )
}
