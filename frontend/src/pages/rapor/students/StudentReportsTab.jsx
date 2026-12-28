import { useState } from 'react'
import useQueryFlag from '../../../hooks/useQueryFlag'
import useStudentBrowser from '../../../hooks/useStudentBrowser'
import StudentBrowser from './StudentBrowser'
import StudentReportProfile from './StudentReportProfile'

// Rapor Siswa (RPT-B11): baca rapor semua semester dan perkembangan nilai per siswa. Biodata ada di halaman Buku Induk.
export default function StudentReportsTab() {
  const browser = useStudentBrowser(useQueryFlag('siswa'))
  const [tab, setTab] = useState('rapor') // tetap sama saat pindah siswa
  return (
    <StudentBrowser
      browser={browser}
      emptyText="Rapor siswa hanya menampilkan siswa di rombel yang Anda walikan."
    >
      {browser.shown && (
        <StudentReportProfile
          key={browser.shown.id}
          student={browser.shown}
          browser={browser}
          tab={tab}
          onTab={setTab}
        />
      )}
    </StudentBrowser>
  )
}
