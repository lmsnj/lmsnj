import { lazy, Suspense } from 'react'
import { Navigate, Outlet, Route, Routes, useLocation } from 'react-router-dom'
import { FullPageSpinner } from '../components/Spinner'
import useAuth from '../hooks/useAuth'
import HomeSwitch from '../components/home/HomeSwitch'
import DashboardLayout from '../layouts/DashboardLayout'
import LoginPage from '../pages/auth/LoginPage'
import { ADMIN_ROLES, ROLE_HOME, ROLES } from '../utils/constants'
import { canOpen } from '../utils/access'
import ProtectedRoute from './ProtectedRoute'

// Setiap halaman dimuat saat pertama kali dibuka (code splitting), agar unduhan awal kecil
// untuk internet sekolah yang lambat. Tampilan "memuat" diatur oleh <Suspense> di layout.
const AdminDashboard = lazy(() => import('../pages/admin/AdminDashboard'))
const AdminLive = lazy(() => import('../pages/home/live/AdminLive'))
const FoundationDashboard = lazy(() => import('../pages/admin/FoundationDashboard'))
const AssignmentsPage = lazy(() => import('../pages/admin/AssignmentsPage'))
const BrandingPage = lazy(() => import('../pages/admin/BrandingPage'))
const PromotionPage = lazy(() => import('../pages/admin/PromotionPage'))
const PaymentsPage = lazy(() => import('../pages/admin/PaymentsPage'))
const LearningSettingsPage = lazy(() => import('../pages/admin/LearningSettingsPage'))
const GuidePage = lazy(() => import('../pages/guide/GuidePage'))
const BookReaderPage = lazy(() => import('../pages/guide/BookReaderPage'))
const SchoolsPage = lazy(() => import('../pages/admin/SchoolsPage'))
const AccessPage = lazy(() => import('../pages/admin/AccessPage'))
const GrantedHome = lazy(() => import('../pages/admin/GrantedHome'))
const ImpersonatePage = lazy(() => import('../pages/admin/ImpersonatePage'))
const ClassroomDetailPage = lazy(() => import('../pages/admin/ClassroomDetailPage'))
const ClassroomsPage = lazy(() => import('../pages/admin/ClassroomsPage'))
const SubjectsPage = lazy(() => import('../pages/admin/SubjectsPage'))
const UsersPage = lazy(() => import('../pages/admin/UsersPage'))
const VerifyDocumentPage = lazy(() => import('../pages/VerifyDocumentPage'))
const MyReportsPage = lazy(() => import('../pages/siswa/MyReportsPage'))
const MyReportPrintPage = lazy(() => import('../pages/rapor/print/MyReportPrintPage'))
const MyClassesPage = lazy(() => import('../pages/guru/MyClassesPage'))
const TeacherClassPage = lazy(() => import('../pages/guru/TeacherClassPage'))
const DirectGradingPage = lazy(() => import('../pages/guru/DirectGradingPage'))
const ClassPresentationPage = lazy(() => import('../pages/guru/ClassPresentationPage'))
const QrQuizPage = lazy(() => import('../pages/guru/QrQuizPage'))
const TeacherDashboard = lazy(() => import('../pages/guru/TeacherDashboard'))
const TeacherLive = lazy(() => import('../pages/home/live/TeacherLive'))
const TeacherMaterialsPage = lazy(() => import('../pages/guru/TeacherMaterialsPage'))
const TeacherTasksPage = lazy(() => import('../pages/guru/TeacherTasksPage'))
const TeacherTaskPage = lazy(() => import('../pages/guru/TeacherTaskPage'))
const AnnouncementsPage = lazy(() => import('../pages/AnnouncementsPage'))
const AttendanceReportPage = lazy(() => import('../pages/AttendanceReportPage'))
const StudentAttendancePage = lazy(() => import('../pages/siswa/StudentAttendancePage'))
const ExamsPage = lazy(() => import('../pages/ExamsPage'))
const ExamEventPage = lazy(() => import('../pages/ExamEventPage'))
const ExamCardsPrintPage = lazy(() => import('../pages/ExamCardsPrintPage'))
const AccountCardsPrintPage = lazy(() => import('../pages/AccountCardsPrintPage'))
const ChatPage = lazy(() => import('../pages/ChatPage'))
const MediaPlayerPage = lazy(() => import('../pages/MediaPlayerPage'))
const MediaReportPage = lazy(() => import('../pages/MediaReportPage'))
const MediaLibraryPage = lazy(() => import('../pages/MediaLibraryPage'))
const MediaStudioPage = lazy(() => import('../pages/MediaStudioPage'))
const MediaSummaryPrintPage = lazy(() => import('../pages/MediaSummaryPrintPage'))
const MaterialPresentationPage = lazy(
  () => import('../pages/presentation/MaterialPresentationPage'),
)
const MediaPresentationPage = lazy(() => import('../pages/presentation/MediaPresentationPage'))
const QrQuizScreenPage = lazy(() => import('../pages/presentation/QrQuizScreenPage'))
const QrQuizScanPage = lazy(() => import('../pages/presentation/QrQuizScanPage'))
const QrCardsPrintPage = lazy(() => import('../pages/QrCardsPrintPage'))
const NotFoundPage = lazy(() => import('../pages/NotFoundPage'))
const ReportPage = lazy(() => import('../pages/ReportPage'))
const StatisticsPage = lazy(() => import('../pages/admin/StatisticsPage'))
const MonitoringPage = lazy(() => import('../pages/monitoring/MonitoringPage'))
const MonitoringPrintPage = lazy(() => import('../pages/monitoring/MonitoringPrintPage'))
const MyLettersPage = lazy(() => import('../pages/monitoring/MyLettersPage'))
const LetterPrintPage = lazy(() => import('../pages/monitoring/LetterPrintPage'))
const BukuIndukPage = lazy(() => import('../pages/buku-induk/BukuIndukPage'))
const RaporPage = lazy(() => import('../pages/rapor/RaporPage'))
const ReportPrintPage = lazy(() => import('../pages/rapor/print/ReportPrintPage'))
const PklPrintPage = lazy(() => import('../pages/rapor/print/PklPrintPage'))
const LegerPrintPage = lazy(() => import('../pages/rapor/print/LegerPrintPage'))
const GraduationPrintPage = lazy(() => import('../pages/rapor/print/GraduationPrintPage'))
const BukuIndukPrintPage = lazy(() => import('../pages/rapor/print/BukuIndukPrintPage'))
const SessionsPage = lazy(() => import('../pages/SessionsPage'))
const TimetablePage = lazy(() => import('../pages/TimetablePage'))
const AssessmentEditorPage = lazy(() => import('../pages/guru/AssessmentEditorPage'))
const ProctoringPage = lazy(() => import('../pages/ProctoringPage'))
const ExamSchedulePage = lazy(() => import('../pages/admin/ExamSchedulePage'))
const QuestionRecapPage = lazy(() => import('../pages/admin/QuestionRecapPage'))
const ExamParticipationPage = lazy(() => import('../pages/admin/ExamParticipationPage'))
const QuestionBankPage = lazy(() => import('../pages/admin/QuestionBankPage'))
const QuestionBankDetailPage = lazy(() => import('../pages/admin/QuestionBankDetailPage'))
const QuestionBankPrintPage = lazy(() => import('../pages/admin/QuestionBankPrintPage'))
const ExamRecapPrintPage = lazy(() => import('../pages/admin/ExamRecapPrintPage'))
const RemedialListPrintPage = lazy(() => import('../pages/admin/RemedialListPrintPage'))
const ExamDocumentsPrintPage = lazy(() => import('../pages/admin/ExamDocumentsPrintPage'))
const TeacherAssessmentsPage = lazy(() => import('../pages/guru/TeacherAssessmentsPage'))
const SasGuidePage = lazy(() => import('../pages/guru/SasGuidePage'))
const StudentAssessmentPage = lazy(() => import('../pages/siswa/StudentAssessmentPage'))
const StudentAssessmentsPage = lazy(() => import('../pages/siswa/StudentAssessmentsPage'))
const ProfilePage = lazy(() => import('../pages/ProfilePage'))
const MySubjectsPage = lazy(() => import('../pages/siswa/MySubjectsPage'))
const StudentDashboard = lazy(() => import('../pages/siswa/StudentDashboard'))
const StudentLive = lazy(() => import('../pages/home/live/StudentLive'))
const StudentGradesPage = lazy(() => import('../pages/siswa/StudentGradesPage'))
const StudentMaterialsPage = lazy(() => import('../pages/siswa/StudentMaterialsPage'))
const StudentMediaPage = lazy(() => import('../pages/siswa/StudentMediaPage'))
const StudentSubjectPage = lazy(() => import('../pages/siswa/StudentSubjectPage'))
const StudentTaskPage = lazy(() => import('../pages/siswa/StudentTaskPage'))
const StudentTasksPage = lazy(() => import('../pages/siswa/StudentTasksPage'))

