import { ChevronDown, ChevronRight, LogOut, Menu, Search, X } from 'lucide-react'
import { useEffect, useId, useState } from 'react'
import { Link, useLocation, useNavigate } from 'react-router-dom'
import SchoolLogo from '../components/brand/SchoolLogo'
import { SoonBadge } from '../components/Dropdown'
import useAuth from '../hooks/useAuth'
import useBranding from '../hooks/useBranding'
import { ROLE_HOME } from '../utils/constants'
import { activeMenu, countMenu, groupBadge, searchMenu } from '../utils/menu'
import { MENU_COLORS } from '../utils/menuColors'
import { LanguageMenu, NotificationBell, UserMenu } from './HeaderMenus'
import ModeSwitcher from './ModeSwitcher'
import SchoolSwitcher from './SchoolSwitcher'

/**
 * Tata letak semua peran: sidebar hijau tua di kiri (Beranda, kelompok menu yang bisa dilipat,
 * lalu Profil & Keluar), bar atas putih berisi penunjuk halaman, pilihan sekolah, lonceng, pilihan
 * bahasa, dan menu akun. Di layar < lg sidebar dibuka sebagai laci lewat tombol hamburger.
 */

// Menu sebanyak ini atau kurang (mis. siswa) selalu terbuka semua dan tidak butuh pencarian.
const SHORT_MENU = 12

function CountBadge({ count }) {
  if (!count) return null
  return (
    <span
      className="flex h-5 min-w-5 items-center justify-center rounded-full bg-red-500 px-1 text-[11px] font-bold text-white"
      aria-label={`${count} pesan belum dibaca`}
    >
      {count > 99 ? '99+' : count}
    </span>
  )
}

const ITEM_CLASS =
  'flex w-full items-center gap-3 rounded-lg px-3 py-2.5 text-left text-sm font-semibold transition focus-visible:outline-2 focus-visible:-outline-offset-2 focus-visible:outline-white ringan:focus-visible:outline-brand-600'

function SidebarItem({ item, active, badges, onNavigate }) {
  const Icon = item.icon
  if (item.soon) {
    return (
      <span
        aria-disabled="true"
        title="Segera hadir"
        className={`${ITEM_CLASS} cursor-not-allowed text-white/40 ringan:text-slate-400`}
      >
        <Icon className="size-[18px] shrink-0" aria-hidden="true" />
        <span className="flex-1">{item.label}</span>
        <SoonBadge light />
      </span>
    )
  }
  return (
    <Link
      to={item.to}
      aria-current={active ? 'page' : undefined}
      onClick={onNavigate}
      className={`${ITEM_CLASS} ${
        active
          ? 'bg-sas-gold text-sas-ink shadow-sm ringan:bg-brand-50 ringan:text-brand-700 ringan:shadow-none'
          : 'text-white/85 hover:bg-white/10 hover:text-white ringan:font-medium ringan:text-slate-700 ringan:hover:bg-slate-100 ringan:hover:text-slate-900'
      }`}
    >
      <Icon className="size-[18px] shrink-0" aria-hidden="true" />
      <span className="flex-1">{item.label}</span>
      <CountBadge count={badges[item.badge]} />
    </Link>
  )
}

function SidebarGroup({ group, open, onToggle, activeItem, badges, onNavigate }) {
  const Icon = group.icon
  const listId = useId()
  return (
    <li>
      <button
        type="button"
        aria-expanded={open}
        aria-controls={listId}
        onClick={onToggle}
        className={`${ITEM_CLASS} text-white hover:bg-white/10 ringan:text-slate-800 ringan:hover:bg-slate-100`}
      >
        <span
          className={`flex size-8 shrink-0 items-center justify-center rounded-lg text-white ringan:w-[18px] ringan:bg-transparent ringan:text-slate-500 ${MENU_COLORS[group.color].tile}`}
        >
          <Icon className="size-[18px]" aria-hidden="true" />
        </span>
        <span className="flex-1">{group.label}</span>
        {!open && <CountBadge count={groupBadge(group, badges)} />}
        <ChevronDown
          className={`size-4 shrink-0 text-brand-200 ringan:text-slate-500 motion-safe:transition-transform ${open ? 'rotate-180' : ''}`}
          aria-hidden="true"
        />
      </button>
      <ul
        id={listId}
        hidden={!open}
        className="mt-1 mb-2 ml-7 space-y-0.5 border-l border-white/15 pl-2 ringan:ml-5 ringan:border-slate-200"
      >
        {group.items.map((item) => (
          <li key={item.label}>
            <SidebarItem
              item={item}
              active={item === activeItem}
              badges={badges}
              onNavigate={onNavigate}
            />
          </li>
        ))}
      </ul>
    </li>
  )
}

