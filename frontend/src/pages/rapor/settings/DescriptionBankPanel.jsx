import { Copy } from 'lucide-react'
import { useState } from 'react'
import { curriculaApi, descriptionsApi, predicatesApi } from '../../../api/rapor'
import Alert from '../../../components/Alert'
import Button from '../../../components/Button'
import Spinner from '../../../components/Spinner'
import { inputClass } from '../../../components/TextField'
import useFetch from '../../../hooks/useFetch'
import { getErrorMessage } from '../../../utils/errors'
import StructureYearBar from './StructureYearBar'

// Bank Deskripsi Capaian (RPT-C04, isi sheet CAPAIAN SMT n): satu kalimat per mapel per predikat,
// ditambah baris Kokurikuler. Disimpan otomatis saat kotak ditinggalkan; kosong = dihapus.

const fieldClass = `${inputClass} ring-slate-300`
const loadBank = (params) =>
  Promise.all([curriculaApi.list(params), descriptionsApi.list(params), predicatesApi.list()]).then(
    ([curricula, descriptions, predicates]) => ({ params, curricula, descriptions, predicates }),
  )

const cellKey = (curriculum, predicate) => `${curriculum ?? 'ko'}:${predicate}`

function DescriptionCell({ label, entry, canEdit, onSave }) {
  const [text, setText] = useState(entry?.text ?? '')
  return (
    <textarea
      aria-label={label}
      rows={3}
      value={text}
      disabled={!canEdit}
      onChange={(e) => setText(e.target.value)}
      onBlur={() => text !== (entry?.text ?? '') && onSave(text)}
      className={`${fieldClass} min-w-56 text-sm`}
    />
  )
}

