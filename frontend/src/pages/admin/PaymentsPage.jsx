import { FileSpreadsheet, Save } from 'lucide-react'
import { useState } from 'react'
import { Link } from 'react-router-dom'
import { classroomsApi } from '../../api/academics'
import { paymentsApi } from '../../api/payments'
import Alert from '../../components/Alert'
import Button from '../../components/Button'
import { StatCard, StatGrid } from '../../components/Dashboard'
import DataTable from '../../components/DataTable'
import EmptyState from '../../components/EmptyState'
import ImportExcelModal from '../../components/ImportExcelModal'
import PageHeader from '../../components/PageHeader'
import SelectField from '../../components/SelectField'
import Spinner from '../../components/Spinner'
import { inputClass } from '../../components/TextField'
import useFetch from '../../hooks/useFetch'
import useFormSubmit from '../../hooks/useFormSubmit'
import useSetting from '../../hooks/useSetting'
import { ALL, toOptions } from '../../utils/academic'
import { dueMonths, FULL_YEAR, periodLabel, periodName, periodOptions } from '../../utils/payments'

// Tabel satu kelas. Perubahan disimpan sekaligus dengan tombol Simpan.
function ClassPayments({ classroomId, period, onSaved }) {
  const payments = useFetch(paymentsApi.list, classroomId)
  // Hanya baris yang diubah: { [studentId]: { paid_months, note } }.
  const [changes, setChanges] = useState({})
  const rows = (payments.data?.rows ?? []).map((row) => ({ ...row, ...changes[row.student] }))
  const changed = Object.keys(changes).length
  const { submit, submitting, generalError, errors } = useFormSubmit(async () => {
    const records = rows
      .filter((row) => changes[row.student])
      .map((row) => ({ student: row.student, paid_months: row.paid_months, note: row.note }))
    const result = await paymentsApi.save(payments.data.academic_year, records)
    setChanges({})
    payments.reload()
    onSaved(result.detail)
  })
  const change = (row, field, value) =>
    setChanges({
      ...changes,
      [row.student]: { paid_months: row.paid_months, note: row.note, [field]: value },
    })

  if (payments.error) return <Alert type="error">{payments.error}</Alert>
  if (!payments.data) {
    return (
      <div className="py-10 text-center text-brand-600">
        <Spinner />
      </div>
    )
  }

  const due = dueMonths(payments.data.academic_year, period)
  const paidAtLeast = (months) => rows.filter((row) => row.paid_months >= months).length

  const columns = [
    { header: 'No', className: 'w-12', cell: (row) => rows.indexOf(row) + 1 },
    {
      header: 'Nama',
      cell: (row) => (
        <span className="font-medium whitespace-nowrap text-slate-900">{row.student_name}</span>
      ),
    },
    { header: 'NIS', cell: (row) => row.nis || '-' },
    {
      header: 'Lunas sampai',
      cell: (row) => (
        <select
          aria-label={`Lunas sampai, ${row.student_name}`}
          value={row.paid_months}
          onChange={(event) => change(row, 'paid_months', Number(event.target.value))}
          className={`${inputClass} min-w-44 ring-slate-300`}
        >
          {periodOptions(period, row.paid_months).map((option) => (
            <option key={option.value} value={option.value}>
              {option.label}
            </option>
          ))}
        </select>
      ),
    },
    {
      header: 'Keterangan',
      cell: (row) => (
        <input
          aria-label={`Keterangan, ${row.student_name}`}
          value={row.note}
          maxLength={200}
          onChange={(event) => change(row, 'note', event.target.value)}
          className={`${inputClass} min-w-48 ring-slate-300`}
        />
      ),
    },
  ]

  return (
    <>
      <StatGrid>
        <StatCard
          label="Siswa"
          value={rows.length}
          hint={`Tahun ajaran ${payments.data.academic_year}`}
        />
        <StatCard label="Lunas setahun" tone="brand" value={paidAtLeast(FULL_YEAR)} />
        {due < FULL_YEAR && (
          <StatCard
            label={`Lunas s.d. ${periodLabel(due, period)}`}
            hint="Periode berjalan"
            tone="blue"
            value={paidAtLeast(due)}
          />
        )}
        <StatCard label="Belum bayar" tone="red" value={rows.length - paidAtLeast(1)} />
      </StatGrid>
      <Alert type="error" className="mb-3">
        {generalError || errors.records}
      </Alert>
      <DataTable
        columns={columns}
        rows={rows}
        rowKey={(row) => row.student}
        emptyMessage="Belum ada siswa di kelas ini."
      />
      <div className="mt-4 flex items-center justify-end gap-3">
        {changed > 0 && (
          <span className="text-sm text-amber-700">{changed} siswa belum disimpan</span>
        )}
        <Button onClick={submit} loading={submitting} disabled={!changed}>
          <Save className="size-4" aria-hidden="true" /> Simpan
        </Button>
      </div>
    </>
  )
}

