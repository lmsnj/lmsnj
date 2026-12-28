import { BellRing, CheckCircle2, ChevronDown } from 'lucide-react'
import { useState } from 'react'
import { gradesApi, progressApi } from '../../../api/rapor'
import Alert from '../../../components/Alert'
import Button from '../../../components/Button'
import Spinner from '../../../components/Spinner'
import useFetch from '../../../hooks/useFetch'
import {
  classGroupMatches,
  incompleteRecipients,
  PROGRESS_FILTERS,
  progressTone,
  termLabel,
} from '../../../utils/rapor'
import { CELL_TONES, subjectsByGroup } from '../../../utils/progressBoard'
import ClassGroupRow from './ClassGroupRow'
import ProgressHero from './ProgressHero'
import RemindModal from './RemindModal'

// Dasbor Progres Rapor (RPT-J01..J03): pimpinan & admin melihat seberapa jauh pengisian rapor semester ini, per rombel
// dan per guru, lalu mengirim pengingat lewat Ruang Obrolan ke guru / wali kelas yang belum lengkap.

const TONES = {
  green: 'bg-brand-500',
  amber: 'bg-amber-400',
  red: 'bg-red-500',
}
function Meter({ label, filled, expected, percent }) {
  return (
    <div>
      <div className="mb-1 flex items-baseline justify-between gap-2 text-xs">
        <span className="font-medium text-slate-600">{label}</span>
        <span className="text-slate-500 tabular-nums">
          {percent}%{' '}
          <span className="text-slate-400">
            ({filled}/{expected})
          </span>
        </span>
      </div>
      <div
        className="h-2 overflow-hidden rounded-full bg-slate-100"
        role="progressbar"
        aria-label={label}
        aria-valuemin={0}
        aria-valuemax={100}
        aria-valuenow={percent}
      >
        <div
          className={`h-full rounded-full transition-all ${TONES[progressTone(percent)]}`}
          style={{ width: `${percent}%` }}
        />
      </div>
    </div>
  )
}

function Check({ checked, onChange, label }) {
  return (
    <input
      type="checkbox"
      className="size-4 shrink-0 rounded border-slate-300 text-brand-600 focus:ring-brand-500"
      checked={checked}
      onChange={onChange}
      aria-label={label}
    />
  )
}

function TeacherRow({ row, selected, onToggle }) {
  const [open, setOpen] = useState(false)
  const done = row.filled >= row.expected
  return (
    <li className="rounded-xl bg-white shadow-sm ring-1 ring-slate-200">
      <div className="flex items-center gap-3 p-3">
        {row.id && !done ? (
          <Check
            checked={selected.has(row.id)}
            onChange={() => onToggle(row.id)}
            label={`Pilih ${row.name} untuk diingatkan`}
          />
        ) : (
          <span className="flex size-4 shrink-0 items-center justify-center">
            {done && <CheckCircle2 className="size-4 text-brand-600" aria-label="Lengkap" />}
          </span>
        )}
        <div className="min-w-0 flex-1">
          <div className="flex flex-wrap items-center gap-2">
            <span className={`font-medium ${row.id ? 'text-slate-900' : 'text-red-700'}`}>
              {row.name}
            </span>
            {row.incomplete > 0 && (
              <span className="text-xs text-slate-500">
                {row.incomplete} mapel-rombel belum lengkap
              </span>
            )}
          </div>
          <Meter
            label="Nilai terisi"
            filled={row.filled}
            expected={row.expected}
            percent={row.percent}
          />
        </div>
        <button
          type="button"
          onClick={() => setOpen((v) => !v)}
          aria-expanded={open}
          aria-label={`Rincian ${row.name}`}
          className="rounded-lg p-2 text-slate-500 hover:bg-slate-100"
        >
          <ChevronDown
            className={`size-4 transition ${open ? 'rotate-180' : ''}`}
            aria-hidden="true"
          />
        </button>
      </div>
      {open && (
        <ul className="border-t border-slate-100 px-3 py-2 text-sm">
          {row.items.map((item) => (
            <li
              key={`${item.class_group}-${item.curriculum}`}
              className="flex justify-between gap-3 py-1"
            >
              <span className="text-slate-700">
                {item.subject} · {item.class_group_name}
              </span>
              <span
                className={`tabular-nums ${item.filled < item.expected ? 'text-amber-700' : 'text-brand-700'}`}
              >
                {item.filled}/{item.expected}
              </span>
            </li>
          ))}
        </ul>
      )}
    </li>
  )
}

