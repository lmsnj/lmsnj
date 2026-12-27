import { ArrowRight } from 'lucide-react'
import { formatDate } from '../../../utils/media'

// Riwayat perubahan nilai setelah rapor diajukan (RPT-G05): siapa, kapan, nilai lama -> baru.
// Data dari `grade_changes` di /api/rapor/report-status/ (dicatat backend, baca saja).

const score = (value) => (value === null || value === undefined ? '-' : value)

export default function GradeChangesPanel({ changes }) {
  if (!changes) return null
  const { rows, total } = changes
  return (
    <div className="rounded-xl bg-white p-4 shadow-sm ring-1 ring-slate-200">
      <h4 className="font-semibold text-slate-800">Riwayat Perubahan Nilai</h4>
      <p className="mb-3 text-xs text-slate-500">
        Setiap perubahan nilai setelah rapor pernah diajukan tercatat di sini.
      </p>
      {rows.length === 0 ? (
        <p className="text-sm text-slate-500">Belum ada perubahan nilai setelah rapor diajukan.</p>
      ) : (
        <>
          <div className="overflow-x-auto">
            <table className="w-full min-w-[640px] text-left text-sm">
              <thead className="border-b border-slate-200 text-xs text-slate-500 uppercase">
                <tr>
                  <th className="py-2 pr-3 font-medium">Waktu</th>
                  <th className="py-2 pr-3 font-medium">Siswa</th>
                  <th className="py-2 pr-3 font-medium">Mapel</th>
                  <th className="py-2 pr-3 font-medium">Nilai</th>
                  <th className="py-2 pr-3 font-medium">Alasan</th>
                  <th className="py-2 font-medium">Oleh</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {rows.map((row) => (
                  <tr key={row.id}>
                    <td className="py-2 pr-3 whitespace-nowrap text-slate-500">
                      {formatDate(row.changed_at)}
                    </td>
                    <td className="py-2 pr-3 text-slate-800">{row.student}</td>
                    <td className="py-2 pr-3 text-slate-700">{row.subject}</td>
                    <td className="py-2 pr-3 whitespace-nowrap">
                      <span className="text-slate-500 line-through">{score(row.old_score)}</span>
                      <ArrowRight
                        className="mx-1 inline h-3.5 w-3.5 text-slate-400"
                        aria-hidden="true"
                      />
                      <span className="font-semibold text-slate-800">{score(row.new_score)}</span>
                    </td>
                    <td className="py-2 pr-3 text-slate-700">
                      {row.reason_label}
                      {row.note && row.note !== row.reason_label && (
                        <span className="block text-xs text-slate-500">{row.note}</span>
                      )}
                    </td>
                    <td className="py-2 text-slate-700">{row.user || '-'}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          {total > rows.length && (
            <p className="mt-2 text-xs text-slate-500">
              Menampilkan {rows.length} perubahan terbaru dari {total}.
            </p>
          )}
        </>
      )}
    </div>
  )
}
