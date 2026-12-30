import { BookOpen, ClipboardCheck, House, Menu, UsersRound } from 'lucide-react'
import { useState } from 'react'
import { themeProps } from '../utils/theme'
import SchoolLogo from './brand/SchoolLogo'

const VIEWS = [
  { id: 'home', label: 'Beranda' },
  { id: 'login', label: 'Login' },
  { id: 'phone', label: 'HP' },
]
const MENU = [
  { icon: House, label: 'Beranda', active: true },
  { icon: UsersRound, label: 'Kelas' },
  { icon: BookOpen, label: 'Materi' },
  { icon: ClipboardCheck, label: 'Ujian' },
]

function Banner({ small = false }) {
  return (
    <div className="relative overflow-hidden rounded-lg bg-brand-600 p-3 text-white">
      {!small && (
        <span className="absolute -top-8 -right-6 size-20 rounded-full bg-accent/90" aria-hidden />
      )}
      <span
        className="absolute -bottom-10 left-1/2 size-20 rounded-full bg-brand-500"
        aria-hidden
      />
      <p className="relative text-sm font-bold">Halo, Ahmad!</p>
      <p className="relative text-[11px]">
        <span className="font-semibold text-accent-light">3 tugas</span> menunggu
      </p>
    </div>
  )
}

function Content({ small }) {
  return (
    <div className="space-y-2 p-3">
      <Banner small={small} />
      <div className={`grid gap-2 ${small ? '' : 'grid-cols-2'}`}>
        <div className="rounded-lg bg-white p-2 ring-1 ring-slate-200">
          <span className="rounded-full bg-brand-100 px-2 py-0.5 text-[10px] font-semibold text-brand-800">
            Materi baru
          </span>
          <p className="mt-1.5 text-[11px] font-medium text-brand-700 underline">Buka materi</p>
        </div>
        <div className="rounded-lg bg-white p-2 ring-1 ring-slate-200">
          <p className="text-[11px] text-slate-600">
            Nilai <b className="text-ok-700">90 (Lulus)</b>
          </p>
          <span className="mt-1.5 inline-block rounded-md bg-brand-600 px-2.5 py-1 text-[11px] font-semibold text-white">
            Kerjakan
          </span>
        </div>
      </div>
    </div>
  )
}

function Home({ name, logoSrc }) {
  return (
    <div className="flex h-full">
      <div className="w-32 shrink-0 space-y-1 bg-brand-900 p-2 text-[11px] text-brand-100">
        <div className="mb-2 flex items-center gap-1.5">
          <SchoolLogo className="size-6 shrink-0" src={logoSrc} />
          <span className="line-clamp-2 leading-tight font-bold text-white">{name}</span>
        </div>
        {MENU.map(({ icon: Icon, label, active }) => (
          <p
            key={label}
            className={`flex items-center gap-1.5 rounded-md px-2 py-1.5 ${active ? 'bg-sas-gold font-semibold text-sas-ink' : ''}`}
          >
            <Icon className="size-3.5" aria-hidden="true" /> {label}
          </p>
        ))}
      </div>
      <div className="min-w-0 flex-1 bg-surface">
        <Content />
      </div>
    </div>
  )
}

function Login({ name, logoSrc }) {
  return (
    <div className="grid h-full grid-cols-2">
      <div className="relative overflow-hidden bg-brand-600 p-3 text-white">
        <span className="absolute -top-8 -right-8 size-24 rounded-full bg-accent/90" aria-hidden />
        <span className="relative inline-flex rounded-lg bg-white p-1">
          <SchoolLogo className="size-7" src={logoSrc} />
        </span>
        <p className="relative mt-1 text-xs font-bold">{name}</p>
        <p className="relative mt-5 text-sm leading-tight font-extrabold">
          Belajar lebih mudah, <span className="text-accent-light">kapan saja</span>
        </p>
      </div>
      <div className="flex flex-col justify-center gap-2 bg-surface p-4" aria-hidden="true">
        <p className="text-xs font-bold text-slate-900">Selamat datang</p>
        <span className="h-6 rounded-md bg-white ring-2 ring-brand-600" />
        <span className="h-6 rounded-md bg-white ring-1 ring-slate-300" />
        <span className="rounded-md bg-brand-600 py-1 text-center text-[11px] font-semibold text-white">
          Masuk
        </span>
      </div>
    </div>
  )
}

function Phone({ name, logoSrc }) {
  return (
    <div className="flex h-full justify-center bg-slate-200 pt-3">
      <div className="w-44 overflow-hidden rounded-t-2xl border-4 border-b-0 border-slate-800 bg-surface">
        <div className="flex items-center gap-1.5 bg-white p-2 text-[10px] font-bold text-slate-900">
          <Menu className="size-3.5 shrink-0" aria-hidden="true" />
          <SchoolLogo className="size-5 shrink-0" src={logoSrc} />
          <span className="truncate">{name}</span>
        </div>
        <Content small />
      </div>
    </div>
  )
}

const SCREENS = { home: Home, login: Login, phone: Phone }

/** Pratinjau warna tema sebelum disimpan: Beranda, halaman login, dan tampilan HP. */
export default function ThemePreview({ theme, name, logoSrc }) {
  const [view, setView] = useState('home')
  const Screen = SCREENS[view]
  return (
    <div>
      <div className="mb-2 flex gap-1" role="group" aria-label="Pilih pratinjau">
        {VIEWS.map(({ id, label }) => (
          <button
            key={id}
            type="button"
            aria-pressed={view === id}
            onClick={() => setView(id)}
            className={`rounded-lg px-3 py-1.5 text-xs font-semibold ${view === id ? 'bg-slate-800 text-white' : 'bg-white text-slate-600 ring-1 ring-slate-200 hover:bg-slate-50'}`}
          >
            {label}
          </button>
        ))}
      </div>
      <div
        {...themeProps(theme)}
        className="h-56 overflow-hidden rounded-xl shadow-sm ring-1 ring-slate-200"
      >
        <Screen name={name || 'Nama sekolah'} logoSrc={logoSrc} />
      </div>
    </div>
  )
}
