import { NotebookPen } from 'lucide-react'
import { Navigate, useSearchParams } from 'react-router-dom'
import { raporApi } from '../../api/rapor'
import Alert from '../../components/Alert'
import Spinner from '../../components/Spinner'
import useFetch from '../../hooks/useFetch'
import { useTabs } from '../../hooks/useTabs'
import AnalysisTab from './analysis/AnalysisTab'
import CollectionTab from './collection/CollectionTab'
import DocumentsTab from './documents/DocumentsTab'
import SettingsTab from './settings/SettingsTab'
import GradesTab from './grades/GradesTab'
import GraduationTab from './graduation/GraduationTab'
import PromotionTab from './promotion/PromotionTab'
import HomeroomProgressTab from './homeroom/HomeroomProgressTab'
import HomeroomTab from './homeroom/HomeroomTab'
import LegerTab from './leger/LegerTab'
import PklTab from './pkl/PklTab'
import RaporNav from './RaporNav'
import ProgressTab from './progress/ProgressTab'
import StatusTab from './status/StatusTab'
import StudentReportsTab from './students/StudentReportsTab'

// Rapor (docs/PRD-rapor.md, progres di docs/rapor-progress.md). Buku Induk = halaman tersendiri `/buku-induk`.
const LEADER_TABS = [
  { id: 'progres', label: 'Dasbor Progres' },
  { id: 'pengumpulan', label: 'Pengumpulan Nilai' },
]
// Pimpinan melihat semua rombel; wali kelas hanya rombelnya sendiri.
const HOMEROOM_PROGRESS_TAB = { id: 'progres-wali', label: 'Progres Wali Kelas' }
const TABS = [
  { id: 'nilai', label: 'Nilai' },
  { id: 'siswa', label: 'Rapor Siswa' },
  { id: 'wali-kelas', label: 'Wali Kelas' },
  { id: 'leger', label: 'Leger' },
  { id: 'pkl', label: 'PKL' },
  { id: 'analisis', label: 'Analisis & Remedial' },
  { id: 'status', label: 'Status & Validasi' },
  { id: 'kenaikan', label: 'Kenaikan Kelas' },
  { id: 'kelulusan', label: 'Kelulusan' },
  { id: 'dokumen', label: 'Dokumen Terbit' },
  { id: 'pengaturan', label: 'Pengaturan' },
]

export default function RaporPage() {
  const access = useFetch(raporApi.access)
  // Dasbor Progres & Pengumpulan Nilai hanya untuk pimpinan & admin (yang melihat nilai semua rombel); bagi mereka Dasbor Progres jadi tab pertama.
  let tabs = TABS
  if (access.data?.all_grades) tabs = [...LEADER_TABS, HOMEROOM_PROGRESS_TAB, ...TABS]
  else if (access.data?.homeroom) tabs = [TABS[0], HOMEROOM_PROGRESS_TAB, ...TABS.slice(1)]
  const [tab, , selectTab] = useTabs(tabs)

  const [params] = useSearchParams()
  // Alamat lama Buku Induk (sebelum dipisah) tetap berlaku.
  if (params.get('tab') === 'buku-induk') {
    const student = params.get('siswa')
    return <Navigate to={student ? `/buku-induk?siswa=${student}` : '/buku-induk'} replace />
  }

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
  else if (tab === 'pengumpulan') body = <CollectionTab />
  else if (tab === 'progres-wali') body = <HomeroomProgressTab />
  else if (tab === 'nilai') body = <GradesTab />
  else if (tab === 'wali-kelas') body = <HomeroomTab />
  else if (tab === 'leger') body = <LegerTab access={access.data} />
  else if (tab === 'pkl') body = <PklTab />
  else if (tab === 'analisis') body = <AnalysisTab />
  else if (tab === 'status') body = <StatusTab />
  else if (tab === 'kenaikan') body = <PromotionTab />
  else if (tab === 'kelulusan') body = <GraduationTab />
  else if (tab === 'siswa') body = <StudentReportsTab />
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
          <h1 className="text-xl font-bold text-slate-900 sm:text-2xl">Rapor</h1>
          <p className="text-sm text-slate-500">
            Isi nilai, periksa, sahkan, lalu cetak rapor setiap semester.
          </p>
        </div>
      </header>
      {access.data?.allowed && <RaporNav tabs={tabs} active={tab} onSelect={selectTab} />}
      {body}
    </div>
  )
}
