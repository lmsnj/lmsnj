import {
  BellRing,
  CheckCircle2,
  ChevronDown,
  FileDown,
  RefreshCw,
  Search,
  Send,
} from 'lucide-react'
import { useCallback, useEffect, useRef, useState } from 'react'
import { collectionApi, gradesApi } from '../../../api/rapor'
import Alert from '../../../components/Alert'
import Badge from '../../../components/Badge'
import Button from '../../../components/Button'
import Spinner from '../../../components/Spinner'
import { HeroAction, HeroSelect } from '../../../components/rapor/TabHero'
import useFetch from '../../../hooks/useFetch'
import { toCsvBlob } from '../../../utils/csv'
import {
  COLLECTION_CSV_HEADER,
  COLLECTION_STATES,
  collectedPercent,
  collectionCounts,
  collectionCsvRows,
  collectionRows,
  collectionShareText,
  countdownText,
  defaultGrades,
  freshTeachers,
  itemText,
  matchesSearch,
} from '../../../utils/gradeCollection'
import { saveBlob } from '../../../utils/media'
import { termLabel } from '../../../utils/rapor'
import RecapShareModal from '../../admin/RecapShareModal'
import RemindModal from '../progress/RemindModal'
import CollectionHero from './CollectionHero'

const dateTime = new Intl.DateTimeFormat('id-ID', { dateStyle: 'medium', timeStyle: 'short' })
const clock = new Intl.DateTimeFormat('id-ID', { timeStyle: 'short' })
const TEXT_TONES = { done: 'text-brand-700', partial: 'text-amber-700', none: 'text-red-700' }

const BAR_TONES = { done: 'bg-brand-600', partial: 'bg-amber-400', none: 'bg-slate-200' }
const REFRESH_MS = 60000

function TeacherRow({ row, selected, onToggle, fresh }) {
  const [open, setOpen] = useState(false)
  const state = COLLECTION_STATES[row.state]
  const done = row.state === 'done'
  const percent = collectedPercent(row)
  return (
    <li className={`transition-colors duration-700 ${fresh ? 'bg-brand-50' : ''}`}>
      <div className="flex items-center gap-3 px-4 py-3">
        <span className="flex size-4 shrink-0 items-center justify-center">
          {row.id && !done && (
            <input
              type="checkbox"
              className="size-4 rounded border-slate-300 text-brand-600 focus:ring-brand-500"
              checked={selected.has(row.id)}
              onChange={() => onToggle(row.id)}
              aria-label={`Pilih ${row.name} untuk diingatkan`}
            />
          )}
          {done && <CheckCircle2 className="size-4 text-brand-600" aria-hidden="true" />}
        </span>
        <button
          type="button"
          onClick={() => setOpen(!open)}
          aria-expanded={open}
          className="grid min-w-0 flex-1 grid-cols-[minmax(0,1fr)_auto_auto] items-center gap-x-3 gap-y-2 rounded-lg text-left focus-visible:outline-2 focus-visible:outline-brand-600 lg:grid-cols-[minmax(0,1fr)_minmax(0,1fr)_7.5rem_auto]"
        >
          <span className="min-w-0">
            <span
              className={`flex flex-wrap items-center gap-x-2 font-medium ${row.id ? 'text-slate-900' : 'text-red-700'}`}
            >
              {row.name}
              {fresh && <Badge color="green">Baru mengumpulkan</Badge>}
            </span>
            <span className="block text-xs text-slate-500">
              {row.sheetsDone} dari {row.sheets} mapel-kelas lengkap
              {row.last_upload && `, unggah terakhir ${dateTime.format(new Date(row.last_upload))}`}
            </span>
          </span>
          <span className="order-last col-span-3 lg:order-none lg:col-span-1">
            <span className="flex items-center gap-2">
              <span className="h-2 flex-1 overflow-hidden rounded-full bg-slate-100">
                <span
                  className={`block h-full rounded-full transition-all duration-700 motion-reduce:transition-none ${BAR_TONES[row.state]}`}
                  style={{ width: `${percent}%` }}
                />
              </span>
              <span className="w-10 text-right text-sm font-semibold text-slate-700 tabular-nums">
                {percent}%
              </span>
            </span>
            <span className="mt-1.5 flex flex-wrap gap-1" aria-hidden="true">
              {row.items.map((item) => (
                <span
                  key={`${item.class_group}-${item.curriculum}`}
                  title={`${item.subject}, ${item.class_group_name}: ${item.collected}/${item.expected}`}
                  className={`size-2.5 rounded-[3px] ${BAR_TONES[item.state]}`}
                />
              ))}
            </span>
          </span>
          <span className="lg:text-right">
            <Badge color={state.color}>{state.short}</Badge>
          </span>
          <ChevronDown
            className={`size-4 shrink-0 text-slate-500 transition ${open ? 'rotate-180' : ''}`}
            aria-hidden="true"
          />
        </button>
      </div>
      {open && (
        <ul className="space-y-1 bg-slate-50 py-2 pr-4 pl-11 text-sm">
          {row.items.map((item) => (
            <li key={`${item.class_group}-${item.curriculum}`}>
              <span className="flex justify-between gap-3">
                <span className="text-slate-700">
                  {item.subject}, {item.class_group_name}
                </span>
                <span className={`shrink-0 tabular-nums ${TEXT_TONES[item.state]}`}>
                  {item.collected}/{item.expected} {itemText(item)}
                </span>
              </span>
              {item.state === 'partial' && (
                <span className="block text-xs text-slate-500">
                  Belum ada nilai: {item.missing.join(', ')}
                </span>
              )}
            </li>
          ))}
        </ul>
      )}
    </li>
  )
}

