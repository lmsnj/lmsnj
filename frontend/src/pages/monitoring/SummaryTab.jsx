import {
  BookOpen,
  CalendarCheck,
  Clock,
  ClipboardCheck,
  ClipboardPen,
  Star,
  Users,
} from 'lucide-react'
import ChartCard from '../../components/charts/ChartCard'
import ColumnChart from '../../components/charts/ColumnChart'
import { StatCard, StatGrid } from '../../components/Dashboard'
import StatusBadge from '../../components/monitoring/StatusBadge'
import { formatNumber, shortWeekLabel, weekLabel } from '../../utils/statistics'
import { formatPercent } from '../../utils/monitoring'

// Tab Ringkasan: angka sekolah di periode + sebaran status guru + tren 8 pekan.
export default function SummaryTab({ data, onStatus }) {
  const bandCount = data.statuses.length - 1
  const attendance = data.trend.map((row) => ({
    key: row.week_start,
    label: `Minggu ${weekLabel(row.week_start)}`,
    axisLabel: shortWeekLabel(row.week_start),
    value: row.attendance_rate,
    detail: row.scheduled ? `${row.recorded} dari ${row.scheduled} pertemuan` : null,
  }))
  const activity = data.trend.map((row) => ({
    key: row.week_start,
    label: `Minggu ${weekLabel(row.week_start)}`,
    axisLabel: shortWeekLabel(row.week_start),
    value: row.materi + row.nilai + row.kuis + row.tugas,
    detail: `Materi ${row.materi} · Tugas ${row.tugas} · Penilaian ${row.nilai} · Kuis ${row.kuis}`,
  }))
  return (
    <div className="space-y-6">
      <StatGrid>
        <StatCard
          icon={Users}
          label="Guru berstatus tertinggi"
          value={`${data.teacher_active} / ${data.teacher_total}`}
          hint={data.statuses[0]?.label ? `Status ${data.statuses[0].label}` : null}
          tone="brand"
        />
        <StatCard
          icon={CalendarCheck}
          label="Presensi diisi"
          value={formatPercent(data.attendance_filled_rate)}
          hint={`${data.meetings_recorded} dari ${data.meetings_scheduled} pertemuan ${
            data.has_timetable ? 'terjadwal' : '(sesi dibuat guru)'
          }`}
        />
        <StatCard
          icon={Clock}
          label="JP terlaksana"
          value={formatPercent(data.jp_rate)}
          hint={`${data.jp_recorded} dari ${data.jp_scheduled} JP terjadwal`}
        />
        <StatCard icon={BookOpen} label="Materi dibuat" value={formatNumber(data.totals.materi)} />
        <StatCard
          icon={Star}
          label="Penilaian diinput"
          value={formatNumber(data.totals.nilai)}
          hint={`Tugas ${data.totals.tugas} · Kuis & asesmen ${data.totals.kuis}`}
        />
      </StatGrid>

      <section className="rounded-xl bg-white p-4 shadow-sm ring-1 ring-slate-200">
        <h2 className="font-semibold text-slate-900">Sebaran status guru</h2>
        <p className="mb-3 text-sm text-slate-500">Klik status untuk melihat daftar gurunya.</p>
        <div className="flex flex-wrap gap-3">
          {data.statuses.map((item, index) => (
            <button
              key={item.label ?? 'none'}
              type="button"
              onClick={() => onStatus(item.label ?? 'none')}
              className="flex items-center gap-3 rounded-lg px-3 py-2 ring-1 ring-slate-200 hover:bg-slate-50"
            >
              <StatusBadge
                status={item.label}
                level={item.label ? index : null}
                bandCount={bandCount}
              />
              <span className="text-xl font-bold text-slate-900 tabular-nums">{item.count}</span>
            </button>
          ))}
        </div>
      </section>

      {!data.has_timetable && (
        <p className="rounded-lg bg-amber-50 p-3 text-sm text-amber-800 ring-1 ring-amber-200">
          Sekolah belum punya jadwal pelajaran aktif, jadi target pertemuan diambil dari sesi
          mengajar yang dibuat guru. Impor jadwal di menu Jadwal Pelajaran agar target lebih tepat.
        </p>
      )}

      <div className="grid gap-6 lg:grid-cols-2">
        <ChartCard
          title="Presensi Diisi per Minggu"
          description="Persentase pertemuan yang presensinya sudah diisi guru, 8 minggu terakhir."
          icon={ClipboardCheck}
          empty={attendance.every((row) => row.value == null) && 'Belum ada pertemuan terjadwal.'}
          table={{
            columns: ['Minggu', 'Diisi', 'Pertemuan'],
            rows: data.trend.map((row) => [
              weekLabel(row.week_start),
              formatPercent(row.attendance_rate),
              `${row.recorded} / ${row.scheduled}`,
            ]),
          }}
        >
          <ColumnChart
            items={attendance}
            max={100}
            format={formatPercent}
            label="Presensi diisi per minggu"
          />
        </ChartCard>
        <ChartCard
          title="Konten & Penilaian per Minggu"
          description="Jumlah materi, tugas, penilaian, dan kuis baru dari semua guru."
          icon={ClipboardPen}
          empty={
            activity.every((row) => !row.value) && 'Belum ada aktivitas dalam 8 minggu terakhir.'
          }
          table={{
            columns: ['Minggu', 'Materi', 'Tugas', 'Penilaian', 'Kuis'],
            rows: data.trend.map((row) => [
              weekLabel(row.week_start),
              row.materi,
              row.tugas,
              row.nilai,
              row.kuis,
            ]),
          }}
        >
          <ColumnChart items={activity} format={formatNumber} label="Aktivitas per minggu" />
        </ChartCard>
      </div>
    </div>
  )
}