// Status pembayaran (khusus admin): sampai kapan siswa sudah lunas, menurut periode tagihan
// sekolah (pengaturan `pembayaran.periode`). Dipakai sebagai salah satu syarat kartu ujian.
export default function PaymentsPage() {
  const classrooms = useFetch(classroomsApi.list, ALL)
  const period = useSetting('pembayaran.periode')
  const [chosen, setChosen] = useState('')
  const [notice, setNotice] = useState('')
  const [importing, setImporting] = useState(false)
  const [version, setVersion] = useState(0)
  const list = classrooms.data?.results ?? []
  const classroomId = chosen || (list[0] ? String(list[0].id) : '')

  return (
    <>
      <PageHeader
        title="Status Pembayaran"
        description="Catat sampai kapan setiap siswa sudah lunas. Dipakai sebagai syarat kartu ujian."
        actions={
          <Button variant="secondary" onClick={() => setImporting(true)}>
            <FileSpreadsheet className="size-4" aria-hidden="true" /> Impor Excel
          </Button>
        }
      />
      <Alert type="success" className="mb-4">
        {notice}
      </Alert>
      <p className="mb-4 text-sm text-slate-600">
        Periode tagihan: <span className="font-semibold">per {periodName(period)}</span>.{' '}
        <Link
          to="/admin/pengaturan-pembelajaran"
          className="font-medium text-brand-700 underline underline-offset-2"
        >
          Ubah di Pengaturan Pembelajaran
        </Link>
      </p>
      {classrooms.loading && !classrooms.data ? (
        <div className="py-10 text-center text-brand-600">
          <Spinner />
        </div>
      ) : list.length === 0 ? (
        <EmptyState title="Belum ada kelas">Buat kelas di menu Ruang Kelas.</EmptyState>
      ) : (
        <>
          <SelectField
            label="Kelas"
            value={classroomId}
            onChange={(event) => setChosen(event.target.value)}
            options={toOptions(list, (c) => `${c.name} (${c.academic_year})`)}
            className="mb-4 sm:max-w-sm"
          />
          <ClassPayments
            key={`${classroomId}-${version}`}
            classroomId={classroomId}
            period={period}
            onSaved={setNotice}
          />
        </>
      )}
      {importing && (
        <ImportExcelModal
          kind="payments"
          title="Impor Status Pembayaran dari Excel"
          description="Siswa dicocokkan dengan NIS. Tahun ajaran kosong = tahun ajaran terbaru."
          templateName="Template Impor Pembayaran.xlsx"
          columns={[
            { key: 'nis', header: 'NIS' },
            { key: 'full_name', header: 'Nama' },
            { key: 'academic_year', header: 'Tahun Ajaran' },
            { key: 'paid_until', header: 'Lunas Sampai' },
          ]}
          onClose={() => setImporting(false)}
          onImported={(count) => {
            setImporting(false)
            setNotice(`Status pembayaran ${count} siswa berhasil diimpor.`)
            setVersion((v) => v + 1)
          }}
        />
      )}
    </>
  )
}
