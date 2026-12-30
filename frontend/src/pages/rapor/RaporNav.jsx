import {
  ChartNoAxesCombined,
  ClipboardCheck,
  FileBadge,
  FileUser,
  Gauge,
  GraduationCap,
  Handshake,
  ListChecks,
  NotebookPen,
  Settings2,
  ShieldCheck,
  Table2,
  TrendingUp,
  UserCheck,
} from 'lucide-react'
import { useEffect, useRef } from 'react'

// Menu modul Rapor (RPT-B07): semua bagian terlihat sekaligus, dikelompokkan menurut urutan kerja. Di HP digulir ke
// samping. Alamat ?tab= tidak berubah.
const GROUPS = [
  {
    title: 'Isi',
    items: [
      { id: 'progres', label: 'Dasbor Progres', icon: Gauge },
      { id: 'pengumpulan', label: 'Pengumpulan Nilai', icon: ListChecks },
      { id: 'progres-wali', label: 'Progres Wali Kelas', icon: UserCheck },
      { id: 'nilai', label: 'Nilai', icon: NotebookPen },
      { id: 'wali-kelas', label: 'Wali Kelas', icon: ClipboardCheck },
      { id: 'pkl', label: 'PKL', icon: Handshake },
    ],
  },
  {
    title: 'Periksa & sahkan',
    items: [
      { id: 'siswa', label: 'Rapor Siswa', icon: FileUser },
      { id: 'leger', label: 'Leger', icon: Table2 },
      { id: 'analisis', label: 'Analisis & Remedial', icon: ChartNoAxesCombined },
      { id: 'status', label: 'Status & Validasi', icon: ShieldCheck },
      { id: 'dokumen', label: 'Dokumen Terbit', icon: FileBadge },
    ],
  },
  {
    title: 'Akhir tahun',
    items: [
      { id: 'kenaikan', label: 'Kenaikan Kelas', icon: TrendingUp },
      { id: 'kelulusan', label: 'Kelulusan', icon: GraduationCap },
    ],
  },
  {
    title: 'Atur',
    items: [{ id: 'pengaturan', label: 'Pengaturan', icon: Settings2 }],
  },
]

export default function RaporNav({ tabs, active, onSelect }) {
  // Di HP menu digulir ke samping: bagian yang aktif dibawa ke tampilan.
  const bar = useRef(null)
  useEffect(() => {
    const button = bar.current?.querySelector('[aria-current=page]')
    if (button) bar.current.scrollLeft = button.offsetLeft - bar.current.offsetLeft - 16
  }, [active])
  const allowed = new Set(tabs.map((t) => t.id))
  return (
    <nav
      ref={bar}
      aria-label="Bagian Rapor"
      className="flex overflow-x-auto rounded-2xl bg-white p-1.5 shadow-sm ring-1 ring-slate-200 [scrollbar-width:none]"
    >
      {GROUPS.map((group, index) => (
        <div
          key={group.title}
          role="group"
          aria-label={group.title}
          className={`flex shrink-0 grow ${index ? 'ml-1.5 border-l border-slate-200 pl-1.5' : ''}`}
        >
          {group.items
            .filter((item) => allowed.has(item.id))
            .map(({ id, label, icon: Icon }) => (
              <button
                key={id}
                type="button"
                aria-current={active === id ? 'page' : undefined}
                onClick={() => onSelect(id)}
                className={`flex w-[4.9rem] grow flex-col items-center gap-1 rounded-xl px-1 py-2 text-center text-xs leading-tight font-semibold transition focus-visible:outline-2 focus-visible:-outline-offset-2 focus-visible:outline-brand-600 ${
                  active === id
                    ? 'bg-brand-600 text-white'
                    : 'text-slate-600 hover:bg-brand-50 hover:text-brand-800'
                }`}
              >
                <Icon className="size-5 shrink-0" aria-hidden="true" />
                <span className="flex min-h-7 items-center">{label}</span>
              </button>
            ))}
        </div>
      ))}
    </nav>
  )
}