function Sidebar({ nav, badges, onNavigate, inDrawer = false }) {
  const { user, logout } = useAuth()
  const { branding } = useBranding()
  const navigate = useNavigate()
  const { pathname } = useLocation()
  const [search, setSearch] = useState('')
  // Pilihan buka/lipat pengguna; tanpa pilihan, yang terbuka hanya kelompok halaman aktif.
  const [toggled, setToggled] = useState({})
  const current = activeMenu(nav, pathname)
  const isShort = countMenu(nav) <= SHORT_MENU
  const isOpen = (group) => toggled[group.id] ?? (isShort || group.id === current?.group.id)
  const results = searchMenu(nav, search)
  const handleNavigate = () => {
    setSearch('')
    onNavigate?.()
  }

  const handleLogout = async () => {
    await logout()
    navigate('/login', { replace: true })
  }

  return (
    <div className="flex h-full flex-col bg-brand-900 text-white ringan:bg-white ringan:text-slate-700 ringan:shadow-[1px_0_0_var(--color-slate-200)]">
      <Link
        to={ROLE_HOME[user.role]}
        onClick={onNavigate}
        // Di laci HP, ruang kanan dikosongkan untuk tombol tutup agar tidak menimpa nama sekolah.
        className={`flex items-center gap-3 py-5 pl-5 ringan:mb-3 ringan:h-16 ringan:shrink-0 ringan:bg-brand-900 ringan:py-0 ringan:text-white ${inDrawer ? 'pr-12' : 'pr-5'}`}
      >
        <SchoolLogo className="size-11 shrink-0 ringan:size-10" />
        <span className="min-w-0">
          <span className="block truncate text-lg leading-tight font-extrabold">
            {branding.school_name}
          </span>
          <span className="block truncate text-xs text-brand-200">{branding.slogan}</span>
        </span>
      </Link>

      {!isShort && (
        <div className="relative mx-3 mb-3">
          <Search
            className="pointer-events-none absolute top-1/2 left-3 size-4 -translate-y-1/2 text-brand-200 ringan:text-slate-500"
            aria-hidden="true"
          />
          <input
            type="search"
            value={search}
            onChange={(event) => setSearch(event.target.value)}
            onKeyDown={(event) => {
              if (event.key === 'Enter' && results[0]?.item.to) {
                navigate(results[0].item.to)
                handleNavigate()
              }
            }}
            placeholder="Cari menu..."
            aria-label="Cari menu"
            className="w-full rounded-lg border-0 bg-white/10 py-2 pr-3 pl-9 text-base text-white placeholder:text-brand-200 focus:bg-white/15 focus:ring-2 focus:ring-sas-gold focus:outline-none sm:text-sm ringan:bg-slate-100 ringan:text-slate-900 ringan:placeholder:text-slate-500 ringan:focus:bg-white ringan:focus:ring-brand-600"
          />
        </div>
      )}

      <nav
        aria-label="Menu utama"
        className="flex-1 overflow-y-auto px-3 pb-4 [scrollbar-color:rgb(255_255_255/0.25)_transparent] [scrollbar-width:thin] ringan:[scrollbar-color:var(--color-slate-300)_transparent]"
      >
        {search.trim() ? (
          <ul className="space-y-1">
            {results.map(({ group, item }) => (
              <li key={`${group.id}-${item.label}`}>
                <SidebarItem
                  item={item}
                  active={item === current?.item}
                  badges={badges}
                  onNavigate={handleNavigate}
                />
              </li>
            ))}
            {!results.length && (
              <li className="px-3 py-2 text-sm text-brand-200 ringan:text-slate-500">
                Menu tidak ditemukan.
              </li>
            )}
          </ul>
        ) : (
          <ul className="space-y-1">
            <li>
              <SidebarItem
                item={nav.home}
                active={pathname === nav.home.to}
                badges={badges}
                onNavigate={handleNavigate}
              />
            </li>
            {nav.groups.map((group) => (
              <SidebarGroup
                key={group.id}
                group={group}
                open={isOpen(group)}
                onToggle={() => setToggled({ ...toggled, [group.id]: !isOpen(group) })}
                activeItem={current?.item}
                badges={badges}
                onNavigate={handleNavigate}
              />
            ))}
          </ul>
        )}
      </nav>

      <div className="space-y-1 border-t border-white/10 p-3 ringan:border-slate-200">
        {nav.account.map((item) => (
          <SidebarItem
            key={item.label}
            item={item}
            active={pathname === item.to}
            badges={badges}
            onNavigate={handleNavigate}
          />
        ))}
        <button
          type="button"
          onClick={handleLogout}
          className="flex w-full items-center gap-3 rounded-lg px-3 py-2.5 text-sm font-semibold text-white/85 transition hover:bg-white/10 hover:text-white ringan:font-medium ringan:text-slate-700 ringan:hover:bg-slate-100 ringan:hover:text-slate-900"
        >
          <LogOut className="size-[18px]" aria-hidden="true" />
          Keluar
        </button>
      </div>
    </div>
  )
}

