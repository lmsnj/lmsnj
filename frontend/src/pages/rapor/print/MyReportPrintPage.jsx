import { useSearchParams } from 'react-router-dom'
import { myReportsApi } from '../../../api/rapor'
import useFetch from '../../../hooks/useFetch'
import { reportFooterText } from '../../../utils/rapor'
import PrintShell from './PrintShell'
import ReportDocument from './ReportDocument'

// Rapor milik siswa yang login (RPT-G04): tampilan sama dengan cetakan sekolah, hanya dirinya sendiri.
export default function MyReportPrintPage() {
  const [searchParams] = useSearchParams()
  const { data, error } = useFetch(myReportsApi.print, {
    class_group: searchParams.get('rombel'),
    term: searchParams.get('semester'),
  })
  return (
    <PrintShell
      title={`Rapor Semester ${data?.semester_number ?? ''}`}
      data={data}
      error={error}
      hideSelector
      footerText={(student) => reportFooterText(data, student)}
      renderDocument={(student) => <ReportDocument data={data} student={student} />}
    />
  )
}
