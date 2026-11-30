import { ArrowLeft, Printer } from 'lucide-react'
import { useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { monitoringApi } from '../../api/monitoring'
import Alert from '../../components/Alert'
import SchoolLogo from '../../components/brand/SchoolLogo'
import Button from '../../components/Button'
import Spinner from '../../components/Spinner'
import useBranding from '../../hooks/useBranding'
import useFetch from '../../hooks/useFetch'
import { formatDateTime, formatPercent, periodLabel } from '../../utils/monitoring'

const load = async (params) => {
  const [summary, progress] = await Promise.all([
    monitoringApi.summary(params),
    monitoringApi.teachers(params),
  ])
  return { summary, progress }
}

const today = () => new Intl.DateTimeFormat('id-ID', { dateStyle: 'long' }).format(new Date())

// Laporan bulanan untuk supervisi (cetak / simpan PDF dari dialog cetak browser): kop dari
// Identitas Sekolah, ringkasan, tabel progres guru, dan blok tanda tangan Kepala Sekolah.
export default function MonitoringPrintPage() {
  const [searchParams] = useSearchParams()
  const params = Object.fromEntries(searchParams)
  const { data, error } = useFetch(load, params)
  const { branding } = useBranding()
  const [signer, setSigner] = useState({ title: 'Kepala Sekolah', name: '', nip: '' })

  return (
    <div className="min-h-screen bg-slate-200 print:bg-white">
      <div className="sticky top-0 z-10 flex flex-wrap items-center justify-between gap-3 bg-white px-4 py-3 shadow-sm print:hidden">
        <div className="flex items-center gap-3">
          <Link
            to="/monitoring"
            className="inline-flex size-9 items-center justify-center rounded-full text-slate-700 ring-1 ring-slate-200 hover:bg-slate-100"
            aria-label="Kembali"
          >
            <ArrowLeft className="size-4" aria-hidden="true" />
          </Link>
          <div>
            <h1 className="font-semibold text-slate-900">Cetak Laporan Monitoring</h1>
            <p className="text-xs text-slate-500">Pilih "Simpan sebagai PDF" di dialog cetak.</p>
          </div>
        </div>
        <Button onClick={() => window.print()} disabled={!data}>
          <Printer className="size-4" aria-hidden="true" /> Cetak
        </Button>
      </div>

      <div className="p-4 print:p-0">
        {error && (
          <div className="mx-auto max-w-3xl">
            <Alert type="error">{error}</Alert>
          </div>
        )}
        {!data && !error && (
          <div className="py-16 text-center text-brand-600">
            <Spinner className="size-8" />
          </div>
        )}
        {data && (
          <article className="mx-auto w-full max-w-[190mm] bg-white p-6 text-sm text-slate-900 shadow-md print:max-w-none print:p-0 print:shadow-none">
            <header className="flex items-center gap-4 border-b-2 border-slate-900 pb-3">
              <SchoolLogo className="size-16" />
              <div className="flex-1 text-center">
                <p className="text-lg font-bold uppercase">{branding.school_name}</p>
                {branding.slogan && <p className="text-xs text-slate-600">{branding.slogan}</p>}
              </div>
              <span className="size-16" aria-hidden="true" />
            </header>

            <h2 className="mt-4 text-center text-base font-bold uppercase">
              Laporan Monitoring Progres Guru
            </h2>
            <p className="mb-4 text-center text-xs">Periode {periodLabel(data.summary.period)}</p>

            <table className="mb-4 w-full border-collapse text-xs">
              <tbody>
                {[
                  ['Jumlah guru', data.summary.teacher_total],
                  [
                    `Guru berstatus ${data.summary.statuses[0]?.label ?? 'tertinggi'}`,
                    data.summary.teacher_active,
                  ],
                  [
                    'Presensi diisi',
                    `${formatPercent(data.summary.attendance_filled_rate)} (${data.summary.meetings_recorded} dari ${data.summary.meetings_scheduled} pertemuan)`,
                  ],
                  [
                    'JP terlaksana',
                    `${formatPercent(data.summary.jp_rate)} (${data.summary.jp_recorded} dari ${data.summary.jp_scheduled} JP)`,
                  ],
                  ['Materi dibuat', data.summary.totals.materi],
                  ['Tugas diberikan', data.summary.totals.tugas],
                  ['Penilaian diinput', data.summary.totals.nilai],
                  ['Kuis & asesmen', data.summary.totals.kuis],
                ].map(([label, value]) => (
                  <tr key={label}>
                    <td className="w-1/2 border border-slate-400 px-2 py-1">{label}</td>
                    <td className="border border-slate-400 px-2 py-1 font-semibold">{value}</td>
                  </tr>
                ))}
              </tbody>
            </table>

            <p className="mb-1 text-xs">
              Bobot skor:{' '}
              {data.progress.indicators.map((i) => `${i.label} ${i.weight}%`).join(', ')}.
            </p>
            <table className="w-full border-collapse text-[11px]">
              <thead>
                <tr className="bg-slate-100">
                  {[
                    'No',
                    'Nama Guru',
                    'Presensi',
                    'JP',
                    'Materi',
                    'Tugas',
                    'Nilai',
                    'Kuis',
                    'Skor',
                    'Status',
                    'Aktivitas Terakhir',
                  ].map((title) => (
                    <th key={title} className="border border-slate-400 px-1.5 py-1 text-left">
                      {title}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {data.progress.teachers.map((row, index) => (
                  <tr key={row.id} className="break-inside-avoid">
                    <td className="border border-slate-400 px-1.5 py-1">{index + 1}</td>
                    <td className="border border-slate-400 px-1.5 py-1">{row.full_name}</td>
                    <td className="border border-slate-400 px-1.5 py-1 whitespace-nowrap">
                      {row.meetings_recorded}/{row.meetings_scheduled}
                    </td>
                    <td className="border border-slate-400 px-1.5 py-1 whitespace-nowrap">
                      {row.jp.recorded}/{row.jp.scheduled}
                    </td>
                    <td className="border border-slate-400 px-1.5 py-1">{row.counts.materi}</td>
                    <td className="border border-slate-400 px-1.5 py-1">{row.counts.tugas}</td>
                    <td className="border border-slate-400 px-1.5 py-1">{row.counts.nilai}</td>
                    <td className="border border-slate-400 px-1.5 py-1">{row.counts.kuis}</td>
                    <td className="border border-slate-400 px-1.5 py-1">
                      {row.score == null ? '–' : Math.round(row.score)}
                    </td>
                    <td className="border border-slate-400 px-1.5 py-1">
                      {row.status ?? 'Tanpa jadwal'}
                    </td>
                    <td className="border border-slate-400 px-1.5 py-1">
                      {formatDateTime(row.last_activity)}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>

            {/* Blok tanda tangan: isian diketik di layar, tercetak sebagai teks biasa. */}
            <div className="mt-8 ml-auto w-64 text-center text-xs break-inside-avoid">
              <p>{today()}</p>
              <input
                aria-label="Jabatan penanda tangan"
                value={signer.title}
                onChange={(e) => setSigner({ ...signer, title: e.target.value })}
                className="w-full border-0 border-b border-dashed border-slate-300 text-center text-xs print:border-0"
              />
              <div className="h-16" />
              <input
                aria-label="Nama penanda tangan"
                placeholder="Nama Kepala Sekolah"
                value={signer.name}
                onChange={(e) => setSigner({ ...signer, name: e.target.value })}
                className="w-full border-0 border-b border-slate-900 text-center text-xs font-semibold placeholder:font-normal print:placeholder:text-transparent"
              />
              <input
                aria-label="NIP penanda tangan"
                placeholder="NIP"
                value={signer.nip}
                onChange={(e) => setSigner({ ...signer, nip: e.target.value })}
                className="mt-1 w-full border-0 text-center text-xs print:placeholder:text-transparent"
              />
            </div>
          </article>
        )}
      </div>
    </div>
  )
}
