import { useParams, useSearchParams } from 'react-router-dom'
import { pklApi } from '../../../api/rapor'
import useFetch from '../../../hooks/useFetch'
import { printVersion } from '../../../utils/rapor'
import PklDocument from './PklDocument'
import PrintShell from './PrintShell'

// Pratinjau & cetak Rapor PKL per siswa atau satu rombel (RPT-E03), di luar tata letak menu.
export default function PklPrintPage() {
  const { id } = useParams()
  const [searchParams] = useSearchParams()
  const term = searchParams.get('term') || undefined
  const versi = printVersion(searchParams.get('versi'))
  const { data, error } = useFetch(pklApi.print, { class_group: id, term, versi })
  return (
    <PrintShell
      title={`Cetak Rapor PKL ${data ? data.class_group.name : ''}`}
      data={data}
      error={error}
      versionable
      renderDocument={(student) => <PklDocument data={data} student={student} />}
    />
  )
}
