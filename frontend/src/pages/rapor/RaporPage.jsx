import { NotebookPen } from 'lucide-react'
import { raporApi } from '../../api/rapor'
import Alert from '../../components/Alert'
import Spinner from '../../components/Spinner'
import useFetch from '../../hooks/useFetch'
import { useTabs } from '../../hooks/useTabs'
import AnalysisTab from './analysis/AnalysisTab'
import DocumentsTab from './documents/DocumentsTab'
import SettingsTab from './settings/SettingsTab'
import GradesTab from './grades/GradesTab'
import GraduationTab from './graduation/GraduationTab'
import PromotionTab from './promotion/PromotionTab'
import HomeroomTab from './homeroom/HomeroomTab'
import LegerTab from './leger/LegerTab'
import PklTab from './pkl/PklTab'
import RaporNav from './RaporNav'
import ProgressTab from './progress/ProgressTab'
import StatusTab from './status/StatusTab'
import StudentsTab from './students/StudentsTab'

// Rapor & Buku Induk (docs/PRD-rapor.md, progres di docs/rapor-progress.md).
const PROGRESS_TAB = { id: 'progres', label: 'Dasbor Progres' }
const TABS = [
  { id: 'nilai', label: 'Nilai' },
  { id: 'wali-kelas', label: 'Wali Kelas' },
  { id: 'leger', label: 'Leger' },
  { id: 'pkl', label: 'PKL' },
  { id: 'analisis', label: 'Analisis & Remedial' },
  { id: 'status', label: 'Status & Validasi' },
  { id: 'kenaikan', label: 'Kenaikan Kelas' },
  { id: 'kelulusan', label: 'Kelulusan' },
  { id: 'buku-induk', label: 'Buku Induk' },
  { id: 'dokumen', label: 'Dokumen Terbit' },
  { id: 'pengaturan', label: 'Pengaturan' },
]

export default function RaporPage() {
  const access = useFetch(raporApi.access)
  // Dasbor Progres hanya untuk pimpinan & admin (yang melihat nilai semua rombel); bagi mereka jadi tab pertama.
  const tabs = access.data?.all_grades ? [PROGRESS_TAB, ...TABS] : TABS
  const [tab, , selectTab] = useTabs(tabs)

  let body
  if (access.error) body = <Alert type="error">{access.error}</Alert>
  else if (!access.data)
    body = (
      <div className="py-16 text-center text-brand-600">
        <Spinner className="size-8" />
      </div>
    )
  else if (!access.data.allowed)
    body = <Alert type="warning">Modul Rapor belum diaktifkan untuk sekolah ini.</Alert>
  else if (tab === 'progres') body = <ProgressTab />
  else if (tab === 'nilai') body = <GradesTab />
  else if (tab === 'wali-kelas') body = <HomeroomTab />
  else if (tab === 'leger') body = <LegerTab access={access.data} />
  else if (tab === 'pkl') body = <PklTab />
  else if (tab === 'analisis') body = <AnalysisTab />
  else if (tab === 'status') body = <StatusTab />
  else if (tab === 'kenaikan') body = <PromotionTab />
  else if (tab === 'kelulusan') body = <GraduationTab />
  else if (tab === 'buku-induk') body = <StudentsTab access={access.data} />
  else if (tab === 'dokumen')
    body = access.data.all_grades ? (
      <DocumentsTab access={access.data} />
    ) : (
      <Alert type="info">Daftar dokumen terbit hanya untuk pimpinan dan pengelola rapor.</Alert>
    )
  else body = <SettingsTab access={access.data} />

  return (
    <div className="space-y-5">
      <header className="flex items-center gap-3">
        <span className="flex size-11 shrink-0 items-center justify-center rounded-xl bg-brand-600 text-white">
          <NotebookPen className="size-6" aria-hidden="true" />
        </span>
        <div>
          <h1 className="text-xl font-bold text-slate-900 sm:text-2xl">Rapor &amp; Buku Induk</h1>
          <p className="text-sm text-slate-500">
            Biodata siswa, nilai, dan rapor semua semester dalam satu tempat.
          </p>
        </div>
      </header>
      {access.data?.allowed && <RaporNav tabs={tabs} active={tab} onSelect={selectTab} />}
      {body}
    </div>
  )
}
