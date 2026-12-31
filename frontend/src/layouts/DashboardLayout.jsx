import { Suspense } from 'react'
import { Link, Outlet, useLocation } from 'react-router-dom'
import { examCommitteeApi } from '../api/exams'
import { lettersApi, monitoringApi } from '../api/monitoring'
import { schoolSettingsApi } from '../api/schoolSettings'
import AnnouncementPopup from '../components/AnnouncementPopup'
import ChatToasts from '../components/ChatToasts'
import ErrorBoundary from '../components/ErrorBoundary'
import Spinner from '../components/Spinner'
import useAppearance from '../hooks/useAppearance'
import useAuth from '../hooks/useAuth'
import useChatNotifications from '../hooks/useChatNotifications'
import useFetch from '../hooks/useFetch'
import { SettingsContext } from '../context/settings-context'
import { ROLES } from '../utils/constants'
import { filterNavByModules } from '../utils/access'
import { filterNavByFeatures } from '../utils/settings'
import ImpersonationBanner from './ImpersonationBanner'
import { navigationFor } from './navigation'
import SidebarLayout from './SidebarLayout'

// Sekolah dikirim lewat header X-School; params useFetch hanya pemicu muat ulang.
const loadEffectiveSettings = () => schoolSettingsApi.effective()
// Izin menu Monitoring; hanya ditanyakan jika fiturnya menyala (fitur mati = tanpa request baru).
const loadMonitoringAccess = ({ enabled }) =>
  enabled ? monitoringApi.access().catch(() => null) : Promise.resolve(null)
// Izin menu panitia ujian (guru yang ditunjuk admin). Admin tidak perlu bertanya: selalu panitia.
const loadCommitteeAccess = ({ enabled }) =>
  enabled ? examCommitteeApi.access().catch(() => null) : Promise.resolve(null)
// Jumlah surat teguran yang belum dibaca guru (badge menu Surat Saya).
const loadUnreadLetters = ({ enabled }) =>
  enabled ? lettersApi.unreadCount().catch(() => null) : Promise.resolve(null)

// Akun yang belum terdaftar di sekolah mana pun tidak punya data untuk ditampilkan.
function NoSchoolNotice({ role }) {
  return (
    <div className="mt-4 rounded-xl bg-amber-50 p-4 text-sm text-amber-800 ring-1 ring-amber-200">
      {role === ROLES.FOUNDATION ? (
        <>
          Belum ada sekolah aktif.{' '}
          <Link to="/admin/sekolah" className="font-semibold underline">
            Tambahkan sekolah
          </Link>{' '}
          terlebih dahulu.
        </>
      ) : (
        'Akun Anda belum terdaftar di sekolah mana pun. Hubungi admin sekolah.'
      )}
    </div>
  )
}

// Tata letak semua halaman setelah login (Super Admin, admin, guru, siswa): sidebar di kiri
// (di HP menjadi menu ☰) dan bar atas putih. Menu per peran diatur di navigation.js.
export default function DashboardLayout() {
  const { user, school, schools } = useAuth()
  // Super Admin tanpa sekolah terbuka = mode Super Admin (normal), kecuali belum ada sekolah sama sekali.
  const showNoSchool = !school && (user.role !== ROLES.FOUNDATION || schools.length === 0)
  const location = useLocation()
  // Pengaturan pembelajaran & saklar fitur sekolah aktif (useSetting / useFeature). Dimuat ulang
  // saat pindah sekolah; gagal dimuat = fitur baru dianggap mati (aplikasi tetap seperti biasa).
  const settings = useFetch(loadEffectiveSettings, { school: school?.id ?? null, user: user.id })
  useAppearance(
    school?.id,
    settings.data?.values?.['tampilan.gaya'],
    settings.data?.values?.['tampilan.huruf'],
  )
  const features = settings.data?.features
  const monitoring = useFetch(loadMonitoringAccess, {
    enabled: Boolean(features?.monitoring),
    school: school?.id ?? null,
    user: user.id,
  })
  const committee = useFetch(loadCommitteeAccess, {
    enabled: user.role === ROLES.TEACHER && Boolean(school),
    school: school?.id ?? null,
    user: user.id,
  })
  const access = {
    monitoring: Boolean(monitoring.data?.allowed),
    committee: Boolean(committee.data?.allowed),
  }
  const unreadLetters = useFetch(loadUnreadLetters, {
    enabled: Boolean(features?.monitoring) && user.role === ROLES.TEACHER,
    school: school?.id ?? null,
    user: user.id,
    path: location.pathname,
  })
  const nav = filterNavByModules(
    filterNavByFeatures(navigationFor(user.role, school), features, {
      ...access,
      impersonate: user.can_impersonate,
    }),
    user.modules,
  )
  // Pesan obrolan baru: badge menu, isi lonceng, dan pemberitahuan melayang. Di Ruang Obrolan
  // sendiri pemberitahuan melayang tidak perlu (daftar percakapan sudah terlihat).
  const chat = useChatNotifications({ showToasts: location.pathname !== '/obrolan' })

  // key = user + sekolah aktif: saat pindah sekolah, ganti mode, atau Super Admin masuk ke akun lain, semua
  // isi halaman dipasang ulang sehingga data dimuat ulang (tidak ada data lama yang tertinggal).
  const layoutKey = `${user.id}-${user.role}-${school?.id ?? 'none'}`
  const settingsValue = {
    values: settings.data?.values ?? {},
    features: features ?? {},
    reload: settings.reload,
    ready: Boolean(settings.data || settings.error), // dipakai HomeSwitch (gaya Beranda)
    nav, // dipakai "Mau ke mana?" di Beranda
  }
  return (
    <SettingsContext.Provider value={settingsValue}>
      <div key={layoutKey}>
        <SidebarLayout
          banner={<ImpersonationBanner />}
          nav={nav}
          badges={{ chat: chat.unread, letters: unreadLetters.data?.count ?? 0 }}
          chat={chat.conversations}
          notice={showNoSchool && <NoSchoolNotice role={user.role} />}
        >
          {/* key: error di satu halaman tidak terbawa saat pindah halaman. */}
          <ErrorBoundary key={location.pathname}>
            {/* Sidebar & bar atas tetap tampil selama kode halaman berikutnya diunduh. */}
            <Suspense
              fallback={
                <div className="py-16 text-center text-brand-600">
                  <Spinner className="size-8" />
                </div>
              }
            >
              <Outlet />
            </Suspense>
          </ErrorBoundary>
        </SidebarLayout>
        <ChatToasts toasts={chat.toasts} onDismiss={chat.dismiss} />
        {user.role === ROLES.STUDENT && school && <AnnouncementPopup />}
      </div>
    </SettingsContext.Provider>
  )
}
