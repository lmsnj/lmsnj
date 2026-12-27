import { ExternalLink, ShieldOff } from 'lucide-react'
import { useState } from 'react'
import { documentsApi } from '../../../api/rapor'
import Alert from '../../../components/Alert'
import Badge from '../../../components/Badge'
import Button from '../../../components/Button'
import DataTable from '../../../components/DataTable'
import Pagination from '../../../components/Pagination'
import SelectField from '../../../components/SelectField'
import TextField from '../../../components/TextField'
import useDebounce from '../../../hooks/useDebounce'
import useFetch from '../../../hooks/useFetch'
import { formatDate } from '../../../utils/media'
import NoteModal from '../NoteModal'

// Dokumen terbit (Tahap 4 langkah 4b: RPT-G04, H10..H12): setiap dokumen resmi yang dicetak otomatis mendapat
// kode verifikasi. Daftar = pimpinan & pengelola rapor; Cabut = admin / Waka Kurikulum.

const KINDS = [
  { value: '', label: 'Semua jenis' },
  { value: 'rapor', label: 'Rapor Semester' },
  { value: 'rapor-pkl', label: 'Rapor PKL' },
  { value: 'hasil-belajar', label: 'Hasil Belajar' },
  { value: 'transkrip-nilai', label: 'Transkrip Nilai' },
  { value: 'skl', label: 'Surat Keterangan Lulus' },
]
const VALIDITY = [
  { value: '1', label: 'Berlaku' },
  { value: '0', label: 'Tidak berlaku' },
  { value: '', label: 'Semua status' },
]

export default function DocumentsTab({ access }) {
  const [filters, setFilters] = useState({ q: '', kind: '', valid: '1' })
  const [page, setPage] = useState(1)
  const q = useDebounce(filters.q)
  const list = useFetch(documentsApi.list, { ...filters, q, page })
  const [revoking, setRevoking] = useState(null)
  const [notice, setNotice] = useState('')

  const setFilter = (name, value) => {
    setFilters({ ...filters, [name]: value })
    setPage(1)
  }

  const columns = [
    {
      header: 'Dokumen',
      cell: (row) => (
        <div>
          <div className="font-medium text-slate-900">{row.kind_label}</div>
          <div className="text-xs text-slate-500">
            {[row.number, row.class_name, row.period].filter(Boolean).join(' · ')}
          </div>
        </div>
      ),
    },
    { header: 'Siswa', cell: (row) => row.student_name },
    {
      header: 'Kode',
      cell: (row) => (
        <a
          href={`/verifikasi/${row.code.replace(/-/g, '')}`}
          target="_blank"
          rel="noreferrer"
          className="inline-flex items-center gap-1 font-mono text-xs whitespace-nowrap text-brand-700 hover:underline"
        >
          {row.code} <ExternalLink className="size-3" aria-hidden="true" />
        </a>
      ),
    },
    {
      header: 'Terbit',
      cell: (row) => (
        <div className="text-xs whitespace-nowrap text-slate-600">
          {formatDate(row.issued_at)}
          {row.issued_by_name && <div className="text-slate-400">{row.issued_by_name}</div>}
        </div>
      ),
    },
    {
      header: 'Status',
      cell: (row) =>
        row.valid ? (
          <Badge color="green">Berlaku</Badge>
        ) : (
          <div className="max-w-56 space-y-0.5">
            <Badge color="red">Tidak berlaku</Badge>
            <p className="text-xs text-slate-500">{row.revoked_reason}</p>
          </div>
        ),
    },
    ...(access.curriculum
      ? [
          {
            header: '',
            cell: (row) =>
              row.valid && (
                <Button variant="secondary" size="sm" onClick={() => setRevoking(row)}>
                  <ShieldOff className="size-4" aria-hidden="true" /> Cabut
                </Button>
              ),
          },
        ]
      : []),
  ]

  return (
    <section className="space-y-4">
      <div className="rounded-xl bg-white p-4 text-sm text-slate-600 shadow-sm ring-1 ring-slate-200">
        Setiap rapor Final, Rapor PKL Final, Hasil Belajar, Transkrip Nilai, dan SKL yang dicetak
        mendapat QR dan kode verifikasi. Cetak ulang dengan isi sama memakai kode yang sama. Jika
        isi berubah, kode lama otomatis tidak berlaku. Dokumen yang dicabut tampil &quot;Tidak
        berlaku&quot; saat QR-nya dipindai.
      </div>
      <div className="flex flex-wrap items-end gap-3 rounded-xl bg-white p-4 shadow-sm ring-1 ring-slate-200">
        <TextField
          label="Cari"
          placeholder="Nama siswa, nomor, atau kode"
          value={filters.q}
          onChange={(e) => setFilter('q', e.target.value)}
          className="min-w-56 flex-1"
        />
        <SelectField
          label="Jenis"
          value={filters.kind}
          onChange={(e) => setFilter('kind', e.target.value)}
          options={KINDS}
        />
        <SelectField
          label="Status"
          value={filters.valid}
          onChange={(e) => setFilter('valid', e.target.value)}
          options={VALIDITY}
        />
      </div>
      <Alert type="success">{notice}</Alert>
      <Alert type="error">{list.error}</Alert>
      <div className="rounded-xl bg-white p-2 shadow-sm ring-1 ring-slate-200 sm:p-4">
        <div className="overflow-x-auto">
          <DataTable
            columns={columns}
            rows={list.data?.results}
            loading={list.loading}
            emptyMessage="Belum ada dokumen terbit. Kode dibuat otomatis saat dokumen resmi dicetak."
          />
        </div>
        <div className="mt-3">
          <Pagination page={page} count={list.data?.count ?? 0} onChange={setPage} />
        </div>
      </div>
      {revoking && (
        <NoteModal
          title={`Cabut ${revoking.kind_label} ${revoking.student_name}`}
          label="Alasan pencabutan (tampil di halaman verifikasi)"
          confirmText="Cabut dokumen"
          onClose={() => setRevoking(null)}
          onSubmit={async (reason) => {
            await documentsApi.revoke(revoking.id, reason)
            setRevoking(null)
            setNotice(`Dokumen ${revoking.code} dicabut. Cetak berikutnya mendapat kode baru.`)
            list.reload()
          }}
        />
      )}
    </section>
  )
}