// Penunjuk halaman di bar atas (layar lebar): Kelompok > Halaman.
function CurrentPage({ nav }) {
  const { pathname } = useLocation()
  const current = activeMenu(nav, pathname)
  if (!current) return null
  return (
    <p className="hidden min-w-0 items-center gap-1.5 text-sm xl:flex">
      <span className="shrink-0 text-slate-500 ringan:text-white/80">{current.group.label}</span>
      <ChevronRight
        className="size-4 shrink-0 text-slate-400 ringan:text-white/70"
        aria-hidden="true"
      />
      <span className="truncate font-semibold text-slate-800 ringan:text-white">
        {current.item.label}
      </span>
    </p>
  )
}

export default function SidebarLayout({ nav, badges, chat, banner, notice, children }) {
  const [menuOpen, setMenuOpen] = useState(false)

  // Laci terbuka: tombol Escape menutupnya dan halaman di belakangnya tidak ikut tergulir.
  useEffect(() => {
    if (!menuOpen) return undefined
    const onKeyDown = (event) => {
      if (event.key === 'Escape') setMenuOpen(false)
    }
    const previousOverflow = document.body.style.overflow
    document.body.style.overflow = 'hidden'
    document.addEventListener('keydown', onKeyDown)
    return () => {
      document.body.style.overflow = previousOverflow
      document.removeEventListener('keydown', onKeyDown)
    }
  }, [menuOpen])

  return (
    <div className="min-h-screen bg-surface lg:pl-72">
      <aside className="fixed inset-y-0 left-0 z-30 hidden w-72 lg:block">
        <Sidebar nav={nav} badges={badges} />
      </aside>

      {menuOpen && (
        <div
          className="fixed inset-0 z-50 lg:hidden"
          role="dialog"
          aria-modal="true"
          aria-label="Menu"
        >
          <div
            className="absolute inset-0 bg-slate-900/40"
            onClick={() => setMenuOpen(false)}
            aria-hidden="true"
          />
          <div className="relative h-full w-72 max-w-[85vw] shadow-xl">
            <Sidebar nav={nav} badges={badges} onNavigate={() => setMenuOpen(false)} inDrawer />
            <button
              type="button"
              onClick={() => setMenuOpen(false)}
              aria-label="Tutup menu"
              autoFocus
              className="absolute top-3 right-3 rounded-lg p-1.5 text-white/70 hover:bg-white/10 hover:text-white"
            >
              <X className="size-5" aria-hidden="true" />
            </button>
          </div>
        </div>
      )}

      {banner}
      <header className="sticky top-0 z-20 border-b border-slate-200 bg-white ringan:border-transparent ringan:bg-brand-700 ringan:shadow-md">
        <div className="flex h-16 items-center gap-3 px-4 sm:px-8">
          <button
            type="button"
            className="relative -ml-2 rounded-lg p-2 text-slate-600 hover:bg-slate-100 lg:hidden ringan:text-white ringan:hover:bg-white/15"
            onClick={() => setMenuOpen(true)}
            aria-label="Buka menu"
          >
            <Menu className="size-6" aria-hidden="true" />
            {badges.chat > 0 && (
              <span className="absolute top-1.5 right-1.5 size-2.5 rounded-full bg-red-500 ring-2 ring-white ringan:ring-brand-700" />
            )}
          </button>
          <SchoolSwitcher />
          <ModeSwitcher />
          <CurrentPage nav={nav} />
          <div className="ml-auto flex items-center gap-1 sm:gap-2">
            <NotificationBell chat={chat} />
            <LanguageMenu />
            <UserMenu />
          </div>
        </div>
      </header>

      <div className="px-4 sm:px-8">
        {notice}
        <main className="mx-auto max-w-7xl py-6 sm:py-8">{children}</main>
      </div>
    </div>
  )
}
