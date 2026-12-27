import {
  ArrowDownRight,
  ArrowUpRight,
  Award,
  LineChart as LineIcon,
  Minus,
  Sigma,
  Trophy,
} from 'lucide-react'
import { useState } from 'react'
import ChartCard from '../../../components/charts/ChartCard'
import LineChart from '../../../components/charts/LineChart'
import SelectField from '../../../components/SelectField'
import { changeText, formatScore, semesterLabel, trendTable } from '../../../utils/trend'

// Isi grafik perkembangan nilai satu siswa (RPT-L01..L03), dipakai modal Buku Induk (staf) dan Rapor Saya (siswa).
// `data` = respons /api/rapor/students/{id}/trend/ atau /api/rapor/my-reports/trend/.

function Change({ value }) {
  const text = changeText(value)
  if (text === null) return <span className="text-slate-400">–</span>
  const Icon = value > 0 ? ArrowUpRight : value < 0 ? ArrowDownRight : Minus
  const tone = value > 0 ? 'text-brand-700' : value < 0 ? 'text-red-600' : 'text-slate-500'
  return (
    <span className={`inline-flex items-center gap-0.5 font-medium tabular-nums ${tone}`}>
      <Icon className="size-3.5" aria-hidden="true" />
      {text}
    </span>
  )
}

function Tile({ icon: Icon, title, children, detail }) {
  return (
    <div className="flex items-start gap-3 rounded-xl bg-white p-3 ring-1 ring-slate-200">
      <span className="flex size-9 shrink-0 items-center justify-center rounded-lg bg-brand-50 text-brand-700">
        <Icon className="size-5" aria-hidden="true" />
      </span>
      <div className="min-w-0">
        <p className="text-xs text-slate-500">{title}</p>
        <div className="truncate text-lg font-bold text-slate-900">{children}</div>
        {detail && <p className="truncate text-xs text-slate-500">{detail}</p>}
      </div>
    </div>
  )
}

export default function TrendView({ data }) {
  const [subjectId, setSubjectId] = useState('')
  const subject = data.subjects.find((s) => String(s.id) === subjectId) ?? null
  const last = data.semesters.at(-1)
  const labels = data.semesters.map(semesterLabel)
  const series = [{ key: 'avg', label: 'Rata-rata', values: data.semesters.map((s) => s.average) }]
  if (subject) series.push({ key: 'subject', label: subject.name, values: subject.scores })

  if (!data.semesters.length)
    return (
      <p className="rounded-lg bg-slate-50 px-4 py-10 text-center text-sm text-slate-500">
        Belum ada nilai rapor untuk ditampilkan.
      </p>
    )

  return (
    <div className="space-y-4">
      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
        <Tile
          icon={Sigma}
          title="Rata-rata keseluruhan"
          detail={`${data.semesters.length} semester`}
        >
          {formatScore(data.summary.overall_average)}
        </Tile>
        <Tile icon={LineIcon} title="Perubahan terakhir" detail={last && semesterLabel(last)}>
          <Change value={data.summary.change} />
        </Tile>
        <Tile icon={Trophy} title="Peringkat terakhir" detail={last?.class_group_name}>
          {last?.rank ? `${last.rank} dari ${last.class_size}` : '–'}
        </Tile>
        <Tile icon={Award} title="Mapel terbaik" detail="Rata-rata tertinggi">
          <span className="text-base">{data.summary.best ?? '–'}</span>
        </Tile>
      </div>

      <ChartCard
        title="Perkembangan Rata-rata Nilai"
        description="Satu titik per semester. Sorot titik untuk melihat angka."
        icon={LineIcon}
        table={trendTable(data, subject)}
      >
        <div className="mb-3 max-w-xs">
          <SelectField
            label="Bandingkan dengan mapel"
            value={subjectId}
            onChange={(e) => setSubjectId(e.target.value)}
            options={[
              { value: '', label: '— tanpa pembanding —' },
              ...data.subjects.map((s) => ({ value: String(s.id), label: s.name })),
            ]}
          />
        </div>
        <LineChart
          labels={labels}
          series={series}
          label={`Grafik rata-rata nilai ${data.student.full_name} per semester`}
          describe={(i) => {
            const s = data.semesters[i]
            return `${s.class_group_name} · ${s.academic_year}${s.rank ? ` · peringkat ${s.rank}/${s.class_size}` : ''}`
          }}
        />
      </ChartCard>

      <div className="rounded-xl bg-white p-4 ring-1 ring-slate-200">
        <h3 className="mb-1 font-semibold text-slate-900">Nilai per Mapel</h3>
        <p className="mb-3 text-xs text-slate-500">
          Kolom terakhir = perubahan dibanding nilai semester sebelumnya pada mapel itu.
        </p>
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead className="text-left text-slate-500">
              <tr className="border-b border-slate-200">
                <th className="py-2 pr-3 font-medium">Mapel</th>
                {labels.map((text, i) => (
                  <th key={i} className="px-2 py-2 text-right font-medium whitespace-nowrap">
                    {text}
                  </th>
                ))}
                <th className="py-2 pl-2 text-right font-medium">Perubahan</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {data.subjects.map((s) => (
                <tr key={s.id}>
                  <td className="py-1.5 pr-3 text-slate-800">{s.name}</td>
                  {s.scores.map((score, i) => (
                    <td key={i} className="px-2 py-1.5 text-right text-slate-700 tabular-nums">
                      {formatScore(score)}
                    </td>
                  ))}
                  <td className="py-1.5 pl-2 text-right">
                    <Change value={s.change} />
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  )
}