export default function DescriptionBankPanel({ canEdit: allowed, programs, semesters }) {
  const [filter, setFilter] = useState({
    academic_year: '',
    program: '',
    semester_number: '1',
  })
  const [copyFrom, setCopyFrom] = useState('')
  const [message, setMessage] = useState({ type: 'success', text: '' })
  const program = filter.program || (programs?.[0] ? String(programs[0].id) : '')
  const years = useFetch(curriculaApi.years, { ...filter, program })
  const year = filter.academic_year || years.data?.default || ''
  // selama pilihan baru dimuat, isian ditahan (status kunci belum diketahui)
  const canEdit = allowed && Boolean(year) && !years.loading && !years.data?.locked_by.length
  const bank = useFetch(program && year ? loadBank : () => Promise.resolve(null), {
    academic_year: year,
    program,
    semester_number: filter.semester_number,
  })

  // Data pilihan sebelumnya tidak ditampilkan; muat ulang setelah menyimpan tidak menghapus ketikan di kotak lain.
  const shown = bank.data?.params
  const ready =
    shown?.academic_year === year &&
    shown?.program === program &&
    shown?.semester_number === filter.semester_number

  const entries = {}
  for (const d of bank.data?.descriptions ?? []) entries[cellKey(d.curriculum, d.predicate)] = d

  const save = async (curriculum, predicate, text) => {
    const entry = entries[cellKey(curriculum, predicate)]
    try {
      if (entry && !text.trim()) await descriptionsApi.remove(entry.id)
      else if (entry) await descriptionsApi.update(entry.id, { text })
      else if (text.trim())
        await descriptionsApi.create({
          program,
          academic_year: year,
          semester_number: Number(filter.semester_number),
          curriculum,
          predicate,
          text,
        })
      setMessage({ type: 'success', text: 'Deskripsi tersimpan.' })
      bank.reload()
    } catch (err) {
      setMessage({ type: 'error', text: getErrorMessage(err) })
    }
  }

  const copy = async () => {
    try {
      const { copied } = await descriptionsApi.copySemester({
        program,
        academic_year: year,
        from_semester: Number(copyFrom),
        to_semester: Number(filter.semester_number),
      })
      setMessage({
        type: 'success',
        text: `${copied} deskripsi disalin (yang sudah ada tidak ditimpa).`,
      })
      bank.reload()
    } catch (err) {
      setMessage({ type: 'error', text: getErrorMessage(err) })
    }
  }

  const predicates = bank.data?.predicates ?? []
  const rows = [
    ...(bank.data?.curricula ?? []).map((c) => ({
      id: c.id,
      label: c.subject_name,
      group: c.subject_group_name,
    })),
    { id: null, label: 'Kokurikuler', group: '' },
  ]

  return (
    <section className="space-y-3">
      <StructureYearBar
        info={years.data}
        filter={filter}
        onFilter={(next) => {
          setMessage({ type: 'success', text: '' })
          setFilter(next)
        }}
        program={program}
        programs={programs}
        semesters={semesters}
        canEdit={allowed}
        onCopied={() => {
          years.reload()
          bank.reload()
        }}
      >
        {canEdit && (
          <div className="flex items-center gap-2">
            <select
              aria-label="Salin dari semester"
              value={copyFrom}
              onChange={(e) => setCopyFrom(e.target.value)}
              className={`${fieldClass} max-w-44`}
            >
              <option value="">Salin dari semester...</option>
              {semesters
                .filter((n) => String(n) !== filter.semester_number)
                .map((n) => (
                  <option key={n} value={n}>
                    Semester {n}
                  </option>
                ))}
            </select>
            <Button size="sm" variant="secondary" disabled={!copyFrom} onClick={copy}>
              <Copy className="size-3.5" aria-hidden="true" /> Salin
            </Button>
          </div>
        )}
      </StructureYearBar>
      <Alert type={message.type}>{message.text}</Alert>
      <Alert type="error">{years.error || bank.error}</Alert>
      <div className="rounded-xl bg-white p-4 shadow-sm ring-1 ring-slate-200 sm:p-5">
        <h2 className="text-lg font-semibold text-slate-900">Bank Deskripsi Capaian {year}</h2>
        <p className="mb-4 text-sm text-slate-500">
          Deskripsi rapor tiap siswa diambil dari sini sesuai predikat nilainya; guru tetap bisa
          mengedit per siswa.
        </p>
        {!program ? (
          <p className="text-sm text-slate-500">Tambahkan program keahlian terlebih dahulu.</p>
        ) : !year && years.data ? (
          <p className="text-sm text-slate-500">
            Tambahkan tahun ajaran terlebih dahulu (bagian Tahun Ajaran &amp; Semester).
          </p>
        ) : !ready && !years.error && !bank.error ? (
          <Spinner className="size-6 text-brand-600" />
        ) : !predicates.length ? (
          <p className="text-sm text-slate-500">Atur predikat terlebih dahulu (bagian Predikat).</p>
        ) : (
          <div className="overflow-x-auto">
            <table className="min-w-full text-left text-sm">
              <thead>
                <tr className="text-slate-500">
                  <th className="px-2 py-2 font-medium">Mapel</th>
                  {predicates.map((p) => (
                    <th key={p.id} className="px-2 py-2 font-medium">
                      {p.name} ({p.min_score}–{p.max_score})
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {rows.map((row) => (
                  <tr key={row.id ?? 'ko'} className="align-top">
                    <td className="px-2 py-2">
                      <div className="font-medium text-slate-800">{row.label}</div>
                      <div className="text-xs text-slate-400">{row.group}</div>
                    </td>
                    {predicates.map((p) => (
                      <td key={p.id} className="px-2 py-2">
                        <DescriptionCell
                          key={`${entries[cellKey(row.id, p.id)]?.id}-${entries[cellKey(row.id, p.id)]?.text}`}
                          label={`${row.label} – ${p.name}`}
                          entry={entries[cellKey(row.id, p.id)]}
                          canEdit={canEdit}
                          onSave={(text) => save(row.id, p.id, text)}
                        />
                      </td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </section>
  )
}