// Beranda /admin: admin yayasan di mode yayasan melihat ringkasan semua sekolah; admin sekolah
// (dan admin yayasan yang sedang membuka sebuah sekolah) melihat Beranda sekolah itu.
function AdminHome() {
  const { user, school } = useAuth()
  // Mode Admin sebagian: angka & pintasan Beranda admin menuju halaman yang belum tentu boleh dibuka.
  if (user.modules) return <GrantedHome />
  return user.role === ROLES.FOUNDATION && !school ? (
    <FoundationDashboard />
  ) : (
    <HomeSwitch classic={<AdminDashboard />} interactive={<AdminLive />} />
  )
}

// Halaman data satu sekolah. Admin yayasan yang belum membuka sekolah diarahkan ke Beranda.
function SchoolRoute() {
  const { user, school } = useAuth()
  if (user.role === ROLES.FOUNDATION && !school) return <Navigate to="/admin" replace />
  return <Outlet />
}

// Mode Admin: halaman yang tidak dicentang di Hak Akses dialihkan ke Beranda (backend tetap memeriksa).
function GrantedRoute() {
  const { user } = useAuth()
  const { pathname } = useLocation()
  return canOpen(pathname, user.modules) ? <Outlet /> : <Navigate to="/admin" replace />
}

// Tidak ikut "Semua fitur admin", jadi diperiksa terpisah dari GrantedRoute.
function ImpersonateAccess() {
  const { user } = useAuth()
  return user.can_impersonate ? <ImpersonatePage /> : <Navigate to="/admin" replace />
}

