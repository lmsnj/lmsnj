import {
  CheckCheck,
  CircleCheck,
  CircleX,
  FileSpreadsheet,
  KeyRound,
  Printer,
  Save,
} from 'lucide-react'
import { useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { examsApi } from '../api/exams'
import Alert from '../components/Alert'
import Badge from '../components/Badge'
import Button from '../components/Button'
import ClassHero from '../components/ClassHero'
import { StatCard, StatGrid } from '../components/Dashboard'
import DataTable from '../components/DataTable'
import EmptyState from '../components/EmptyState'
import ImportExcelModal from '../components/ImportExcelModal'
import SelectField from '../components/SelectField'
import Spinner from '../components/Spinner'
import { inputClass } from '../components/TextField'
import useAuth from '../hooks/useAuth'
import useSetting from '../hooks/useSetting'
import useFetch from '../hooks/useFetch'
import useFormSubmit from '../hooks/useFormSubmit'
import { toOptions } from '../utils/academic'
import { isAdminRole } from '../utils/constants'
import { getErrorMessage } from '../utils/errors'
import ExamRequirementsPanel from './admin/ExamRequirementsPanel'
import {
  changesToRecords,
  checkerLabel,
  countEligibility,
  eligibilityStatus,
  formatCheckValue,
  formatDateRange,
  gradesLabel,
  mergeRequirementCheck,
  requirementLabel,
  requirementSummary,
} from '../utils/exams'

const LoadingBlock = () => (
  <div className="py-10 text-center text-brand-600">
    <Spinner />
  </div>
)

// Nilai satu syarat: ikon centang/silang + angka, merah jika belum memenuhi.
function CheckCell({ check }) {
  const paymentPeriod = useSetting('pembayaran.periode')
  const Icon = check.passed ? CircleCheck : CircleX
  return (
    <span
      className={`inline-flex items-center gap-1.5 whitespace-nowrap ${
        check.passed ? 'text-ok-700' : 'font-semibold text-red-600'
      }`}
    >
      <Icon className="size-4 shrink-0" aria-hidden="true" />
      {formatCheckValue(check, paymentPeriod)}
      <span className="sr-only">{check.passed ? '(memenuhi)' : '(belum memenuhi)'}</span>
    </span>
  )
}

// Isian satu syarat tambahan: dapat diubah jika pengguna ini pemeriksanya, selain itu hanya dibaca.
function RequirementCell({ check, requirement, editable, studentName, onChange }) {
  if (!editable) return <CheckCell check={check} />
  const name = `${requirement.label}, ${studentName}`
  if (check.kind === 'number') {
    return (
      <div className="flex min-w-36 flex-col gap-1">
        <span className="flex items-center gap-1">
          <input
            type="number"
            min="0"
            step="any"
            aria-label={name}
            value={check.value ?? ''}
            disabled={check.not_applicable}
            onChange={(e) => onChange({ value: e.target.value })}
            className={`${inputClass} w-24 ${check.passed ? 'ring-slate-300' : 'ring-red-300'}`}
          />
          <span className="text-sm text-slate-500">{check.unit}</span>
        </span>
        {requirement.allow_not_applicable && (
          <label className="inline-flex items-center gap-1.5 text-xs text-slate-600">
            <input
              type="checkbox"
              checked={check.not_applicable}
              onChange={(e) => onChange({ not_applicable: e.target.checked })}
              className="size-3.5 rounded text-brand-600"
            />
            Tidak berlaku
          </label>
        )}
      </div>
    )
  }
  if (requirement.allow_not_applicable) {
    const value = check.not_applicable ? 'na' : check.value ? 'yes' : 'no'
    return (
      <select
        aria-label={name}
        value={value}
        onChange={(e) =>
          onChange({ checked: e.target.value === 'yes', not_applicable: e.target.value === 'na' })
        }
        className={`${inputClass} w-36 ${check.passed ? 'ring-slate-300' : 'ring-red-300'}`}
      >
        <option value="no">Belum</option>
        <option value="yes">Sudah</option>
        <option value="na">Tidak berlaku</option>
      </select>
    )
  }
  return (
    <label className="inline-flex items-center gap-2 whitespace-nowrap">
      <input
        type="checkbox"
        aria-label={name}
        checked={Boolean(check.value)}
        onChange={(e) => onChange({ checked: e.target.checked })}
        className="size-4 rounded text-brand-600"
      />
      <span className={check.passed ? 'text-slate-700' : 'font-semibold text-red-600'}>
        {check.value ? 'Sudah' : 'Belum'}
      </span>
    </label>
  )
}

// Tabel kelayakan satu kelas. Perubahan (centang wali, pengecualian, ruang) disimpan sekaligus.
function ClassEligibility({ event, classroomId, isAdmin, onSaved }) {
  const params = { id: event.id, classroom: classroomId }
  const result = useFetch(examsApi.eligibility, params)
  // Hanya baris yang diubah: { [studentId]: { field: value, requirements: { [id]: isian } } }.
  const [changes, setChanges] = useState({})
  const rows = (result.data?.rows ?? []).map((row) => {
    const change = changes[row.student]
    if (!change) return row
    const { requirements, ...fields } = change
    const checks = row.checks.map((check) =>
      check.requirement ? mergeRequirementCheck(check, requirements?.[check.requirement]) : check,
    )
    return { ...row, ...fields, checks }
  })
  const changed = Object.keys(changes).length
  const requirementsById = Object.fromEntries((event.requirements ?? []).map((r) => [r.id, r]))
  const editable = new Set(result.data?.editable_requirements ?? [])
  const canHomeroom = Boolean(result.data?.can_homeroom)

  const { submit, submitting, generalError, errors } = useFormSubmit(async () => {
    const records = changesToRecords(changes)
    await examsApi.saveEligibility(event.id, classroomId, records)
    setChanges({})
    result.reload()
    onSaved(`Perubahan ${records.length} siswa disimpan.`)
  })
  const change = (row, field, value) =>
    setChanges({ ...changes, [row.student]: { ...changes[row.student], [field]: value } })
  // Ubah isian syarat tambahan beberapa siswa sekaligus (satu siswa atau "centang semua").
  const changeRequirement = (students, requirementId, patch) => {
    const next = { ...changes }
    for (const student of students) {
      const current = next[student] ?? {}
      const entries = current.requirements ?? {}
      next[student] = {
        ...current,
        requirements: { ...entries, [requirementId]: { ...entries[requirementId], ...patch } },
      }
    }
    setChanges(next)
  }
  const [resetting, setResetting] = useState(null)
  const resetToken = async (row) => {
    const question = `Buat token baru untuk ${row.student_name}? Kartu lama tidak berlaku lagi dan harus dicetak ulang.`
    if (!window.confirm(question)) return
    setResetting(row.student)
    try {
      const res = await examsApi.resetToken(event.id, classroomId, row.student)
      onSaved(res.detail)
      result.reload()
    } catch (err) {
      window.alert(getErrorMessage(err))
    } finally {
      setResetting(null)
    }
  }

  if (result.error) return <Alert type="error">{result.error}</Alert>
  if (!result.data) return <LoadingBlock />

  const counts = countEligibility(result.data.rows)
  // Tombol "Centang semua" untuk syarat centang yang boleh diisi pengguna ini.
  const bulkRequirements = (event.requirements ?? []).filter(
    (r) => r.kind === 'check' && editable.has(r.id),
  )
  // Kolom syarat diambil dari baris pertama (semua siswa punya syarat yang sama).
  const checkColumns = (result.data.rows[0]?.checks ?? []).filter((c) => c.key !== 'homeroom')
  const columns = [
    { header: 'No', className: 'w-12', cell: (row) => rows.indexOf(row) + 1 },
    {
      header: 'Siswa',
      cell: (row) => (
        <div className="min-w-40">
          <p className="font-medium text-slate-900">{row.student_name}</p>
          <p className="text-xs text-slate-500">
            NIS {row.nis || '-'} • No. {row.exam_number}
          </p>
        </div>
      ),
    },
    ...checkColumns.map((column) => {
      const requirement = requirementsById[column.requirement]
      if (!requirement) {
        return {
          header: `${column.label} ≥ ${column.minimum}`,
          cell: (row) => <CheckCell check={row.checks.find((c) => c.key === column.key)} />,
        }
      }
      return {
        header: requirementLabel(requirement),
        cell: (row) => (
          <RequirementCell
            check={row.checks.find((c) => c.key === column.key)}
            requirement={requirement}
            editable={editable.has(requirement.id)}
            studentName={row.student_name}
            onChange={(patch) => changeRequirement([row.student], requirement.id, patch)}
          />
        ),
      }
    }),
  ]
  if (event.require_homeroom_check) {
    columns.push({
      header: 'Persetujuan wali',
      cell: (row) => (
        <label className="inline-flex items-center gap-2 whitespace-nowrap">
          <input
            type="checkbox"
            checked={row.homeroom_checked}
            disabled={!canHomeroom}
            onChange={(e) => change(row, 'homeroom_checked', e.target.checked)}
            className="size-4 rounded text-brand-600"
          />
          {row.homeroom_checked ? 'Disetujui' : 'Belum'}
        </label>
      ),
    })
  }
  if (isAdmin) {
    columns.push(
      {
        header: 'Pengecualian',
        cell: (row) => (
          <div className="min-w-52 space-y-1.5">
            <label className="inline-flex items-center gap-2 whitespace-nowrap">
              <input
                type="checkbox"
                checked={row.exempted}
                onChange={(e) => change(row, 'exempted', e.target.checked)}
                className="size-4 rounded text-brand-600"
              />
              Boleh ikut ujian
            </label>
            {row.exempted && (
              <input
                aria-label={`Alasan pengecualian, ${row.student_name}`}
                value={row.exemption_reason}
                maxLength={200}
                placeholder="Alasan (wajib)"
                onChange={(e) => change(row, 'exemption_reason', e.target.value)}
                className={`${inputClass} ring-slate-300`}
              />
            )}
          </div>
        ),
      },
      {
        header: 'Ruang',
        cell: (row) => (
          <input
            aria-label={`Ruang ujian, ${row.student_name}`}
            value={row.room}
            maxLength={50}
            placeholder="-"
            onChange={(e) => change(row, 'room', e.target.value)}
            className={`${inputClass} w-24 ring-slate-300`}
          />
        ),
      },
    )
  } else if (rows.some((row) => row.exempted)) {
    columns.push({
      header: 'Pengecualian',
      cell: (row) => (row.exempted ? row.exemption_reason : '-'),
    })
  }
  columns.push({
    header: 'Token kartu',
    cell: (row) =>
      row.token ? (
        <div className="flex items-center gap-1 whitespace-nowrap">
          <span className="font-mono font-semibold tracking-widest text-slate-900">
            {row.token}
          </span>
          {isAdmin && (
            <Button
              variant="ghost"
              size="sm"
              loading={resetting === row.student}
              onClick={() => resetToken(row)}
              title="Buat token baru (kartu hilang)"
            >
              <KeyRound className="size-4" aria-hidden="true" />
              <span className="sr-only">Ganti token {row.student_name}</span>
            </Button>
          )}
        </div>
      ) : (
        <span className="text-xs text-slate-400">Dibuat saat kartu dicetak</span>
      ),
  })
  columns.push({
    header: 'Status',
    cell: (row) => {
      const status = eligibilityStatus(row)
      return <Badge color={status.color}>{status.label}</Badge>
    },
  })

  return (
    <>
      <StatGrid>
        <StatCard label="Siswa" value={counts.total} hint={result.data.classroom_name} />
        <StatCard label="Memenuhi syarat" tone="green" value={counts.met} />
        <StatCard label="Dikecualikan" tone="blue" value={counts.exempted} />
        <StatCard label="Belum memenuhi" tone="red" value={counts.notEligible} />
      </StatGrid>
      <div className="mb-3 flex flex-wrap items-center justify-between gap-3">
        <p className="text-sm text-slate-600">
          Kartu dicetak untuk {counts.met + counts.exempted} siswa yang memenuhi syarat atau
          dikecualikan.
        </p>
        <Link
          to={`/cetak/kartu-ujian/${event.id}?kelas=${classroomId}`}
          className={`inline-flex items-center gap-2 rounded-lg bg-brand-600 px-4 py-2 text-sm font-medium text-white hover:bg-brand-700 ${
            changed ? 'pointer-events-none opacity-60' : ''
          }`}
          aria-disabled={changed > 0}
        >
          <Printer className="size-4" aria-hidden="true" /> Cetak Kartu
        </Link>
      </div>
      {bulkRequirements.length > 0 && (
        <div className="mb-3 flex flex-wrap items-center gap-2">
          <span className="text-sm text-slate-600">Isi cepat:</span>
          {bulkRequirements.map((requirement) => (
            <Button
              key={requirement.id}
              variant="secondary"
              size="sm"
              onClick={() =>
                changeRequirement(
                  rows
                    .filter((row) => {
                      const check = row.checks.find((c) => c.requirement === requirement.id)
                      return check && !check.not_applicable && !check.value
                    })
                    .map((row) => row.student),
                  requirement.id,
                  { checked: true, not_applicable: false },
                )
              }
            >
              <CheckCheck className="size-4" aria-hidden="true" /> Centang semua:{' '}
              {requirement.label}
            </Button>
          ))}
        </div>
      )}
      <Alert type="error" className="mb-3">
        {generalError || errors.records}
      </Alert>
      <DataTable
        columns={columns}
        rows={rows}
        loading={result.loading}
        rowKey={(row) => row.student}
        emptyMessage="Belum ada siswa di kelas ini."
      />
      {(isAdmin || (event.require_homeroom_check && canHomeroom) || editable.size > 0) && (
        <div className="mt-4 flex items-center justify-end gap-3">
          {changed > 0 && (
            <span className="text-sm text-amber-700">
              {changed} siswa belum disimpan (simpan dulu sebelum mencetak)
            </span>
          )}
          <Button onClick={submit} loading={submitting} disabled={!changed}>
            <Save className="size-4" aria-hidden="true" /> Simpan
          </Button>
        </div>
      )}
    </>
  )
}

// Detail acara ujian: syarat, pilihan kelas, tabel kelayakan, dan tombol cetak kartu.
export default function ExamEventPage() {
  const paymentPeriod = useSetting('pembayaran.periode')
  const { id } = useParams()
  const { user } = useAuth()
  const isAdmin = isAdminRole(user.role)
  const base = isAdmin ? '/admin/ujian' : '/guru/ujian'
  const event = useFetch(examsApi.get, id)
  const classrooms = useFetch(examsApi.classrooms, id)
  const [chosen, setChosen] = useState('')
  const [notice, setNotice] = useState('')
  // Naik setiap syarat tambahan diubah admin, agar tabel kelas dimuat ulang dengan kolom baru.
  const [version, setVersion] = useState(0)
  const [importing, setImporting] = useState(false)
  const list = classrooms.data ?? []
  const classroomId = chosen || (list[0] ? String(list[0].id) : '')

  if (event.error) return <Alert type="error">{event.error}</Alert>
  if (!event.data) return <LoadingBlock />

  // Syarat tambahan ditampilkan terpisah (beserta pemeriksanya) di bawah lencana.
  const requirements = requirementSummary({ ...event.data, requirements: [] }, paymentPeriod)
  return (
    <>
      <ClassHero
        back={{ to: base, label: isAdmin ? 'Ujian & Kartu Ujian' : 'Syarat & Kartu Ujian' }}
        title={event.data.name}
        info={[
          formatDateRange(event.data.exam_start, event.data.exam_end),
          `Tahun ajaran ${event.data.academic_year}`,
          gradesLabel(event.data.grades),
        ]}
      />
      <section className="mb-6 rounded-xl bg-white p-4 shadow-sm ring-1 ring-slate-200">
        <h2 className="text-sm font-semibold text-slate-900">Syarat kartu ujian</h2>
        {requirements.length ? (
          <ul className="mt-2 flex flex-wrap gap-2">
            {requirements.map((item) => (
              <li key={item}>
                <Badge color="green">{item}</Badge>
              </li>
            ))}
          </ul>
        ) : (
          !event.data.requirements?.length && (
            <p className="mt-1 text-sm text-slate-500">Tanpa syarat: semua siswa mendapat kartu.</p>
          )
        )}
        {event.data.requirements?.length > 0 && (
          <ul className="mt-3 space-y-1 text-xs text-slate-600">
            {event.data.requirements.map((requirement) => (
              <li key={requirement.id}>
                <span className="font-medium text-slate-800">{requirementLabel(requirement)}</span>{' '}
                — diisi {checkerLabel(requirement)}
                {requirement.mine && <Badge color="amber">Tugas Anda</Badge>}
              </li>
            ))}
          </ul>
        )}
        <p className="mt-2 text-xs text-slate-500">
          Data yang belum ada (presensi belum diisi, belum ada tugas atau nilai) dianggap memenuhi.
          Syarat tambahan yang belum diisi petugas dianggap belum memenuhi.
          {isAdmin && ' Pengecualian hanya dapat diberikan admin, dengan alasan.'}
        </p>
      </section>
      {isAdmin && (
        <ExamRequirementsPanel
          eventId={event.data.id}
          onChanged={(message) => {
            setNotice(message)
            event.reload()
            setVersion((v) => v + 1)
          }}
        />
      )}

      <Alert type="success" className="mb-4">
        {notice}
      </Alert>
      <Alert type="error" className="mb-4">
        {classrooms.error}
      </Alert>
      {classrooms.loading && !classrooms.data ? (
        <LoadingBlock />
      ) : list.length === 0 ? (
        <EmptyState title={isAdmin ? 'Tidak ada kelas yang ikut' : 'Tidak ada kelas untuk Anda'}>
          {isAdmin
            ? `Belum ada kelas di tahun ajaran ${event.data.academic_year} untuk tingkat ini.`
            : 'Acara ini tidak mencakup kelas yang Anda walikan, dan Anda bukan petugas syarat tambahannya.'}
        </EmptyState>
      ) : (
        <>
          <div className="mb-4 flex flex-wrap items-center justify-between gap-3 rounded-xl bg-brand-50 p-3 ring-1 ring-brand-100">
            <p className="text-sm text-slate-700">
              Banyak siswa? Unduh template Excel berisi siswa & syarat yang menjadi tugas Anda, isi,
              lalu unggah kembali.
            </p>
            <Button variant="secondary" size="sm" onClick={() => setImporting(true)}>
              <FileSpreadsheet className="size-4" aria-hidden="true" /> Isi Syarat lewat Excel
            </Button>
          </div>
          {list.length > 1 && (
            <SelectField
              label="Kelas"
              value={classroomId}
              onChange={(e) => {
                setChosen(e.target.value)
                setNotice('')
              }}
              options={toOptions(list, (c) => `${c.name} (${c.student_count} siswa)`)}
              className="mb-4 sm:max-w-sm"
            />
          )}
          <ClassEligibility
            key={`${classroomId}-${version}`}
            event={event.data}
            classroomId={classroomId}
            isAdmin={isAdmin}
            onSaved={setNotice}
          />
        </>
      )}
      {importing && (
        <ImportExcelModal
          kind={`exam-events/${event.data.id}`}
          title="Isi Kelengkapan Syarat lewat Excel"
          description="Template berisi siswa di kelas yang boleh Anda buka dan hanya kolom syarat yang menjadi tugas Anda, sudah terisi data saat ini. Ubah seperlunya (Sudah / Belum / Tidak berlaku, atau angka), sel kosong = tidak diubah, lalu unggah. Yang ditampilkan hanya baris yang berubah."
          templateName={`Syarat Kartu Ujian - ${event.data.name}.xlsx`}
          columns={[
            { key: 'classroom', header: 'Kelas' },
            { key: 'nis', header: 'NIS' },
            { key: 'full_name', header: 'Nama' },
            { key: 'changes', header: 'Perubahan' },
          ]}
          onClose={() => setImporting(false)}
          onImported={(count) => {
            setImporting(false)
            setNotice(`Isian syarat ${count} siswa disimpan dari Excel.`)
            setVersion((v) => v + 1)
          }}
        />
      )}
    </>
  )
}