export default function ProgressTab() {
  const [term, setTerm] = useState('')
  const groups = useFetch(gradesApi.classGroups, term ? { term } : null)
  const activeTerm = term || String(groups.data?.term ?? '')
  const progress = useFetch(progressApi.get, activeTerm ? { term: activeTerm } : null)
  const [filter, setFilter] = useState('all')
  const [selected, setSelected] = useState(() => new Set())
  const [reminding, setReminding] = useState(false)
  const data = progress.data

  const toggle = (id) =>
    setSelected((old) => {
      const next = new Set(old)
      if (next.has(id)) next.delete(id)
      else next.add(id)
      return next
    })

  if (groups.error) return <Alert type="error">{groups.error}</Alert>
  if (!groups.data)
    return (
      <div className="py-16 text-center text-brand-600">
        <Spinner className="size-8" />
      </div>
    )
  if (!groups.data.terms.length)
    return (
      <Alert type="info">
        Belum ada semester. Tambahkan di Pengaturan → Tahun Ajaran & Semester.
      </Alert>
    )

  const rows = (data?.class_groups ?? []).filter((r) => classGroupMatches(r, filter))
  const behind = incompleteRecipients(data)
  const subjects = subjectsByGroup(data)
  const termSelect = (
    <select
      aria-label="Semester"
      value={activeTerm}
      onChange={(e) => {
        setTerm(e.target.value)
        setSelected(new Set())
      }}
      className="rounded-lg border-0 bg-white/10 px-3 py-2 text-base font-medium text-white ring-1 ring-white/25 ring-inset focus:ring-2 focus:ring-amber-300 sm:text-sm [&>option]:text-slate-900"
    >
      {groups.data.terms.map((t) => (
        <option key={t.id} value={String(t.id)}>
          {`${termLabel(t)}${t.is_active ? ' (aktif)' : ''}`}
        </option>
      ))}
    </select>
  )

  return (
    <section className="space-y-5">
      {progress.error && <Alert type="error">{progress.error}</Alert>}
      {!data && !progress.error && (
        <div className="py-12 text-center text-brand-600">
          <Spinner className="size-8" />
        </div>
      )}
      {data && !data.class_groups.length && (
        <div className="space-y-3 rounded-2xl bg-brand-900 p-5">
          {termSelect}
          <Alert type="info">Belum ada rombel pada tahun ajaran {data.term.academic_year}.</Alert>
        </div>
      )}
      {data && data.class_groups.length > 0 && (
        <>
          <ProgressHero data={data} termSelect={termSelect} onReload={progress.reload} />

          <div className="grid grid-cols-[minmax(0,1fr)] items-start gap-5 xl:grid-cols-[minmax(0,3fr)_minmax(0,2fr)]">
            <div className="space-y-3">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <h2 className="text-lg font-semibold text-slate-900">Per Rombel</h2>
                <div role="group" aria-label="Saring rombel" className="flex flex-wrap gap-1">
                  {Object.entries(PROGRESS_FILTERS).map(([value, label]) => (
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
                      {label} ({data.class_groups.filter((r) => classGroupMatches(r, value)).length}
                      )
                    </button>
                  ))}
                </div>
              </div>
              {rows.length ? (
                <div className="overflow-hidden rounded-2xl bg-white shadow-sm ring-1 ring-slate-200">
                  <p className="flex flex-wrap items-center gap-x-4 gap-y-1 border-b border-slate-100 px-4 py-2.5 text-xs text-slate-600">
                    Tiap kotak = satu mapel, bulatan = data wali kelas.
                    {[
                      ['done', 'Lengkap'],
                      ['partial', 'Sebagian'],
                      ['empty', 'Kosong'],
                    ].map(([tone, label]) => (
                      <span key={tone} className="inline-flex items-center gap-1.5">
                        <span
                          className={`size-2.5 rounded-[3px] ${CELL_TONES[tone]}`}
                          aria-hidden="true"
                        />
                        {label}
                      </span>
                    ))}
                  </p>
                  <ul className="divide-y divide-slate-100">
                    {rows.map((row) => (
                      <ClassGroupRow
                        key={row.id}
                        row={row}
                        subjects={subjects[row.id] ?? []}
                        selected={selected}
                        onToggle={toggle}
                      />
                    ))}
                  </ul>
                </div>
              ) : (
                <Alert type="info">Tidak ada rombel pada pilihan ini.</Alert>
              )}
            </div>

            <div className="space-y-3">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <h2 className="text-lg font-semibold text-slate-900">Per Guru Mapel</h2>
                <div className="flex flex-wrap gap-2">
                  <Button
                    size="sm"
                    variant="secondary"
                    disabled={!behind.length}
                    onClick={() => setSelected(new Set(behind))}
                  >
                    Pilih yang belum lengkap ({behind.length})
                  </Button>
                  <Button size="sm" disabled={!selected.size} onClick={() => setReminding(true)}>
                    <BellRing className="size-4" aria-hidden="true" /> Ingatkan ({selected.size})
                  </Button>
                </div>
              </div>
              <p className="text-xs text-slate-500">
                Paling tertinggal di atas. Penanggung jawab = guru pengampu mapel itu di kelas LMS
                rombelnya, atau guru di Struktur Kurikulum jika kelasnya belum punya pengampu.
                &quot;Pilih yang belum lengkap&quot; juga memilih wali kelas yang datanya belum
                lengkap.
              </p>
              {data.teachers.length ? (
                <ul className="space-y-2">
                  {data.teachers.map((row) => (
                    <TeacherRow
                      key={row.id ?? 'none'}
                      row={row}
                      selected={selected}
                      onToggle={toggle}
                    />
                  ))}
                </ul>
              ) : (
                <Alert type="info">Struktur kurikulum semester ini masih kosong.</Alert>
              )}
            </div>
          </div>
        </>
      )}
      {reminding && (
        <RemindModal
          term={data.term.id}
          users={[...selected]}
          defaultMessage={data.default_message}
          onClose={() => setReminding(false)}
          onSent={() => setSelected(new Set())}
        />
      )}
    </section>
  )
}
