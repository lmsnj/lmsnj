import {
  BookOpenCheck,
  CalendarClock,
  CheckCircle2,
  ClipboardPen,
  FileUp,
  FolderOpen,
  Send,
  ShieldCheck,
  TriangleAlert,
} from 'lucide-react'
import { useNavigate } from 'react-router-dom'
import PageHero, { HeroButton } from '../../components/PageHero'

// Langkah guru menyiapkan SAS. Nama tombol ditulis sama persis dengan yang tampil di aplikasi.
const STEPS = [
  {
    icon: FolderOpen,
    title: 'Buka lembar SAS',
    items: [
      'Klik menu “Sumatif Akhir Semester (SAS)”.',
      'Pilih lembar “SUMATIF AKHIR SEMESTER (SAS) - (nama mapel)” sesuai kelas yang Bapak/Ibu ampu.',
      'Satu kelas = satu lembar. Jika mengampu mapel yang sama di beberapa kelas, soal diunggah di setiap kelas.',
    ],
  },
  {
    icon: FileUp,
    title: 'Unggah soal',
    items: [
      'Klik “Impor Soal (Word / Excel)”.',
      'Unggah Word (disarankan): klik “Unduh Template Word”, ketik soal sesuai contoh, lalu unggah file .docx-nya. Rumus Equation dan gambar ikut terbaca.',
      'Template Excel: klik “Unduh Template Excel”, isi, lalu unggah. Tempel Teks: salin soal dari Word lalu tempel.',
      'Soal Bahasa Arab: gunakan “Template Bahasa Arab”.',
      'Klik “Periksa”. Soal bertanda merah diperbaiki dulu, lalu klik “Periksa” lagi.',
      'Jika tidak ada yang merah, klik “Tambahkan … Soal”, lalu periksa kembali soal, kunci jawaban, dan gambar.',
    ],
  },
  {
    icon: CalendarClock,
    title: 'Atur jadwal',
    items: [
      'Klik “Ubah Info”.',
      'Tenggat: isi tanggal & jam selesai ujian mapel sesuai jadwal SAS (saat ini masih 20 Des, mohon disesuaikan).',
      'Durasi: 90 menit (ubah bila perlu).',
      'Guru pengawas: pilih guru yang menjaga ruangan jika bukan Bapak/Ibu sendiri. Lalu simpan.',
    ],
  },
  {
    icon: Send,
    title: 'Terbitkan',
    items: [
      'Klik “Terbitkan”. Status berubah menjadi “Terbit — terlihat oleh siswa”.',
      'Lembar yang masih Draf TIDAK bisa dilihat siswa.',
    ],
  },
]

const PRESETS = [
  'Siswa wajib memasukkan token dari kartu ujian SAS',
  'Urutan soal & pilihan jawaban diacak per siswa',
  'Satu perangkat: siswa tidak bisa pindah komputer/HP sendiri',
  'Wajib layar penuh di laptop/PC',
  'Terkumpul otomatis jika siswa keluar halaman 3 kali',
  'Kunci jawaban tidak ditampilkan ke siswa',
  'KKM 75',
]

const DURING_EXAM = [
  'Buka menu “Pengawasan Ujian” untuk melihat status siswa (belum mulai / mengerjakan / tidak terhubung / selesai).',
  'Siswa terkumpul otomatis karena tidak sengaja keluar halaman: “Buka kembali”.',
  'Waktu kurang: “Tambah waktu”.',
  'Komputer siswa mati/rusak: “Pindah perangkat”, lalu siswa login di komputer lain.',
]

function Panel({ icon: Icon, title, children }) {
  return (
    <section className="rounded-xl bg-white p-5 shadow-sm ring-1 ring-slate-200">
      <h2 className="flex items-center gap-2 text-base font-semibold text-slate-800">
        <Icon className="size-5 text-brand-600" aria-hidden="true" />
        {title}
      </h2>
      <div className="mt-3">{children}</div>
    </section>
  )
}

// "Panduan SAS" guru: langkah menyiapkan soal Sumatif Akhir Semester sampai menerbitkan.
export default function SasGuidePage() {
  const navigate = useNavigate()

  return (
    <div className="space-y-6">
      <PageHero
        title="Panduan SAS"
        description="Lembar SAS setiap mapel yang Bapak/Ibu ampu sudah dibuatkan. Tinggal unggah soal, atur jadwal, lalu terbitkan."
        icons={[ClipboardPen, FileUp, CalendarClock, Send, ShieldCheck]}
        centerIcon={BookOpenCheck}
        actions={
          <HeroButton icon={ClipboardPen} onClick={() => navigate('/guru/asesmen')}>
            Buka Lembar SAS
          </HeroButton>
        }
      />

      <ol className="grid gap-4 md:grid-cols-2">
        {STEPS.map((step, index) => (
          <li key={step.title} className="rounded-xl bg-white p-5 shadow-sm ring-1 ring-slate-200">
            <div className="flex items-center gap-3">
              <span className="flex size-9 shrink-0 items-center justify-center rounded-lg bg-brand-50 text-sm font-bold text-brand-700">
                {index + 1}
              </span>
              <h2 className="flex items-center gap-2 text-base font-semibold text-slate-800">
                <step.icon className="size-5 text-brand-600" aria-hidden="true" />
                {step.title}
              </h2>
            </div>
            <ul className="mt-3 list-disc space-y-1.5 pl-5 text-sm text-slate-700">
              {step.items.map((item) => (
                <li key={item}>{item}</li>
              ))}
            </ul>
          </li>
        ))}
      </ol>

      <div className="grid gap-4 md:grid-cols-2">
        <Panel icon={CheckCircle2} title="Sudah terpasang (tidak perlu diubah)">
          <ul className="space-y-1.5 text-sm text-slate-700">
            {PRESETS.map((item) => (
              <li key={item} className="flex gap-2">
                <CheckCircle2
                  className="mt-0.5 size-4 shrink-0 text-brand-600"
                  aria-hidden="true"
                />
                {item}
              </li>
            ))}
          </ul>
        </Panel>
        <Panel icon={ShieldCheck} title="Saat ujian berlangsung">
          <ul className="list-disc space-y-1.5 pl-5 text-sm text-slate-700">
            {DURING_EXAM.map((item) => (
              <li key={item}>{item}</li>
            ))}
          </ul>
        </Panel>
      </div>

      <p className="flex items-start gap-2 rounded-xl bg-amber-50 p-4 text-sm text-amber-900 ring-1 ring-amber-200">
        <TriangleAlert className="mt-0.5 size-4 shrink-0" aria-hidden="true" />
        Mohon soal diunggah dan diterbitkan sebelum jadwal ujian. Jika ada kendala, silakan hubungi
        admin LMS.
      </p>
    </div>
  )
}