// Pengumpulan Nilai (RPT-J05): pimpinan & admin memantau guru yang sudah / belum mengumpulkan nilai rapor, lalu
// mengingatkan lewat Ruang Obrolan atau membagikan rekapnya ke grup WhatsApp.
export default function CollectionTab() {
  const [term, setTerm] = useState('')
  const terms = useFetch(gradesApi.classGroups, null)
  const activeTerm = term || String(terms.data?.term ?? '')
  const previous = useRef(null)
  const [fresh, setFresh] = useState([])
  const [updated, setUpdated] = useState(() => new Date())
  const load = useCallback(async (params) => {
    if (!params) return null // semester belum diketahui
    const next = await collectionApi.get(params)
    setFresh(freshTeachers(previous.current, next))
    setUpdated(new Date())
    previous.current = next
    return next
  }, [])
  const { data, error, loading, reload } = useFetch(load, activeTerm ? { term: activeTerm } : null)
  // Halaman bisa dibiarkan terbuka di layar ruang guru; tab yang tidak terlihat tidak membebani server.
  useEffect(() => {
    const timer = setInterval(() => document.hidden || reload(), REFRESH_MS)
    return () => clearInterval(timer)
  }, [reload])
  const [chosen, setChosen] = useState(null) // null = ikuti bawaan
  const [filter, setFilter] = useState('all')
  const [query, setQuery] = useState('')
  const [selected, setSelected] = useState(() => new Set())
  const [modal, setModal] = useState('')

  if (terms.error || (error && !data)) return <Alert type="error">{terms.error || error}</Alert>
  if (terms.data && !terms.data.terms.length)
    return (
      <Alert type="info">
        Belum ada semester. Tambahkan di Pengaturan → Tahun Ajaran & Semester.
      </Alert>
    )
  if (!data)
    return (
      <div className="py-16 text-center text-brand-600">
        <Spinner className="size-8" />
      </div>
    )

  const grades = chosen ?? defaultGrades(data)
  const rows = collectionRows(data, grades)
  const counts = collectionCounts(rows)
  const shown = rows.filter(
    (row) => (filter === 'all' || row.state === filter) && matchesSearch(row, query.trim()),
  )
  const freshNames = rows
    .filter((row) => fresh.includes(row.id))
    .map((row) => row.name)
    .join(', ')
  const pending = rows.filter((row) => row.id && row.state !== 'done').map((row) => row.id)
  // pilihan lama yang sudah lengkap / di luar tingkat terpilih tidak ikut dikirimi pesan
  const targets = pending.filter((id) => selected.has(id))
  const termText = termLabel(data.term)

  const toggle = (id) => {
    const next = new Set(selected)
    if (!next.delete(id)) next.add(id)
    setSelected(next)
  }
  const toggleGrade = (grade) => {
    const next = data.grades.filter((g) => (g === grade ? !grades.includes(g) : grades.includes(g)))
    if (next.length) setChosen(next)
  }
  const download = () => {
    const url = URL.createObjectURL(toCsvBlob(COLLECTION_CSV_HEADER, collectionCsvRows(rows)))
    saveBlob(url, `Pengumpulan Nilai ${termText.replace('/', '-')}.csv`)
    URL.revokeObjectURL(url)
  }

  return (
    <section className="space-y-5">
      <CollectionHero
        rows={rows}
        counts={counts}
        filter={filter}
        onFilter={setFilter}
        countdown={countdownText(data.report_date, new Date())}
        live={
          error
            ? 'Koneksi terputus, data terakhir masih ditampilkan'
            : `Diperbarui otomatis tiap menit, terakhir pukul ${clock.format(updated)}`
        }
        select={
          <HeroSelect
            label="Semester"
            value={activeTerm}
            onChange={(e) => {
              setTerm(e.target.value)
              setChosen(null)
              setSelected(new Set())
            }}
            options={(terms.data?.terms ?? []).map((t) => ({
              value: String(t.id),
              label: `${termLabel(t)}${t.is_active ? ' (aktif)' : ''}`,
            }))}
          />
        }
        actions={
          <>
            <HeroAction icon={Send} onClick={() => setModal('share')} disabled={!rows.length}>
              Bagikan ke Grup WA
            </HeroAction>
            <HeroAction icon={FileDown} onClick={download} disabled={!rows.length}>
              Unduh CSV
            </HeroAction>
            <HeroAction icon={RefreshCw} onClick={reload} busy={loading}>
              Muat ulang
            </HeroAction>
          </>
        }
      />
      <p role="status" className="sr-only">
        {freshNames && `Baru mengumpulkan nilai: ${freshNames}`}
      </p>

      {data.outside.length > 0 && (
        <Alert type="warning">
          <p className="font-medium">
            Ada nilai dari guru yang bukan pengampu kelasnya. Nilai ini ikut dihitung di rapor:
          </p>
          <ul className="mt-1 list-disc pl-5">
            {data.outside.map((o) => (
              <li key={`${o.teacher}-${o.subject}-${o.class_group_name}`}>
                {o.teacher}: {o.subject} {o.class_group_name} ({o.count} siswa)
              </li>
            ))}
          </ul>
        </Alert>
      )}

      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap items-center gap-x-4 gap-y-2">
          <label className="relative">
            <span className="sr-only">Cari guru, mapel, atau kelas</span>
            <Search
              className="pointer-events-none absolute top-1/2 left-3 size-4 -translate-y-1/2 text-slate-400"
              aria-hidden="true"
            />
            <input
              type="search"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="Cari guru, mapel, kelas"
              className="w-64 max-w-full rounded-lg border-0 bg-white py-2 pr-3 pl-9 text-base ring-1 ring-slate-300 focus:ring-2 focus:ring-brand-500 sm:text-sm"
            />
          </label>
          <fieldset className="flex flex-wrap items-center gap-3 text-sm text-slate-700">
            <legend className="sr-only">Tingkat</legend>
            {data.grades.map((grade) => (
              <label key={grade} className="inline-flex items-center gap-1.5">
                <input
                  type="checkbox"
                  className="size-4 rounded border-slate-300 text-brand-600 focus:ring-brand-500"
                  checked={grades.includes(grade)}
                  onChange={() => toggleGrade(grade)}
                />
                Kelas {grade}
              </label>
            ))}
          </fieldset>
        </div>
        <div className="flex flex-wrap gap-2">
          <Button
            size="sm"
            variant="secondary"
            disabled={!pending.length}
            onClick={() => setSelected(new Set(pending))}
          >
            Pilih semua yang belum ({pending.length})
          </Button>
          <Button size="sm" disabled={!targets.length} onClick={() => setModal('remind')}>
            <BellRing className="size-4" aria-hidden="true" /> Ingatkan ({targets.length})
          </Button>
        </div>
      </div>

      {shown.length ? (
        <ul className="divide-y divide-slate-100 overflow-hidden rounded-2xl bg-white shadow-sm ring-1 ring-slate-200">
          {shown.map((row) => (
            <TeacherRow
              key={row.id ?? 'none'}
              row={row}
              selected={selected}
              onToggle={toggle}
              fresh={fresh.includes(row.id)}
            />
          ))}
        </ul>
      ) : (
        <div className="flex flex-wrap items-center gap-3 rounded-2xl bg-white p-5 text-sm text-slate-600 ring-1 ring-slate-200">
          Tidak ada guru yang cocok dengan pilihan ini.
          <Button
            size="sm"
            variant="secondary"
            onClick={() => {
              setFilter('all')
              setQuery('')
            }}
          >
            Tampilkan semua
          </Button>
        </div>
      )}
      <p className="text-xs text-slate-500">
        Kotak kecil = satu mapel-kelas: hijau lengkap, kuning sebagian, abu-abu kosong. Yang
        dihitung: Form Nilai Guru yang diunggah guru itu, atau nilai yang diisi langsung di tabel.
        Nilai SAS yang ditarik otomatis dari LMS belum dihitung sebagai pengumpulan. Mapel yang
        diajar beberapa guru dipantau per guru.
      </p>

      {modal === 'remind' && (
        <RemindModal
          term={data.term.id}
          users={targets}
          defaultMessage={data.default_message}
          send={(payload) => collectionApi.remind({ ...payload, grades })}
          onClose={() => setModal('')}
          onSent={() => {}}
        />
      )}
      {modal === 'share' && (
        <RecapShareModal
          title="Bagikan Pengumpulan Nilai"
          text={collectionShareText({
            rows,
            termText,
            grades,
            dateText: dateTime.format(new Date()),
          })}
          onClose={() => setModal('')}
        />
      )}
    </section>
  )
}
