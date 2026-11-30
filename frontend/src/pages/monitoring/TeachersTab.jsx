import { Search } from 'lucide-react'
import { useState } from 'react'
import EmptyState from '../../components/EmptyState'
import StatusBadge, { RateBar } from '../../components/monitoring/StatusBadge'
import { inputClass } from '../../components/TextField'
import { filterTeachers, formatDateTime, formatJp } from '../../utils/monitoring'
import TeacherDetailModal from './TeacherDetailModal'

const fieldClass = `${inputClass} ring-slate-300`

// Tab Progres Guru: satu kartu per guru (pertemuan, konten, capaian indikator, skor, status).
export default function TeachersTab({ data, params, status, onStatus, canIssue }) {
  const [search, setSearch] = useState('')
  const [sort, setSort] = useState('name')
  const [openId, setOpenId] = useState(null)
  const bands = data.bands
  const rows = filterTeachers(data.teachers, { search, status, sort })

  return (
    <div>
      <div className="mb-4 flex flex-wrap items-center gap-3">
        <label className="relative min-w-56 flex-1">
          <Search
            className="pointer-events-none absolute top-1/2 left-3 size-4 -translate-y-1/2 text-slate-400"
            aria-hidden="true"
          />
          <input
            type="search"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Cari nama, NIP, mapel, atau kelas"
            aria-label="Cari guru"
            className={`${fieldClass} pl-9`}
          />
        </label>
        <select
          aria-label="Saring status"
          value={status}
          onChange={(e) => onStatus(e.target.value)}
          className={`${fieldClass} max-w-48`}
        >
          <option value="">Semua status</option>
          {bands.map((band) => (
            <option key={band.label} value={band.label}>
              {band.label}
            </option>
          ))}
          <option value="none">Tanpa jadwal</option>
        </select>
        <select
          aria-label="Urutkan"
          value={sort}
          onChange={(e) => setSort(e.target.value)}
          className={`${fieldClass} max-w-52`}
        >
          <option value="name">Urut nama</option>
          <option value="score">Skor terendah dulu</option>
        </select>
      </div>

      <p className="mb-3 text-sm text-slate-500">
        Bobot:{' '}
        {data.indicators.map((indicator) => `${indicator.label} ${indicator.weight}%`).join(' · ')}.
        Klik nama guru untuk melihat rincian & riwayat aktivitas.
      </p>

      {rows.length === 0 ? (
        <EmptyState title="Tidak ada guru">Ubah pencarian atau penyaring.</EmptyState>
      ) : (
        <ul className="grid gap-3 @container">
          {rows.map((row) => (
            <li key={row.id} className="rounded-xl bg-white p-4 shadow-sm ring-1 ring-slate-200">
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div className="min-w-0">
                  <button
                    type="button"
                    onClick={() => setOpenId(row.id)}
                    className="text-left font-semibold text-slate-900 hover:text-brand-700 hover:underline"
                  >
                    {row.full_name}
                  </button>
                  <p className="text-xs text-slate-500">
                    {row.assignments.length
                      ? row.assignments.join(' · ')
                      : 'Belum mengampu kelas di tahun ajaran aktif'}
                  </p>
                </div>
                <div className="flex items-center gap-3">
                  <span className="text-2xl font-bold text-slate-900 tabular-nums">
                    {row.score == null ? '–' : Math.round(row.score)}
                  </span>
                  <StatusBadge
                    status={row.status}
                    level={row.status_level}
                    bandCount={bands.length}
                  />
                </div>
              </div>
              <dl className="mt-3 grid grid-cols-2 gap-x-4 gap-y-1 text-sm sm:grid-cols-3 @3xl:grid-cols-5">
                <div>
                  <dt className="text-xs text-slate-500">Presensi diisi</dt>
                  <dd className="font-medium text-slate-800 tabular-nums">
                    {row.meetings_recorded} / {row.meetings_scheduled} pertemuan
                  </dd>
                </div>
                <div>
                  <dt className="text-xs text-slate-500">JP terlaksana</dt>
                  <dd className="font-medium text-slate-800 tabular-nums">{formatJp(row.jp)}</dd>
                </div>
                <div>
                  <dt className="text-xs text-slate-500">Materi · Tugas</dt>
                  <dd className="font-medium text-slate-800 tabular-nums">
                    {row.counts.materi} · {row.counts.tugas}
                  </dd>
                </div>
                <div>
                  <dt className="text-xs text-slate-500">Penilaian · Kuis</dt>
                  <dd className="font-medium text-slate-800 tabular-nums">
                    {row.counts.nilai} · {row.counts.kuis}
                  </dd>
                </div>
                <div>
                  <dt className="text-xs text-slate-500">Aktivitas terakhir</dt>
                  <dd className="font-medium text-slate-800">
                    {formatDateTime(row.last_activity)}
                  </dd>
                </div>
              </dl>
              <div className="mt-3 grid gap-x-6 gap-y-1 @lg:grid-cols-2">
                {row.indicators.map((item) => (
                  <div key={item.code} className="grid grid-cols-[9rem_1fr] items-center gap-2">
                    <span className="truncate text-xs text-slate-600">{item.label}</span>
                    <RateBar value={item.rate} label={item.label} />
                  </div>
                ))}
              </div>
            </li>
          ))}
        </ul>
      )}
      <TeacherDetailModal
        id={openId}
        params={params}
        canIssue={canIssue}
        onClose={() => setOpenId(null)}
      />
    </div>
  )
}
