import {
  Activity,
  CalendarCheck,
  CalendarDays,
  ChartColumn,
  ClipboardCheck,
  Download,
  Printer,
  ShieldCheck,
  Users,
} from 'lucide-react'
import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { monitoringApi } from '../../api/monitoring'
import Alert from '../../components/Alert'
import PageHero, { HeroButton } from '../../components/PageHero'
import Spinner from '../../components/Spinner'
import useFetch from '../../hooks/useFetch'
import useSetting from '../../hooks/useSetting'
import { useTabs } from '../../hooks/useTabs'
import { saveBlob } from '../../utils/media'
import { EMPTY_FILTERS, filterParams, formatPercent, periodLabel } from '../../utils/monitoring'
import AlertsTab from './AlertsTab'
import ClassroomsTab from './ClassroomsTab'
import LettersTab from './LettersTab'
import MonitoringFilters from './MonitoringFilters'
import SummaryTab from './SummaryTab'
import TeachersTab from './TeachersTab'

// Data tab Guru & Peringatan hanya dimuat saat tab itu dibuka.
const loadTeachers = ({ enabled, ...params }) =>
  enabled ? monitoringApi.teachers(params) : Promise.resolve(null)
const loadAlerts = ({ enabled, ...params }) =>
  enabled ? monitoringApi.alerts(params) : Promise.resolve(null)

const TABS = [
  { id: 'ringkasan', label: 'Ringkasan' },
  { id: 'guru', label: 'Progres Guru' },
  { id: 'kelas', label: 'Per Kelas' },
  { id: 'peringatan', label: 'Peringatan' },
  { id: 'surat', label: 'Surat Teguran' },
]

function TabState({ state, children }) {
  if (state.error) return <Alert type="error">{state.error}</Alert>
  if (state.loading || !state.data) {
    return (
      <div className="py-16 text-center text-brand-600">
        <Spinner className="size-8" />
      </div>
    )
  }
  return children(state.data)
}

// Monitoring Progres Guru (Mapel Umum Tahap 8): untuk Kepala Sekolah, Waka, dan Super Admin
// (jabatan diatur di Pengaturan Pembelajaran -> Monitoring). Hak akses dicek di backend.
export default function MonitoringPage() {
  const navigate = useNavigate()
  const defaultPeriod = useSetting('monitoring.periode_default')
  const [filters, setFilters] = useState(EMPTY_FILTERS)
  const [status, setStatus] = useState('')
  const [tab, tabsBar, selectTab] = useTabs(TABS)
  const [exporting, setExporting] = useState(false)
  const [exportError, setExportError] = useState('')
  const params = filterParams(filters)

  const options = useFetch(monitoringApi.options)
  // can_issue = Kepala Sekolah boleh menerbitkan surat teguran.
  const access = useFetch(monitoringApi.access)
  const canIssue = Boolean(access.data?.can_issue)
  const summary = useFetch(monitoringApi.summary, params)
  const teachers = useFetch(loadTeachers, { ...params, enabled: tab === 'guru' })
  const alerts = useFetch(loadAlerts, { ...params, enabled: tab === 'peringatan' })

  const showStatus = (value) => {
    setStatus(value)
    selectTab('guru')
  }
  const exportExcel = async () => {
    setExporting(true)
    setExportError('')
    try {
      const blob = await monitoringApi.export(params)
      const url = URL.createObjectURL(blob)
      saveBlob(url, `monitoring-guru-${summary.data?.period.date_from ?? ''}.xlsx`)
      URL.revokeObjectURL(url)
    } catch {
      setExportError('Gagal mengunduh laporan. Coba lagi.')
    } finally {
      setExporting(false)
    }
  }
  const print = () => navigate(`/cetak/monitoring?${new URLSearchParams(params)}`)

  // Akses ditolak (bukan pimpinan / fitur mati): tampilkan pesan dari backend saja.
  if (options.error) {
    return (
      <div className="mx-auto max-w-2xl py-10">
        <Alert type="error">{options.error}</Alert>
      </div>
    )
  }

  const data = summary.data
  return (
    <div>
      <PageHero
        title="Monitoring Progres Guru"
        description="Keaktifan guru memakai LMS: presensi, materi, penilaian, dan kuis dibandingkan jadwal mengajarnya."
        icons={[Activity, Users, CalendarCheck, ClipboardCheck, ChartColumn, ShieldCheck]}
        centerIcon={Activity}
        stats={
          data
            ? [
                { icon: CalendarDays, content: periodLabel(data.period) },
                { icon: Users, content: `${data.teacher_total} guru` },
                {
                  icon: CalendarCheck,
                  content: `Presensi diisi ${formatPercent(data.attendance_filled_rate)}`,
                },
                {
                  icon: ClipboardCheck,
                  content: `JP terlaksana ${formatPercent(data.jp_rate)}`,
                },
              ]
            : []
        }
        actions={
          <>
            <HeroButton icon={Download} onClick={exportExcel} disabled={exporting}>
              {exporting ? 'Mengunduh...' : 'Ekspor Excel'}
            </HeroButton>
            <HeroButton icon={Printer} onClick={print}>
              Cetak / PDF
            </HeroButton>
          </>
        }
      />
      {exportError && (
        <Alert type="error" className="mb-4">
          {exportError}
        </Alert>
      )}
      <MonitoringFilters
        filters={filters}
        onChange={setFilters}
        options={options.data}
        defaultPeriod={defaultPeriod}
      />
      {tabsBar}
      {tab === 'ringkasan' && (
        <TabState state={summary}>{(d) => <SummaryTab data={d} onStatus={showStatus} />}</TabState>
      )}
      {tab === 'guru' && (
        <TabState state={teachers}>
          {(d) => (
            <TeachersTab
              data={d}
              params={params}
              status={status}
              onStatus={setStatus}
              canIssue={canIssue}
            />
          )}
        </TabState>
      )}
      {tab === 'kelas' && (
        <TabState state={options}>{(d) => <ClassroomsTab options={d} params={params} />}</TabState>
      )}
      {tab === 'peringatan' && <TabState state={alerts}>{(d) => <AlertsTab data={d} />}</TabState>}
      {tab === 'surat' && <LettersTab canIssue={canIssue} />}
    </div>
  )
}
