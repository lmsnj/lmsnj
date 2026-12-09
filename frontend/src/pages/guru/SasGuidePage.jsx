import {
  ArrowLeft,
  ArrowRight,
  BookOpenCheck,
  CalendarClock,
  Check,
  ChevronDown,
  ClipboardPen,
  Clock,
  FileSpreadsheet,
  FileText,
  FileUp,
  FolderOpen,
  KeyRound,
  Languages,
  Maximize,
  MonitorSmartphone,
  MousePointerClick,
  PartyPopper,
  PlusCircle,
  RotateCcw,
  Send,
  ShieldCheck,
  Shuffle,
  Target,
  TriangleAlert,
  Unlock,
  ClipboardPaste,
  EyeOff,
  LogOut,
} from 'lucide-react'
import { useEffect, useMemo, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import PageHero, { HeroButton } from '../../components/PageHero'
import useAuth from '../../hooks/useAuth'
import {
  firstOpenStep,
  guideKey,
  guideProgress,
  loadChecks,
  saveChecks,
  stepDone,
  toggleCheck,
} from '../../utils/sasGuide'

// Langkah guru menyiapkan SAS. Nama tombol ditulis sama persis dengan yang tampil di aplikasi.
// `id` butir dipakai untuk menyimpan centang — jangan diubah agar progres guru tidak hilang.
const STEPS = [
  {
    icon: FolderOpen,
    title: 'Buka lembar SAS',
    summary: 'Lembar SAS setiap mapel yang Bapak/Ibu ampu sudah dibuatkan.',
    button: { label: 'Sumatif Akhir Semester (SAS)', icon: ClipboardPen, tone: 'menu' },
    items: [
      { id: 'open-menu', text: 'Klik menu “Sumatif Akhir Semester (SAS)” di sidebar.' },
      {
        id: 'open-sheet',
        text: 'Pilih lembar “SUMATIF AKHIR SEMESTER (SAS) - (nama mapel)” sesuai kelas yang diampu.',
      },
      {
        id: 'open-each',
        text: 'Mengampu mapel yang sama di beberapa kelas? Setiap kelas punya lembar sendiri — soal diunggah di setiap kelas.',
      },
    ],
  },
  {
    icon: FileUp,
    title: 'Unggah soal',
    summary: 'Ketik soal di template, lalu unggah sekaligus. Pilih cara yang paling nyaman.',
    button: { label: 'Impor Soal (Word / Excel)', icon: FileUp, tone: 'secondary' },
    methods: true,
    items: [
      { id: 'upload-open', text: 'Klik “Impor Soal (Word / Excel)” di halaman lembar SAS.' },
      {
        id: 'upload-file',
        text: 'Unduh template sesuai cara yang dipilih (lihat tab di atas), isi, lalu unggah.',
      },
      {
        id: 'upload-check',
        text: 'Klik “Periksa”. Soal bertanda merah diperbaiki dulu, lalu klik “Periksa” lagi.',
      },
      { id: 'upload-add', text: 'Tidak ada yang merah? Klik “Tambahkan … Soal”.' },
      {
        id: 'upload-review',
        text: 'Periksa kembali soal, kunci jawaban, dan gambar di daftar soal.',
      },
    ],
  },
  {
    icon: CalendarClock,
    title: 'Atur jadwal',
    summary: 'Sesuaikan tenggat dengan jadwal ujian mapel Bapak/Ibu.',
    button: { label: 'Ubah Info', icon: CalendarClock, tone: 'secondary' },
    items: [
      { id: 'schedule-open', text: 'Klik “Ubah Info”.' },
      {
        id: 'schedule-due',
        text: 'Tenggat: isi tanggal & jam selesai ujian sesuai jadwal SAS (saat ini masih 20 Des — mohon disesuaikan).',
      },
      { id: 'schedule-duration', text: 'Durasi: 90 menit (ubah bila perlu).' },
      {
        id: 'schedule-proctor',
        text: 'Guru pengawas: pilih guru yang menjaga ruangan (jika bukan Bapak/Ibu sendiri), lalu simpan.',
      },
    ],
  },
  {
    icon: Send,
    title: 'Terbitkan',
    summary: 'Lembar yang masih Draf TIDAK bisa dilihat siswa.',
    button: { label: 'Terbitkan', icon: Send, tone: 'primary' },
    items: [
      { id: 'publish-click', text: 'Klik “Terbitkan”.' },
      {
        id: 'publish-status',
        text: 'Pastikan status berubah menjadi “Terbit — terlihat oleh siswa”.',
      },
    ],
  },
]

const METHODS = [
  {
    id: 'word',
    label: 'Word',
    icon: FileText,
    badge: 'Disarankan',
    text: 'Klik “Unduh Template Word”, ketik soal mengikuti contoh, lalu unggah file .docx. Rumus Equation dan gambar ikut terbaca otomatis.',
  },
  {
    id: 'excel',
    label: 'Excel',
    icon: FileSpreadsheet,
    text: 'Klik “Unduh Template Excel”, isi satu soal per baris (jenis, soal, pilihan, kunci), lalu unggah. Gambar bisa disertakan dalam file ZIP.',
  },
  {
    id: 'text',
    label: 'Tempel Teks',
    icon: ClipboardPaste,
    text: 'Salin soal dari Word lalu tempel di kotak teks. Cocok untuk soal tanpa rumus dan gambar.',
  },
  {
    id: 'arab',
    label: 'Bahasa Arab',
    icon: Languages,
    text: 'Gunakan “Template Bahasa Arab”: pilihan أ ب ج د, nomor Arab, dan soal bergambar sudah disiapkan contohnya.',
  },
]

const PRESETS = [
  { icon: KeyRound, text: 'Wajib token kartu ujian SAS' },
  { icon: Shuffle, text: 'Soal & pilihan diacak per siswa' },
  { icon: MonitorSmartphone, text: 'Terkunci di satu perangkat' },
  { icon: Maximize, text: 'Wajib layar penuh (laptop/PC)' },
  { icon: LogOut, text: 'Terkumpul otomatis setelah 3× keluar halaman' },
  { icon: EyeOff, text: 'Kunci jawaban tidak ditampilkan' },
  { icon: Target, text: 'KKM 75' },
  { icon: Clock, text: 'Durasi 90 menit' },
]

const FAQ = [
  {
    question: 'Siswa terkumpul otomatis karena tidak sengaja keluar halaman',
    answer:
      'Buka menu “Pengawasan Ujian”, klik tombol titik tiga (⋮) di kartu siswa itu, lalu pilih “Buka kembali”. Jawabannya tetap ada.',
    button: { label: 'Buka kembali', icon: Unlock },
  },
  {
    question: 'Waktu ujian kurang',
    answer:
      'Di “Pengawasan Ujian”, klik ⋮ di kartu siswa lalu “Tambah waktu”, atau “Tambah Waktu Semua” untuk seluruh siswa yang sedang mengerjakan.',
    button: { label: 'Tambah waktu', icon: PlusCircle },
  },
  {
    question: 'Komputer siswa mati / rusak',
    answer:
      'Klik ⋮ di kartu siswa itu, pilih “Pindah perangkat”, lalu siswa login di komputer lain dan melanjutkan.',
    button: { label: 'Pindah perangkat', icon: MonitorSmartphone },
  },
  {
    question: 'Siswa tidak bisa mulai (token ditolak)',
    answer:
      'Pastikan token sesuai kartu ujiannya (huruf besar/kecil tidak masalah). Jika siswa belum memenuhi syarat kartu, hubungi admin atau wali kelas.',
    button: { label: 'Masukkan token', icon: KeyRound },
  },
]

const TONES = {
  menu: 'bg-brand-600 text-white',
  primary: 'bg-brand-600 text-white',
  secondary: 'bg-white text-slate-700 ring-1 ring-slate-300',
}

// Contoh tombol yang harus diklik, dengan denyut agar mata langsung tertuju ke sana.
function MockButton({ label, icon: Icon, tone = 'secondary' }) {
  return (
    <span className="relative inline-flex">
      <span
        className="absolute inset-0 animate-ping rounded-lg bg-amber-400/50"
        aria-hidden="true"
      />
      <span
        className={`relative inline-flex items-center gap-2 rounded-lg px-4 py-2 text-sm font-semibold shadow-sm ${TONES[tone]}`}
      >
        <Icon className="size-4" aria-hidden="true" />
        {label}
      </span>
    </span>
  )
}

function ProgressCard({ progress, onReset }) {
  const complete = progress.done === progress.total
  return (
    <section
      className={`rounded-xl p-5 shadow-sm ring-1 transition-colors ${
        complete ? 'bg-brand-50 ring-brand-200' : 'bg-white ring-slate-200'
      }`}
    >
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-3">
          <span
            className={`flex size-11 items-center justify-center rounded-xl ${
              complete ? 'bg-brand-600 text-white' : 'bg-amber-100 text-amber-700'
            }`}
          >
            {complete ? (
              <PartyPopper className="size-6" aria-hidden="true" />
            ) : (
              <MousePointerClick className="size-6" aria-hidden="true" />
            )}
          </span>
          <div>
            <p className="font-semibold text-slate-800">
              {complete ? 'Mantap! Lembar SAS siap diujikan 🎉' : 'Progres persiapan SAS Anda'}
            </p>
            <p className="text-sm text-slate-500">
              {complete
                ? 'Semua langkah sudah dicentang. Ulangi untuk kelas lain bila perlu.'
                : 'Centang setiap butir setelah dikerjakan. Progres tersimpan di perangkat ini.'}
            </p>
          </div>
        </div>
        <div className="flex items-center gap-3">
          <span className="text-2xl font-bold text-brand-700 tabular-nums">
            {progress.percent}%
          </span>
          {progress.done > 0 && (
            <button
              type="button"
              onClick={onReset}
              className="inline-flex items-center gap-1 rounded-lg px-2 py-1 text-xs font-medium text-slate-500 hover:bg-slate-100 hover:text-slate-700"
            >
              <RotateCcw className="size-3.5" aria-hidden="true" /> Ulangi
            </button>
          )}
        </div>
      </div>
      <div
        className="mt-4 h-3 overflow-hidden rounded-full bg-slate-100"
        role="progressbar"
        aria-valuenow={progress.percent}
        aria-valuemin={0}
        aria-valuemax={100}
        aria-label="Progres panduan SAS"
      >
        <div
          className="h-full rounded-full bg-gradient-to-r from-brand-500 to-amber-400 transition-all duration-500"
          style={{ width: `${progress.percent}%` }}
        />
      </div>
    </section>
  )
}

function Stepper({ checks, active, onSelect }) {
  return (
    <ol className="grid grid-cols-4 gap-2">
      {STEPS.map((step, index) => {
        const done = stepDone(step, checks)
        const current = index === active
        return (
          <li key={step.title} className="relative">
            {index > 0 && (
              <span
                className={`absolute top-5 right-1/2 -z-0 h-0.5 w-full transition-colors ${
                  stepDone(STEPS[index - 1], checks) ? 'bg-brand-500' : 'bg-slate-200'
                }`}
                aria-hidden="true"
              />
            )}
            <button
              type="button"
              onClick={() => onSelect(index)}
              aria-current={current ? 'step' : undefined}
              className="group relative z-10 flex w-full flex-col items-center gap-2 rounded-lg p-1 text-center focus-visible:outline-2 focus-visible:outline-brand-600"
            >
              <span
                className={`flex size-10 items-center justify-center rounded-full text-sm font-bold transition-all ${
                  done
                    ? 'bg-brand-600 text-white'
                    : current
                      ? 'bg-amber-400 text-amber-950 ring-4 ring-amber-100'
                      : 'bg-white text-slate-500 ring-2 ring-slate-200 group-hover:ring-brand-300'
                } ${current ? 'scale-110' : ''}`}
              >
                {done ? <Check className="size-5" aria-hidden="true" /> : index + 1}
              </span>
              <span
                className={`text-xs font-semibold sm:text-sm ${current ? 'text-slate-900' : 'text-slate-500'}`}
              >
                {step.title}
              </span>
            </button>
          </li>
        )
      })}
    </ol>
  )
}

function MethodTabs() {
  const [method, setMethod] = useState('word')
  const current = METHODS.find((item) => item.id === method)
  return (
    <div className="rounded-xl bg-sky-50 p-4 ring-1 ring-sky-100">
      <p className="text-sm font-semibold text-sky-900">Pilih cara mengunggah soal:</p>
      <div className="mt-3 grid grid-cols-2 gap-2 sm:grid-cols-4" role="tablist">
        {METHODS.map((item) => (
          <button
            key={item.id}
            type="button"
            role="tab"
            aria-selected={item.id === method}
            onClick={() => setMethod(item.id)}
            className={`flex items-center justify-center gap-2 rounded-lg px-3 py-2 text-sm font-semibold transition-all ${
              item.id === method
                ? 'bg-white text-sky-800 shadow-sm ring-2 ring-sky-400'
                : 'text-sky-700 hover:bg-white/70'
            }`}
          >
            <item.icon className="size-4" aria-hidden="true" />
            {item.label}
          </button>
        ))}
      </div>
      <div
        key={current.id}
        className="mt-3 flex gap-3 rounded-lg bg-white p-3 text-sm text-slate-700"
      >
        <current.icon className="mt-0.5 size-5 shrink-0 text-sky-600" aria-hidden="true" />
        <p>
          {current.badge && (
            <span className="mr-2 rounded-full bg-amber-100 px-2 py-0.5 text-xs font-semibold text-amber-800">
              {current.badge}
            </span>
          )}
          {current.text}
        </p>
      </div>
    </div>
  )
}

function StepCard({ index, checks, onToggle, onMove, onFinish }) {
  const step = STEPS[index]
  const last = index === STEPS.length - 1
  return (
    <section key={index} className="rounded-xl bg-white shadow-sm ring-1 ring-slate-200">
      <div className="flex flex-wrap items-start justify-between gap-4 border-b border-slate-100 p-5">
        <div className="flex items-start gap-3">
          <span className="flex size-12 shrink-0 items-center justify-center rounded-xl bg-brand-50 text-brand-700">
            <step.icon className="size-6" aria-hidden="true" />
          </span>
          <div>
            <p className="text-xs font-semibold tracking-wide text-brand-700 uppercase">
              Langkah {index + 1} dari {STEPS.length}
            </p>
            <h2 className="text-lg font-bold text-slate-900">{step.title}</h2>
            <p className="text-sm text-slate-500">{step.summary}</p>
          </div>
        </div>
        <div className="flex flex-col items-start gap-2 sm:items-end">
          <span className="text-xs font-medium text-slate-400">Cari tombol ini:</span>
          <MockButton {...step.button} />
        </div>
      </div>

      <div className="space-y-4 p-5">
        {step.methods && <MethodTabs />}
        <ul className="space-y-2">
          {step.items.map((item) => {
            const checked = checks.includes(item.id)
            return (
              <li key={item.id}>
                <label
                  className={`flex cursor-pointer items-start gap-3 rounded-lg p-3 ring-1 transition-all ${
                    checked
                      ? 'bg-brand-50 ring-brand-200'
                      : 'bg-white ring-slate-200 hover:bg-slate-50 hover:ring-slate-300'
                  }`}
                >
                  <input
                    type="checkbox"
                    checked={checked}
                    onChange={() => onToggle(item.id)}
                    className="peer sr-only"
                  />
                  <span
                    className={`mt-0.5 flex size-5 shrink-0 items-center justify-center rounded-md transition-all peer-focus-visible:ring-2 peer-focus-visible:ring-brand-600 ${
                      checked
                        ? 'scale-110 bg-brand-600 text-white'
                        : 'bg-white ring-2 ring-slate-300'
                    }`}
                  >
                    {checked && <Check className="size-3.5" aria-hidden="true" />}
                  </span>
                  <span
                    className={`text-sm ${checked ? 'text-slate-500 line-through' : 'text-slate-700'}`}
                  >
                    {item.text}
                  </span>
                </label>
              </li>
            )
          })}
        </ul>
      </div>

      <div className="flex items-center justify-between gap-2 border-t border-slate-100 p-4">
        <button
          type="button"
          onClick={() => onMove(index - 1)}
          disabled={index === 0}
          className="inline-flex items-center gap-1 rounded-lg px-3 py-2 text-sm font-semibold text-slate-600 hover:bg-slate-100 disabled:invisible"
        >
          <ArrowLeft className="size-4" aria-hidden="true" /> Sebelumnya
        </button>
        {last ? (
          <button
            type="button"
            onClick={onFinish}
            className="inline-flex items-center gap-2 rounded-lg bg-brand-600 px-4 py-2 text-sm font-semibold text-white shadow-sm hover:bg-brand-700"
          >
            <ClipboardPen className="size-4" aria-hidden="true" /> Buka Lembar SAS
          </button>
        ) : (
          <button
            type="button"
            onClick={() => onMove(index + 1)}
            className="inline-flex items-center gap-1 rounded-lg bg-brand-600 px-4 py-2 text-sm font-semibold text-white shadow-sm hover:bg-brand-700"
          >
            Berikutnya <ArrowRight className="size-4" aria-hidden="true" />
          </button>
        )}
      </div>
    </section>
  )
}

function Faq() {
  const [open, setOpen] = useState(0)
  return (
    <ul className="divide-y divide-slate-100">
      {FAQ.map((item, index) => {
        const expanded = open === index
        return (
          <li key={item.question}>
            <button
              type="button"
              onClick={() => setOpen(expanded ? -1 : index)}
              aria-expanded={expanded}
              className="flex w-full items-center justify-between gap-3 py-3 text-left text-sm font-semibold text-slate-800 hover:text-brand-700"
            >
              {item.question}
              <ChevronDown
                className={`size-4 shrink-0 transition-transform ${expanded ? 'rotate-180' : ''}`}
                aria-hidden="true"
              />
            </button>
            <div
              className={`grid transition-all duration-300 ${expanded ? 'grid-rows-[1fr] pb-4' : 'grid-rows-[0fr]'}`}
            >
              <div className="overflow-hidden">
                <p className="text-sm text-slate-600">{item.answer}</p>
                <span className="mt-2 inline-flex items-center gap-2 rounded-lg bg-slate-100 px-3 py-1.5 text-xs font-semibold text-slate-700">
                  <item.button.icon className="size-3.5" aria-hidden="true" />
                  {item.button.label}
                </span>
              </div>
            </div>
          </li>
        )
      })}
    </ul>
  )
}

// "Panduan SAS" guru: langkah interaktif menyiapkan soal Sumatif Akhir Semester sampai menerbitkan.
export default function SasGuidePage() {
  const navigate = useNavigate()
  const { user } = useAuth()
  const key = guideKey(user?.id)
  const [checks, setChecks] = useState(() => loadChecks(key))
  const [active, setActive] = useState(() => firstOpenStep(STEPS, loadChecks(key)))
  const progress = useMemo(() => guideProgress(STEPS, checks), [checks])

  useEffect(() => saveChecks(key, checks), [key, checks])

  function toggle(id) {
    const next = toggleCheck(checks, id)
    setChecks(next)
    // Langkah ini baru saja selesai -> otomatis pindah ke langkah berikutnya.
    const step = STEPS[active]
    if (!stepDone(step, checks) && stepDone(step, next) && active < STEPS.length - 1) {
      setTimeout(() => setActive((current) => (current === active ? active + 1 : current)), 600)
    }
  }

  function reset() {
    setChecks([])
    setActive(0)
  }

  return (
    <div className="space-y-6">
      <PageHero
        title="Panduan SAS"
        description="Ikuti 4 langkah singkat ini: unggah soal, atur jadwal, lalu terbitkan. Centang setiap butir yang sudah dikerjakan."
        icons={[ClipboardPen, FileUp, CalendarClock, Send, ShieldCheck, KeyRound, Shuffle]}
        centerIcon={BookOpenCheck}
        actions={
          <HeroButton icon={ClipboardPen} onClick={() => navigate('/guru/asesmen')}>
            Buka Lembar SAS
          </HeroButton>
        }
        stats={[
          {
            icon: Check,
            content: `${STEPS.filter((step) => stepDone(step, checks)).length} dari ${STEPS.length} langkah selesai`,
          },
        ]}
      />

      <ProgressCard progress={progress} onReset={reset} />

      <div className="rounded-xl bg-white p-4 shadow-sm ring-1 ring-slate-200">
        <Stepper checks={checks} active={active} onSelect={setActive} />
      </div>

      <StepCard
        index={active}
        checks={checks}
        onToggle={toggle}
        onMove={setActive}
        onFinish={() => navigate('/guru/asesmen')}
      />

      <div className="grid gap-4 lg:grid-cols-2">
        <section className="rounded-xl bg-white p-5 shadow-sm ring-1 ring-slate-200">
          <h2 className="flex items-center gap-2 text-base font-semibold text-slate-800">
            <ShieldCheck className="size-5 text-brand-600" aria-hidden="true" />
            Sudah terpasang otomatis
          </h2>
          <p className="mt-1 text-sm text-slate-500">
            Tidak perlu diubah — semua lembar SAS sudah begini.
          </p>
          <ul className="mt-4 grid gap-2 sm:grid-cols-2">
            {PRESETS.map((item) => (
              <li
                key={item.text}
                className="group flex items-center gap-3 rounded-lg bg-slate-50 p-3 text-sm text-slate-700 ring-1 ring-slate-100 transition-all hover:-translate-y-0.5 hover:bg-brand-50 hover:ring-brand-200"
              >
                <span className="flex size-8 shrink-0 items-center justify-center rounded-lg bg-white text-brand-600 shadow-sm group-hover:bg-brand-600 group-hover:text-white">
                  <item.icon className="size-4" aria-hidden="true" />
                </span>
                {item.text}
              </li>
            ))}
          </ul>
        </section>

        <section className="rounded-xl bg-white p-5 shadow-sm ring-1 ring-slate-200">
          <h2 className="flex items-center gap-2 text-base font-semibold text-slate-800">
            <TriangleAlert className="size-5 text-amber-500" aria-hidden="true" />
            Kendala saat ujian? Klik masalahnya
          </h2>
          <p className="mt-1 text-sm text-slate-500">
            Semua diatasi lewat menu “Pengawasan Ujian”.
          </p>
          <div className="mt-2">
            <Faq />
          </div>
        </section>
      </div>

      <p className="flex items-start gap-2 rounded-xl bg-amber-50 p-4 text-sm text-amber-900 ring-1 ring-amber-200">
        <TriangleAlert className="mt-0.5 size-4 shrink-0" aria-hidden="true" />
        Mohon soal diunggah dan diterbitkan sebelum jadwal ujian. Jika ada kendala, silakan hubungi
        admin LMS.
      </p>
    </div>
  )
}
