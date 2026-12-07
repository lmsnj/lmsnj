import { ChevronRight, ShieldCheck } from 'lucide-react'
import { Link, useParams } from 'react-router-dom'
import { assessmentsApi } from '../api/assessments'
import Alert from '../components/Alert'
import Badge from '../components/Badge'
import EmptyState from '../components/EmptyState'
import PageHeader from '../components/PageHeader'
import Spinner from '../components/Spinner'
import useFetch from '../hooks/useFetch'
import { formatDate } from '../utils/media'
import ProctorTab from './guru/ProctorTab'

function ProctoringList({ base }) {
  const list = useFetch(assessmentsApi.proctoring)
  const rows = list.data ?? []

  return (
    <>
      <PageHeader
        title="Pengawasan Ujian"
        description="Asesmen yang bisa Anda awasi: tenggat 3 hari terakhir dan yang akan datang. Pilih untuk membuka panel pengawas."
      />
      <Alert type="error">{list.error}</Alert>
      {list.loading ? (
        <div className="py-10 text-center text-brand-600">
          <Spinner />
        </div>
      ) : rows.length ? (
        <ul className="grid grid-cols-1 gap-3 md:grid-cols-2">
          {rows.map((row) => (
            <li key={row.id}>
              <Link
                to={`${base}/${row.id}`}
                className="flex items-center gap-3 rounded-xl bg-white p-4 shadow-sm ring-1 ring-slate-200 hover:ring-brand-300"
              >
                <span className="flex size-11 shrink-0 items-center justify-center rounded-lg bg-brand-50 text-brand-700">
                  <ShieldCheck className="size-6" aria-hidden="true" />
                </span>
                <span className="min-w-0 flex-1">
                  <span className="block truncate font-semibold text-slate-900">{row.title}</span>
                  <span className="block text-sm text-slate-600">
                    {row.subject_name} · {row.classroom_name}
                  </span>
                  <span className="block text-xs text-slate-500">
                    Tenggat {formatDate(row.due_at)}
                    {row.duration_minutes ? ` · ${row.duration_minutes} menit` : ''} · {row.started}
                    /{row.student_count} mulai · {row.submitted} selesai
                  </span>
                  <span className="mt-1 flex flex-wrap gap-1">
                    {row.is_proctor && <Badge color="blue">Anda pengawas</Badge>}
                    {row.lock_device && <Badge color="gray">Kunci satu perangkat</Badge>}
                  </span>
                </span>
                <ChevronRight className="size-5 shrink-0 text-slate-400" aria-hidden="true" />
              </Link>
            </li>
          ))}
        </ul>
      ) : (
        <EmptyState title="Belum ada asesmen yang bisa Anda awasi">
          <p className="mt-1 text-sm text-slate-500">
            Guru mapel menunjuk pengawas lewat form asesmen (bagian Pengawasan ujian). Hanya asesmen
            yang sudah terbit yang tampil di sini.
          </p>
        </EmptyState>
      )}
    </>
  )
}

/**
 * Menu Pengawasan Ujian (guru & admin): daftar asesmen yang boleh diawasi, lalu panel pengawas satu
 * asesmen. Guru pengawas yang bukan guru mapel hanya punya akses ke panel ini (lihat proctoring.py).
 * `base` = alamat menu, mis. "/guru/pengawasan".
 */
export default function ProctoringPage({ base }) {
  const { id } = useParams()
  if (!id) return <ProctoringList base={base} />
  return (
    <>
      <Link to={base} className="mb-2 inline-block text-sm text-brand-700 hover:underline">
        ← Pengawasan Ujian
      </Link>
      <ProctorTab key={id} assessment={{ id: Number(id) }} withHeader />
    </>
  )
}
