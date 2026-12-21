import { Gauge } from 'lucide-react'
import { VERDICTS } from '../../utils/questionBank'
import Badge from '../Badge'

/**
 * Mutu satu paket soal: reliabilitas (Cronbach alpha / KR-20) + SEM, jumlah rekomendasi per soal, dan
 * rata-rata nilai per kelas. `onView(view)` (opsional) = klik rekomendasi untuk menyaring soal.
 */
export default function PackageQuality({ detail, onView }) {
  const summary = detail.reliability
  const limits = detail.thresholds
  const tone = summary.alpha === null ? 'gray' : summary.reliable ? 'green' : 'amber'
  return (
    <section className="mb-4 grid gap-4 rounded-xl bg-white p-4 shadow-sm ring-1 ring-slate-200 md:grid-cols-3 print:mb-3 print:grid-cols-3 print:p-0 print:shadow-none print:ring-0">
      <div>
        <h2 className="flex items-center gap-2 text-sm font-semibold text-slate-900">
          <Gauge className="size-4 text-brand-600" aria-hidden="true" /> Reliabilitas paket
        </h2>
        {summary.alpha === null ? (
          <p className="mt-1 text-xs text-slate-500">
            Belum bisa dihitung: perlu minimal 10 siswa yang semua jawabannya sudah dinilai (esai
            ikut dinilai).
          </p>
        ) : (
          <>
            <p className="mt-1 flex items-center gap-2">
              <span className="text-2xl font-bold text-slate-900">{summary.alpha}</span>
              <Badge color={tone}>{summary.reliability_level}</Badge>
            </p>
            <p className="mt-1 text-xs text-slate-500">
              Cronbach alpha / KR-20 dari {summary.complete} siswa; baik jika ≥{' '}
              {(limits.reliability / 100).toFixed(2)}. Nilai siswa bisa meleset ± {summary.sem} poin
              (SEM).
            </p>
          </>
        )}
      </div>
      <div>
        <h2 className="text-sm font-semibold text-slate-900">Rekomendasi soal</h2>
        <ul className="mt-2 space-y-1 text-sm">
          {Object.entries(VERDICTS).map(([key, verdict]) => {
            const count = summary.verdicts[key]
            const view = key === 'keep' ? null : key === 'replace' ? 'replace' : 'review'
            const content = (
              <>
                <Badge color={verdict.color}>{verdict.label}</Badge>
                <span className="font-semibold">{count} soal</span>
              </>
            )
            return (
              <li key={key}>
                {onView && view && count > 0 ? (
                  <button
                    type="button"
                    onClick={() => onView(view)}
                    className="flex items-center gap-2 rounded hover:underline print:no-underline"
                  >
                    {content}
                  </button>
                ) : (
                  <span className="flex items-center gap-2">{content}</span>
                )}
              </li>
            )
          })}
        </ul>
      </div>
      <div>
        <h2 className="text-sm font-semibold text-slate-900">Rata-rata nilai per kelas</h2>
        {summary.by_class.length ? (
          <ul className="mt-2 space-y-1 text-sm">
            {summary.by_class.map((c) => (
              <li key={c.classroom} className="flex justify-between gap-2">
                <span>
                  {c.classroom} <span className="text-xs text-slate-500">({c.n} siswa)</span>
                </span>
                <span className="font-semibold tabular-nums">{c.average ?? '-'}</span>
              </li>
            ))}
          </ul>
        ) : (
          <p className="mt-1 text-xs text-slate-500">Belum ada siswa yang mengerjakan.</p>
        )}
      </div>
    </section>
  )
}
