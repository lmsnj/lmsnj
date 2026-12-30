import { BellRing, FileDown, RefreshCw, Search, Send } from 'lucide-react'
import { useCallback, useEffect, useRef, useState } from 'react'
import { gradesApi, homeroomProgressApi } from '../../../api/rapor'
import Alert from '../../../components/Alert'
import Button from '../../../components/Button'
import { HeroAction, HeroSelect } from '../../../components/rapor/TabHero'
import Spinner from '../../../components/Spinner'
import useFetch from '../../../hooks/useFetch'
import { toCsvBlob } from '../../../utils/csv'
import { countdownText, defaultGrades } from '../../../utils/gradeCollection'
import {
  freshGroups,
  HOMEROOM_CSV_HEADER,
  HOMEROOM_STATES,
  homeroomCounts,
  homeroomCsvRows,
  homeroomRows,
  homeroomShareText,
  matchesHomeroom,
} from '../../../utils/homeroomBoard'
import { saveBlob } from '../../../utils/media'
import { termLabel } from '../../../utils/rapor'
import RecapShareModal from '../../admin/RecapShareModal'
import CollectionHero from '../collection/CollectionHero'
import RemindModal from '../progress/RemindModal'
import HomeroomProgressRow from './HomeroomProgressRow'

const dateTime = new Intl.DateTimeFormat('id-ID', { dateStyle: 'medium', timeStyle: 'short' })
const clock = new Intl.DateTimeFormat('id-ID', { timeStyle: 'short' })
const REFRESH_MS = 120000

// Progres Wali Kelas (RPT-J06): pimpinan & admin memantau isian wajib semua wali kelas lalu mengingatkan; wali kelas
// melihat yang masih harus ia isi untuk rombelnya sendiri.
export default function HomeroomProgressTab() {
  const [term, setTerm] = useState('')
  const terms = useFetch(gradesApi.classGroups, null)
  const activeTerm = term || String(terms.data?.term ?? '')
  const previous = useRef(null)
  const [fresh, setFresh] = useState([])
  const [updated, setUpdated] = useState(() => new Date())
  const load = useCallback(async (params) => {
    if (!params) return null // semester belum diketahui
    const next = await homeroomProgressApi.get(params)
    setFresh(freshGroups(previous.current, next))
    setUpdated(new Date())
    previous.current = next
    return next
  }, [])
  const { data, error, loading, reload } = useFetch(load, activeTerm ? { term: activeTerm } : null)
  useEffect(() => {
    const timer = setInterval(() => document.hidden || reload(), REFRESH_MS)
    return () => clearInterval(timer)
  }, [reload])
  const [chosen, setChosen] = useState(null) // null = ikuti bawaan
  const [filter, setFilter] = useState('all')
  const [query, setQuery] = useState('')
  const [selected, setSelected] = useState(() => new Set()) // id rombel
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

  const { own } = data
  const grades = own ? data.grades : (chosen ?? defaultGrades(data))
  const rows = homeroomRows(data, grades)
  const counts = homeroomCounts(rows)
  const shown = rows.filter(
    (row) => (filter === 'all' || row.status === filter) && matchesHomeroom(row, query.trim()),
  )
  const pending = rows.filter((row) => row.homeroom_teacher && row.todo)
  const targets = [
    ...new Set(pending.filter((r) => selected.has(r.id)).map((r) => r.homeroom_teacher.id)),
  ]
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
    const url = URL.createObjectURL(toCsvBlob(HOMEROOM_CSV_HEADER, homeroomCsvRows(rows)))
    saveBlob(url, `Progres Wali Kelas ${termText.replace('/', '-')}.csv`)
    URL.revokeObjectURL(url)
  }

  return (
    <section className="space-y-5">
      <CollectionHero
        title={own ? 'Isian Wali Kelas Saya' : 'Progres Wali Kelas'}
        unit="kelas"
        noun="isian wajib terisi"
        states={HOMEROOM_STATES}
        rows={rows}
        counts={counts}
        filter={filter}
        onFilter={setFilter}
        countdown={countdownText(data.report_date, new Date())}
        live={
          error
            ? 'Koneksi terputus, data terakhir masih ditampilkan'
            : `Diperbarui otomatis tiap 2 menit, terakhir pukul ${clock.format(updated)}`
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
            {!own && (
              <>
                <HeroAction icon={Send} onClick={() => setModal('share')} disabled={!rows.length}>
                  Bagikan ke Grup WA
                </HeroAction>
                <HeroAction icon={FileDown} onClick={download} disabled={!rows.length}>
                  Unduh CSV
                </HeroAction>
              </>
            )}
            <HeroAction icon={RefreshCw} onClick={reload} busy={loading}>
              Muat ulang
            </HeroAction>
          </>
        }
      />

      {!own && (
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex flex-wrap items-center gap-x-4 gap-y-2">
            <label className="relative">
              <span className="sr-only">Cari kelas atau wali kelas</span>
              <Search
                className="pointer-events-none absolute top-1/2 left-3 size-4 -translate-y-1/2 text-slate-400"
                aria-hidden="true"
              />
              <input
                type="search"
                value={query}
                onChange={(e) => setQuery(e.target.value)}
                placeholder="Cari kelas, wali kelas"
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
              onClick={() => setSelected(new Set(pending.map((row) => row.id)))}
            >
              Pilih semua yang belum ({pending.length})
            </Button>
            <Button size="sm" disabled={!targets.length} onClick={() => setModal('remind')}>
              <BellRing className="size-4" aria-hidden="true" /> Ingatkan ({targets.length})
            </Button>
          </div>
        </div>
      )}

      {shown.length ? (
        <ul className="divide-y divide-slate-100 overflow-hidden rounded-2xl bg-white shadow-sm ring-1 ring-slate-200">
          {shown.map((row) => (
            <HomeroomProgressRow
              key={row.id}
              row={row}
              term={data.term.id}
              own={own}
              selected={selected}
              onToggle={toggle}
              fresh={fresh.includes(row.id)}
            />
          ))}
        </ul>
      ) : (
        <div className="flex flex-wrap items-center gap-3 rounded-2xl bg-white p-5 text-sm text-slate-600 ring-1 ring-slate-200">
          {rows.length
            ? 'Tidak ada kelas yang cocok dengan pilihan ini.'
            : 'Belum ada kelas perwalian berisi siswa pada semester ini.'}
          {rows.length > 0 && (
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
          )}
        </div>
      )}
      <p className="text-xs text-slate-500">
        Yang wajib diisi wali kelas: ketidakhadiran (Sakit/Izin/Tanpa keterangan, isi 0 jika tidak
        pernah absen) dan catatan wali kelas. Ekstrakurikuler boleh kosong. Kokurikuler terisi
        otomatis dari nilai.
      </p>

      {modal === 'remind' && (
        <RemindModal
          term={data.term.id}
          users={targets}
          defaultMessage={data.default_message}
          send={(payload) => homeroomProgressApi.remind({ ...payload, grades })}
          onClose={() => setModal('')}
          onSent={() => {}}
        />
      )}
      {modal === 'share' && (
        <RecapShareModal
          title="Bagikan Progres Wali Kelas"
          text={homeroomShareText({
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
