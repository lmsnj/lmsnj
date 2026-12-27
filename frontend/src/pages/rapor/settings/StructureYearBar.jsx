import { Copy, Lock } from 'lucide-react'
import { useState } from 'react'
import { curriculaApi } from '../../../api/rapor'
import Alert from '../../../components/Alert'
import Button from '../../../components/Button'
import SelectField from '../../../components/SelectField'
import { getErrorMessage } from '../../../utils/errors'
import { copySourceYears, copyYearText } from '../../../utils/rapor'

// Bilah penyaring bersama Struktur Kurikulum & Bank Deskripsi (RPT-A09): tahun ajaran, jurusan, semester, salin dari
// tahun lain, dan pemberitahuan terkunci. `info` = respons curriculaApi.years.
export default function StructureYearBar({
  info,
  filter,
  onFilter,
  program,
  programs,
  semesters,
  canEdit,
  onCopied,
  children,
}) {
  const [source, setSource] = useState('')
  const [busy, setBusy] = useState(false)
  const [message, setMessage] = useState({ type: 'success', text: '' })
  const years = info?.years ?? []
  const year = filter.academic_year || info?.default || ''
  const sources = copySourceYears(years, year)
  const lockedBy = info?.locked_by ?? []

  const change = (patch) => {
    setMessage({ type: 'success', text: '' })
    onFilter({ ...filter, ...patch })
  }
  const copy = async () => {
    setBusy(true)
    try {
      const result = await curriculaApi.copyYear({ from_year: source, to_year: year })
      setMessage({ type: 'success', text: copyYearText(result, source, year) })
      setSource('')
      onCopied()
    } catch (err) {
      setMessage({ type: 'error', text: getErrorMessage(err) })
    } finally {
      setBusy(false)
    }
  }

  return (
    <>
      <div className="flex flex-wrap items-end gap-3 rounded-xl bg-white p-4 shadow-sm ring-1 ring-slate-200">
        <SelectField
          label="Tahun ajaran"
          value={year}
          onChange={(e) => {
            setSource('')
            change({ academic_year: e.target.value })
          }}
          options={years.map((y) => ({
            value: y.academic_year,
            label: `${y.academic_year}${y.curricula ? '' : ' (kosong)'}`,
          }))}
          className="min-w-40"
        />
        <SelectField
          label="Jurusan"
          value={program}
          onChange={(e) => change({ program: e.target.value })}
          options={(programs ?? []).map((p) => ({ value: String(p.id), label: p.code }))}
          className="min-w-40"
        />
        <SelectField
          label="Semester ke"
          value={filter.semester_number}
          onChange={(e) => change({ semester_number: e.target.value })}
          options={semesters.map((n) => ({ value: String(n), label: `Semester ${n}` }))}
          className="min-w-40"
        />
        {children}
      </div>
      {canEdit && sources.length > 0 && (
        <div className="flex flex-wrap items-end gap-3 rounded-xl bg-white p-4 shadow-sm ring-1 ring-slate-200">
          <SelectField
            label={`Isi ${year} dari tahun lain`}
            value={source}
            onChange={(e) => setSource(e.target.value)}
            options={[
              { value: '', label: 'Pilih tahun asal...' },
              ...sources.map((y) => ({ value: y, label: y })),
            ]}
            className="min-w-40"
          />
          <Button variant="secondary" onClick={copy} loading={busy} disabled={!source}>
            <Copy className="size-4" aria-hidden="true" /> Salin struktur &amp; deskripsi
          </Button>
          <p className="min-w-56 flex-1 text-xs text-slate-500">
            Menyalin mapel dan kalimat capaian semua jurusan &amp; semester. Yang sudah ada di{' '}
            {year} tidak ditimpa.
          </p>
        </div>
      )}
      <Alert type={message.type}>{message.text}</Alert>
      {lockedBy.length > 0 && (
        <div className="flex items-start gap-2 rounded-lg bg-amber-50 p-3 text-sm text-amber-800 ring-1 ring-amber-200">
          <Lock className="mt-0.5 size-4 shrink-0" aria-hidden="true" />
          <p>
            Terkunci karena rapor {lockedBy.join(', ')} sudah Final. Untuk mengubah, buka kuncinya
            dulu di Status &amp; Validasi.
          </p>
        </div>
      )}
    </>
  )
}
