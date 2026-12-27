import { Printer } from 'lucide-react'
import { bukuIndukApi } from '../../../api/rapor'
import Alert from '../../../components/Alert'
import Button from '../../../components/Button'
import Spinner from '../../../components/Spinner'
import useFetch from '../../../hooks/useFetch'
import { BukuIndukDocument } from '../print/BukuIndukDocuments'
import PaperView from './PaperView'

// Lembar Buku Induk siswa seperti hasil cetaknya (RPT-B10), untuk admin & wali kelas rombel `classGroup`.
export default function BukuIndukSheet({ classGroup, studentId }) {
  const { data, error } = useFetch(bukuIndukApi.print, {
    class_group: classGroup,
    kind: 'buku-induk',
    student: studentId,
  })
  if (error) return <Alert type="error">{error}</Alert>
  if (!data)
    return (
      <div className="py-12 text-center text-brand-600">
        <Spinner className="size-8" />
      </div>
    )
  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <p className="text-sm text-slate-500">Tampilan sama dengan lembar yang dicetak.</p>
        <Button onClick={() => window.open(`/cetak/buku-induk/${classGroup}?siswa=${studentId}`)}>
          <Printer className="size-4" aria-hidden="true" /> Cetak Buku Induk
        </Button>
      </div>
      {data.students.map((student) => (
        <PaperView key={student.id} template={data.template} label="Lembar Buku Induk">
          <BukuIndukDocument data={data} student={student} />
        </PaperView>
      ))}
    </div>
  )
}
