import Button from '../../../components/Button'
import Modal from '../../../components/Modal'
import { formatReportScore } from '../../../utils/rapor'

// Nilai satu siswa di semua semester + nilai akhir (rata-rata semester yang ada nilainya, RPT-F04), per kelompok mapel.
export default function GraduationDetailModal({ data, student, onClose }) {
  const semesters = Array.from({ length: data.semesters }, (_, i) => String(i + 1))
  const items = Object.fromEntries(student.transcript.subjects.map((s) => [s.subject_id, s]))
  return (
    <Modal
      open
      size="lg"
      title={`Nilai Akhir – ${student.full_name}`}
      onClose={onClose}
      footer={
        <Button variant="secondary" onClick={onClose}>
          Tutup
        </Button>
      }
    >
      <p className="mb-3 text-sm text-slate-600">
        Nilai akhir = rata-rata semester yang ada nilainya. Sel kosong = mapel tidak diajarkan atau
        belum dinilai di semester itu.
      </p>
      <div className="overflow-x-auto rounded-lg ring-1 ring-slate-200">
        <table className="min-w-full text-sm">
          <thead className="bg-slate-50 text-xs text-slate-500">
            <tr>
              <th className="px-2 py-1.5 text-left">Mata Pelajaran</th>
              {semesters.map((n) => (
                <th key={n} className="px-2 py-1.5 text-center">
                  Smt {n}
                </th>
              ))}
              <th className="px-2 py-1.5 text-center">Nilai Akhir</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {data.subjects.map((subject, index) => {
              const item = items[subject.id]
              const heading = index === 0 || data.subjects[index - 1].group_id !== subject.group_id
              return [
                heading && (
                  <tr key={`g${subject.group_id}`} className="bg-slate-50/60">
                    <td colSpan={semesters.length + 2} className="px-2 py-1 font-semibold">
                      {subject.group_name}
                    </td>
                  </tr>
                ),
                <tr key={subject.id}>
                  <td className="px-2 py-1.5">{subject.name}</td>
                  {semesters.map((n) => (
                    <td key={n} className="px-2 py-1.5 text-center">
                      {formatReportScore(item?.semesters[n])}
                    </td>
                  ))}
                  <td className="px-2 py-1.5 text-center font-semibold">
                    {item?.final_text || '-'}
                  </td>
                </tr>,
              ]
            })}
            <tr className="bg-brand-50 font-semibold">
              <td className="px-2 py-1.5" colSpan={semesters.length + 1}>
                Rata-rata
              </td>
              <td className="px-2 py-1.5 text-center">{student.transcript.average_text || '-'}</td>
            </tr>
          </tbody>
        </table>
      </div>
    </Modal>
  )
}
