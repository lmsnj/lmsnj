import { useParams, useSearchParams } from 'react-router-dom'
import { reportPrintApi } from '../../../api/rapor'
import useFetch from '../../../hooks/useFetch'
import { printVersion, reportFooterText } from '../../../utils/rapor'
import PrintShell from './PrintShell'
import ReportDocument from './ReportDocument'

// Pratinjau & cetak Rapor Semester per siswa atau satu rombel (RPT-G02/G03), di luar tata letak menu.
// Kertas & margin dari template cetak. Rapor yang belum Final tetap bisa dipratinjau tetapi bertanda DRAF.
export default function ReportPrintPage() {
  const { id } = useParams()
  const [searchParams] = useSearchParams()
  const term = searchParams.get('term') || undefined
  const versi = printVersion(searchParams.get('versi'))
  // Satu siswa = hanya data siswa itu yang diminta, agar kode verifikasi teman sekelasnya tidak ikut terbit.
  const student = searchParams.get('siswa') || undefined
  const { data, error, loading } = useFetch(reportPrintApi.get, {
    class_group: id,
    term,
    versi,
    student,
  })
  return (
    <PrintShell
      title={`Cetak Rapor ${data ? `${data.class_group.name} · Semester ${data.semester_number}` : ''}`}
      data={data}
      error={error}
      loading={loading}
      versionable
      footerText={(student) => reportFooterText(data, student)}
      renderDocument={(student) => <ReportDocument data={data} student={student} />}
    />
  )
}
