import { CalendarX, ClipboardX, Clock, UserX, Users } from 'lucide-react'
import { formatDateTime, formatDay } from '../../utils/monitoring'

function Section({ icon: Icon, title, description, count, children }) {
  return (
    <section className="rounded-xl bg-white p-4 shadow-sm ring-1 ring-slate-200">
      <div className="mb-3 flex items-start gap-3">
        <span
          className={`flex size-10 shrink-0 items-center justify-center rounded-xl ${
            count ? 'bg-amber-100 text-amber-700' : 'bg-brand-100 text-brand-700'
          }`}
        >
          <Icon className="size-5" aria-hidden="true" />
        </span>
        <div>
          <h3 className="font-semibold text-slate-900">
            {title} <span className="text-slate-400 tabular-nums">({count})</span>
          </h3>
          <p className="text-sm text-slate-500">{description}</p>
        </div>
      </div>
      {count === 0 ? <p className="text-sm text-brand-700">Tidak ada. 👍</p> : children}
    </section>
  )
}

function List({ items }) {
  return (
    <ul className="max-h-72 divide-y divide-slate-100 overflow-y-auto text-sm">
      {items.map((item) => (
        <li key={item.key} className="flex flex-wrap justify-between gap-2 py-1.5">
          <span className="font-medium text-slate-800">{item.title}</span>
          <span className="text-xs text-slate-500">{item.meta}</span>
        </li>
      ))}
    </ul>
  )
}

// Tab Peringatan: hal yang perlu ditindaklanjuti pimpinan.
export default function AlertsTab({ data }) {
  return (
    <div className="grid gap-6 lg:grid-cols-2">
      <Section
        icon={Clock}
        title="JP terlaksana rendah"
        description={`JP terlaksana di bawah ${data.min_jp}% dari JP terjadwal di periode ini.`}
        count={data.low_jp.length}
      >
        <List
          items={data.low_jp.map((t) => ({
            key: t.id,
            title: t.full_name,
            meta: `${t.recorded} dari ${t.scheduled} JP (${t.rate}%)`,
          }))}
        />
      </Section>
      <Section
        icon={UserX}
        title="Guru tanpa aktivitas"
        description={`Tidak ada aktivitas di LMS selama ${data.idle_days} hari terakhir.`}
        count={data.idle_teachers.length}
      >
        <List
          items={data.idle_teachers.map((t) => ({
            key: t.id,
            title: t.full_name,
            meta: `Terakhir: ${formatDateTime(t.last_activity)}`,
          }))}
        />
      </Section>
      <Section
        icon={CalendarX}
        title="Presensi belum diisi"
        description="Pertemuan terjadwal di periode ini yang presensinya belum diisi."
        count={data.missing_attendance_total}
      >
        <List
          items={data.missing_attendance.map((m, index) => ({
            key: index,
            title: `${m.teacher} – ${m.subject} ${m.classroom}`,
            meta: formatDay(m.date),
          }))}
        />
      </Section>
      <Section
        icon={ClipboardX}
        title="Kelas tanpa nilai baru"
        description={`Tidak ada nilai baru dalam ${data.stale_grade_days} hari terakhir.`}
        count={data.stale_classrooms.length}
      >
        <List
          items={data.stale_classrooms.map((c) => ({
            key: c.id,
            title: c.name,
            meta: `Nilai terakhir: ${formatDateTime(c.last_grade_at)}`,
          }))}
        />
      </Section>
      <Section
        icon={Users}
        title="Kehadiran siswa rendah"
        description={`Kehadiran di bawah ${data.min_attendance}% pada pertemuan yang sudah dicatat.`}
        count={data.low_attendance.length}
      >
        <List
          items={data.low_attendance.map((s) => ({
            key: s.id,
            title: s.full_name,
            meta: `${s.classroom ?? '–'} · ${s.attendance_rate}%`,
          }))}
        />
      </Section>
    </div>
  )
}
