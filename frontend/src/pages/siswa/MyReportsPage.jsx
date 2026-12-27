import { ArrowDownRight, ArrowUpRight, Download } from 'lucide-react'
import { useState } from 'react'
import { myReportsApi } from '../../api/rapor'
import Alert from '../../components/Alert'
import EmptyState from '../../components/EmptyState'
import Spinner from '../../components/Spinner'
import useAuth from '../../hooks/useAuth'
import useFetch from '../../hooks/useFetch'
import { reportTimeline } from '../../utils/studentProfile'
import { changeText, formatScore } from '../../utils/trend'
import DigitalReport from '../rapor/students/DigitalReport'
import JourneyChart from '../rapor/students/JourneyChart'
import TrendView from '../rapor/trend/TrendView'

// Rapor Saya (RPT-G04, L03, B08): rapor yang sudah dirilis sekolah, dibaca siswa & orang tua di HP. Selalu nilai resmi.
// PDF = salinan digital tanpa gambar tanda tangan & stempel (RPT-B09); QR-nya sama dengan cetakan sekolah.

const TABS = [
  { id: 'rapor', label: 'Rapor' },
  { id: 'perkembangan', label: 'Perkembangan' },
]
const loadReport = (params) => myReportsApi.print({ ...params, pratinjau: 1 })
const openPdf = (report) =>
  window.open(
    `/cetak/rapor-saya?${new URLSearchParams({ rombel: report.class_group, semester: report.term })}`,
    '_blank',
  )

function Loading() {
  return (
    <div className="py-16 text-center text-brand-600">
      <Spinner className="size-8" />
    </div>
  )
}

function Changes({ icon: Icon, title, names }) {
  if (!names.length) return null
  return (
    <div>
      <p className="flex items-center gap-1.5 text-sm font-semibold">
        <Icon className="size-4" aria-hidden="true" /> {title}
      </p>
      <p className="mt-0.5 text-sm text-brand-100">
        {names.slice(0, 3).join(' · ')}
        {names.length > 3 && ` · +${names.length - 3} mapel lain`}
      </p>
    </div>
  )
}

function Hero({ name, trend, children }) {
  const last = trend?.semesters.at(-1)
  const { change, improved = [], declined = [] } = trend?.summary ?? {}
  const compared = change !== null && change !== undefined
  return (
    <header className="rounded-2xl bg-brand-900 p-5 text-white sm:p-7">
      <h1 className="text-sm font-medium text-brand-100">Rapor Saya</h1>
      <p className="text-xl font-bold sm:text-2xl">{name}</p>
      {last && (
        <div className="mt-5 grid gap-5 sm:grid-cols-[auto_1fr] sm:items-center sm:gap-10">
          <div>
            <p className="text-sm text-brand-100">Rata-rata semester {last.semester_number}</p>
            <p className="text-5xl font-bold tabular-nums">{formatScore(last.average)}</p>
            {compared && (
              <p className="mt-1 text-sm text-brand-100">
                {change === 0
                  ? 'Sama dengan rapor sebelumnya'
                  : `${changeText(change)} dari rapor sebelumnya`}
              </p>
            )}
          </div>
          <div className="space-y-3">
            <Changes icon={ArrowUpRight} title="Nilai naik" names={improved} />
            <Changes icon={ArrowDownRight} title="Nilai turun" names={declined} />
          </div>
        </div>
      )}
      {children}
    </header>
  )
}

export default function MyReportsPage() {
  const { user } = useAuth()
  const list = useFetch(myReportsApi.list)
  const trend = useFetch(myReportsApi.trend)
  const [tab, setTab] = useState('rapor')
  const [selected, setSelected] = useState('')
  const reports = reportTimeline(list.data?.reports, trend.data).map((r) => ({
    ...r,
    state: 'final',
    can_open: true,
  }))
  const report = reports.find((r) => r.key === selected) ?? reports.at(-1)

  let body
  if (!list.data) body = !list.error && <Loading />
  else if (!list.data.linked)
    body = (
      <EmptyState title="Data rapor Anda belum tersedia">
        Akun Anda belum dihubungkan ke buku induk sekolah. Hubungi wali kelas atau admin sekolah.
      </EmptyState>
    )
  else if (!report)
    body = (
      <EmptyState title="Belum ada rapor yang dirilis">
        Rapor akan muncul di sini setelah divalidasi dan dirilis oleh sekolah.
      </EmptyState>
    )
  else
    body = (
      <>
        <div
          role="tablist"
          className="grid grid-cols-2 gap-1 rounded-xl bg-white p-1 ring-1 ring-slate-200 sm:w-80"
        >
          {TABS.map((t) => (
            <button
              key={t.id}
              type="button"
              role="tab"
              aria-selected={tab === t.id}
              onClick={() => setTab(t.id)}
              className={`rounded-lg px-3 py-2.5 text-sm font-semibold transition ${
                tab === t.id ? 'bg-brand-600 text-white' : 'text-slate-600 hover:bg-slate-50'
              }`}
            >
              {t.label}
            </button>
          ))}
        </div>
        {tab === 'rapor' ? (
          <div className="space-y-5">
            <DigitalReport
              key={report.key}
              report={report}
              trend={trend.data}
              load={loadReport}
              onPrint={() => openPdf(report)}
              printLabel="Simpan Salinan PDF"
              printIcon={Download}
              showState={false}
            />
          </div>
        ) : trend.data?.linked ? (
          <TrendView data={trend.data} />
        ) : (
          !trend.error && <Loading />
        )}
      </>
    )

  return (
    <div className="mx-auto max-w-4xl space-y-5">
      <Hero name={user?.full_name} trend={trend.data?.linked ? trend.data : null}>
        {report && !trend.loading && (
          <div className="mt-4 border-t border-white/10 pt-2">
            <JourneyChart
              reports={reports}
              active={tab === 'rapor' ? report.key : undefined}
              onOpen={(key) => {
                setSelected(key)
                setTab('rapor')
              }}
            />
            <p className="text-xs text-brand-200">Klik satu semester untuk membaca rapornya.</p>
          </div>
        )}
      </Hero>
      <Alert type="error">{list.error || trend.error}</Alert>
      {body}
    </div>
  )
}
