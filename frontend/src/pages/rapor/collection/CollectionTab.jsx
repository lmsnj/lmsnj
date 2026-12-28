import { BellRing, CheckCircle2, ChevronDown, FileDown, RefreshCw, Send } from 'lucide-react'
import { useState } from 'react'
import { collectionApi, gradesApi } from '../../../api/rapor'
import Alert from '../../../components/Alert'
import Badge from '../../../components/Badge'
import Button from '../../../components/Button'
import Spinner from '../../../components/Spinner'
import TabHero, { HeroAction, HeroSelect } from '../../../components/rapor/TabHero'
import useFetch from '../../../hooks/useFetch'
import { toCsvBlob } from '../../../utils/csv'
import {
  COLLECTION_CSV_HEADER,
  COLLECTION_STATES,
  collectionCounts,
  collectionCsvRows,
  collectionRows,
  collectionShareText,
  defaultGrades,
  itemText,
} from '../../../utils/gradeCollection'
import { saveBlob } from '../../../utils/media'
import { termLabel } from '../../../utils/rapor'
import RecapShareModal from '../../admin/RecapShareModal'
import RemindModal from '../progress/RemindModal'

const dateTime = new Intl.DateTimeFormat('id-ID', { dateStyle: 'medium', timeStyle: 'short' })
const TEXT_TONES = { done: 'text-brand-700', partial: 'text-amber-700', none: 'text-red-700' }

function TeacherRow({ row, selected, onToggle }) {
  const [open, setOpen] = useState(false)
  const state = COLLECTION_STATES[row.state]
  const done = row.state === 'done'
  return (
    <li>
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
          className="flex min-w-0 flex-1 items-center gap-3 rounded-lg text-left focus-visible:outline-2 focus-visible:outline-brand-600"
        >
          <span className="min-w-0 flex-1">
            <span className={`block font-medium ${row.id ? 'text-slate-900' : 'text-red-700'}`}>
              {row.name}
            </span>
            <span className="block text-xs text-slate-500">
              {row.sheetsDone} dari {row.sheets} mapel-kelas lengkap, {row.collected}/{row.expected}{' '}
              nilai
              {row.last_upload && `, unggah terakhir ${dateTime.format(new Date(row.last_upload))}`}
            </span>
          </span>
          <Badge color={state.color}>{state.label}</Badge>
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
  const { data, error, loading, reload } = useFetch(
    collectionApi.get,
    activeTerm ? { term: activeTerm } : null,
  )
  const [chosen, setChosen] = useState(null) // null = ikuti bawaan
  const [filter, setFilter] = useState('all')
  const [selected, setSelected] = useState(() => new Set())
  const [modal, setModal] = useState('')

  if (terms.error || error) return <Alert type="error">{terms.error || error}</Alert>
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
  const shown = filter === 'all' ? rows : rows.filter((row) => row.state === filter)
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
      <TabHero
        title="Pengumpulan Nilai"
        subtitle="Guru yang sudah dan belum mengumpulkan nilai rapor semester ini"
        selects={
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
        stats={[
          { label: 'Sudah mengumpulkan', value: counts.done, note: 'guru' },
          { label: 'Sebagian', value: counts.partial, note: 'guru' },
          { label: 'Belum mengumpulkan', value: counts.none, note: 'guru' },
        ]}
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
          <div role="group" aria-label="Saring status" className="flex flex-wrap gap-1">
            {[
              ['all', 'Semua', counts.none + counts.partial + counts.done],
              ['none', 'Belum', counts.none],
              ['partial', 'Sebagian', counts.partial],
              ['done', 'Sudah', counts.done],
            ].map(([value, label, count]) => (
              <button
                key={value}
                type="button"
                aria-pressed={filter === value}
                onClick={() => setFilter(value)}
                className={`rounded-full px-3 py-1 text-sm ${
                  filter === value
                    ? 'bg-brand-600 text-white'
                    : 'bg-white text-slate-600 ring-1 ring-slate-200 hover:bg-slate-50'
                }`}
              >
                {label} ({count})
              </button>
            ))}
          </div>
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
            <TeacherRow key={row.id ?? 'none'} row={row} selected={selected} onToggle={toggle} />
          ))}
        </ul>
      ) : (
        <Alert type="info">Tidak ada guru pada pilihan ini.</Alert>
      )}
      <p className="text-xs text-slate-500">
        Yang dihitung: Form Nilai Guru yang diunggah guru itu, atau nilai yang diisi langsung di
        tabel. Nilai SAS yang ditarik otomatis dari LMS belum dihitung sebagai pengumpulan. Mapel
        yang diajar beberapa guru dipantau per guru.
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