function HomeRedirect() {
  const { user, initializing } = useAuth()
  if (initializing) return <FullPageSpinner />
  return <Navigate to={user ? ROLE_HOME[user.role] : '/login'} replace />
}

export default function AppRoutes() {
  return (
    <Suspense fallback={<FullPageSpinner />}>
      <Routes>
        <Route path="/" element={<HomeRedirect />} />
        <Route path="/login" element={<LoginPage />} />
        {/* verifikasi keaslian dokumen rapor: publik, tanpa login (RPT-H11) */}
        <Route path="/verifikasi" element={<VerifyDocumentPage />} />
        <Route path="/verifikasi/:code" element={<VerifyDocumentPage />} />

        <Route element={<ProtectedRoute />}>
          {/* Halaman cetak tanpa header & menu agar hasil cetaknya bersih. */}
          <Route element={<ProtectedRoute roles={[...ADMIN_ROLES, ROLES.TEACHER]} />}>
            <Route element={<SchoolRoute />}>
              <Route path="cetak/kartu-ujian/:id" element={<ExamCardsPrintPage />} />
              <Route path="cetak/kartu-qr" element={<QrCardsPrintPage />} />
              <Route path="cetak/monitoring" element={<MonitoringPrintPage />} />
              <Route path="cetak/surat/:id" element={<LetterPrintPage />} />
              <Route path="cetak/rekap-ujian" element={<ExamRecapPrintPage />} />
              <Route path="cetak/daftar-remedial" element={<RemedialListPrintPage />} />
              <Route path="cetak/dokumen-ujian" element={<ExamDocumentsPrintPage />} />
              <Route path="cetak/rapor/:id" element={<ReportPrintPage />} />
              <Route path="cetak/rapor-pkl/:id" element={<PklPrintPage />} />
              <Route path="cetak/leger/:id" element={<LegerPrintPage />} />
              {['transkrip-rapor', 'transkrip-nilai', 'skl', 'hasil-belajar'].map((kind) => (
                <Route
                  key={kind}
                  path={`cetak/${kind}/:id`}
                  element={<GraduationPrintPage kind={kind} />}
                />
              ))}
              <Route
                path="cetak/buku-induk/:id"
                element={<BukuIndukPrintPage kind="buku-induk" />}
              />
              <Route
                path="cetak/cover-buku-induk/:id"
                element={<BukuIndukPrintPage kind="cover" />}
              />
              <Route path="cetak/bank-soal/:id" element={<QuestionBankPrintPage />} />
            </Route>
          </Route>
          <Route element={<ProtectedRoute roles={ADMIN_ROLES} />}>
            <Route element={<SchoolRoute />}>
              <Route path="cetak/kartu-akun" element={<AccountCardsPrintPage />} />
            </Route>
          </Route>
          <Route element={<ProtectedRoute roles={[ROLES.STUDENT]} />}>
            <Route path="cetak/rapor-saya" element={<MyReportPrintPage />} />
          </Route>
          <Route element={<SchoolRoute />}>
            <Route path="cetak/ringkasan-media/:id" element={<MediaSummaryPrintPage />} />
          </Route>
          {/* Mode presentasi kelas (TV): layar penuh tanpa header & menu. */}
          <Route element={<ProtectedRoute roles={[...ADMIN_ROLES, ROLES.TEACHER]} />}>
            <Route element={<SchoolRoute />}>
              <Route path="presentasi/materi/:id" element={<MaterialPresentationPage />} />
              <Route path="presentasi/media/:id" element={<MediaPresentationPage />} />
            </Route>
          </Route>
          {/* Kuis Kartu QR: layar TV & pemindai HP guru (admin hanya melihat lewat API). */}
          <Route element={<ProtectedRoute roles={[ROLES.TEACHER]} />}>
            <Route path="kuis-qr/:id/layar" element={<QrQuizScreenPage />} />
            <Route path="kuis-qr/:id/pindai" element={<QrQuizScanPage />} />
          </Route>
          {/* Buku panduan digital: semua peran, bukunya disaring di guides.js. */}
          <Route path="buku-panduan/:id" element={<BookReaderPage />} />
          <Route element={<DashboardLayout />}>
            <Route element={<GrantedRoute />}>
              <Route path="admin" element={<ProtectedRoute roles={ADMIN_ROLES} />}>
                <Route index element={<AdminHome />} />
                <Route path="identitas" element={<BrandingPage />} />
                <Route path="panduan" element={<GuidePage />} />
                {/* Mode Super Admin = Pustaka Media global; di sekolah = media sekolah itu. */}
                <Route path="media-interaktif" element={<MediaLibraryPage />} />
                <Route path="media-interaktif/:id" element={<MediaStudioPage />} />
                <Route element={<SchoolRoute />}>
                  <Route path="pengguna" element={<UsersPage />} />
                  <Route path="kelas" element={<ClassroomsPage />} />
                  <Route path="kelas/:id" element={<ClassroomDetailPage />} />
                  <Route path="mapel" element={<SubjectsPage />} />
                  <Route path="pengampu" element={<AssignmentsPage />} />
                  <Route path="jadwal" element={<TimetablePage />} />
                  <Route path="laporan" element={<ReportPage />} />
                  <Route path="statistik" element={<StatisticsPage />} />
                  <Route path="presensi" element={<AttendanceReportPage />} />
                  <Route path="pembayaran" element={<PaymentsPage />} />
                  <Route path="ujian" element={<ExamsPage />} />
                  <Route path="ujian/:id" element={<ExamEventPage />} />
                  <Route path="jadwal-ujian" element={<ExamSchedulePage />} />
                  <Route path="rekap-soal" element={<QuestionRecapPage />} />
                  <Route path="rekap-peserta-ujian" element={<ExamParticipationPage />} />
                  <Route path="bank-soal" element={<QuestionBankPage />} />
                  <Route path="bank-soal/:id" element={<QuestionBankDetailPage />} />
                  <Route path="pengawasan" element={<ProctoringPage base="/admin/pengawasan" />} />
                  <Route
                    path="pengawasan/:id"
                    element={<ProctoringPage base="/admin/pengawasan" />}
                  />
                  <Route path="tahun-ajaran" element={<PromotionPage />} />
                  <Route path="pengaturan-pembelajaran" element={<LearningSettingsPage />} />
                  <Route path="media/:id" element={<MediaPlayerPage />} />
                  <Route path="media/:id/laporan" element={<MediaReportPage />} />
                </Route>
                <Route path="masuk-sebagai" element={<ImpersonateAccess />} />
                <Route element={<ProtectedRoute roles={[ROLES.FOUNDATION]} />}>
                  <Route path="sekolah" element={<SchoolsPage />} />
                  <Route element={<SchoolRoute />}>
                    <Route path="hak-akses" element={<AccessPage />} />
                  </Route>
                </Route>
              </Route>

              <Route path="guru" element={<ProtectedRoute roles={[ROLES.TEACHER]} />}>
                <Route path="panduan" element={<GuidePage />} />
                <Route
                  index
                  element={
                    <HomeSwitch classic={<TeacherDashboard />} interactive={<TeacherLive />} />
                  }
                />
                <Route path="kelas" element={<MyClassesPage />} />
                <Route path="kelas/:id" element={<TeacherClassPage />} />
                <Route path="kelas/:id/penilaian" element={<DirectGradingPage />} />
                <Route path="kelas/:id/presentasi" element={<ClassPresentationPage />} />
                <Route path="kelas/:id/kuis-qr" element={<QrQuizPage />} />
                <Route path="materi" element={<TeacherMaterialsPage />} />
                <Route path="tugas" element={<TeacherTasksPage />} />
                <Route path="tugas/:id" element={<TeacherTaskPage />} />
                <Route path="asesmen" element={<TeacherAssessmentsPage />} />
                <Route path="panduan-sas" element={<SasGuidePage />} />
                <Route path="asesmen/:id" element={<AssessmentEditorPage />} />
                <Route path="pengawasan" element={<ProctoringPage base="/guru/pengawasan" />} />
                <Route path="jadwal-ujian" element={<ExamSchedulePage />} />
                <Route path="rekap-soal" element={<QuestionRecapPage />} />
                <Route path="rekap-peserta-ujian" element={<ExamParticipationPage />} />
                <Route path="bank-soal" element={<QuestionBankPage />} />
                <Route path="bank-soal/:id" element={<QuestionBankDetailPage />} />
                <Route path="pengawasan/:id" element={<ProctoringPage base="/guru/pengawasan" />} />
                <Route path="media/:id" element={<MediaPlayerPage />} />
                <Route path="media/:id/laporan" element={<MediaReportPage />} />
                <Route path="media-interaktif" element={<MediaLibraryPage />} />
                <Route path="media-interaktif/:id" element={<MediaStudioPage />} />
                <Route path="jadwal" element={<TimetablePage />} />
                <Route path="sesi" element={<SessionsPage />} />
                <Route path="laporan" element={<ReportPage />} />
                <Route path="presensi" element={<AttendanceReportPage />} />
                <Route path="ujian" element={<ExamsPage />} />
                <Route path="ujian/:id" element={<ExamEventPage />} />
              </Route>

              <Route path="siswa" element={<ProtectedRoute roles={[ROLES.STUDENT]} />}>
                <Route path="panduan" element={<GuidePage />} />
                <Route
                  index
                  element={
                    <HomeSwitch classic={<StudentDashboard />} interactive={<StudentLive />} />
                  }
                />
                <Route path="mapel" element={<MySubjectsPage />} />
                <Route path="mapel/:id" element={<StudentSubjectPage />} />
                <Route path="materi" element={<StudentMaterialsPage />} />
                <Route path="media" element={<StudentMediaPage />} />
                <Route path="tugas" element={<StudentTasksPage />} />
                <Route path="tugas/:id" element={<StudentTaskPage />} />
                <Route path="nilai" element={<StudentGradesPage />} />
                <Route path="asesmen" element={<StudentAssessmentsPage />} />
                <Route path="asesmen/:id" element={<StudentAssessmentPage />} />
                <Route path="media/:id" element={<MediaPlayerPage />} />
                <Route path="jadwal" element={<TimetablePage />} />
                <Route path="sesi" element={<SessionsPage />} />
                <Route path="presensi" element={<StudentAttendancePage />} />
                <Route path="rapor" element={<MyReportsPage />} />
              </Route>

              <Route path="profil" element={<ProfilePage />} />
              {/* Halaman bersama semua peran (isi & hak akses menyesuaikan peran). */}
              <Route element={<SchoolRoute />}>
                <Route path="pengumuman" element={<AnnouncementsPage />} />
              </Route>
              <Route path="obrolan" element={<ChatPage />} />
              {/* Monitoring guru: pimpinan (akun admin/guru berjabatan); hak akses dicek backend. */}
              <Route element={<ProtectedRoute roles={[...ADMIN_ROLES, ROLES.TEACHER]} />}>
                <Route element={<SchoolRoute />}>
                  <Route path="monitoring" element={<MonitoringPage />} />
                  <Route path="surat" element={<MyLettersPage />} />
                  {/* Rapor & Buku Induk: admin & guru; fitur `rapor` + hak akses dicek backend. */}
                  <Route path="rapor" element={<RaporPage />} />
                  <Route path="buku-induk" element={<BukuIndukPage />} />
                </Route>
              </Route>
            </Route>
          </Route>
        </Route>

        <Route path="*" element={<NotFoundPage />} />
      </Routes>
    </Suspense>
  )
}
