import { ArrowLeft, ChevronLeft, ChevronRight, Printer } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import Alert from '../../../components/Alert'
import Button from '../../../components/Button'
import Spinner from '../../../components/Spinner'
import {
  COPY_WATERMARK,
  footerCss,
  INTERNAL_WATERMARK,
  isLocalHost,
  needsInternalWatermark,
  pageCss,
  PAPER_SIZES,
  PRINT_VERSIONS,
  printVersion,
  studentPageName,
} from '../../../utils/rapor'

const INTERNAL_MARK = {
  text: INTERNAL_WATERMARK,
  tone: 'text-red-500/25 print:text-red-500/30',
}
const COPY_MARK = { text: COPY_WATERMARK, tone: 'text-slate-500/20' }

// Kerangka halaman cetak dokumen rapor (RPT-G02/G03): bilah atas (tutup, pilih siswa, sebelumnya/berikutnya,
// Cetak), satu halaman kertas per siswa sesuai template (kertas & margin), tanda DRAF bila rapor belum Final.
// `renderDocument(student)` = isi dokumen satu siswa. `hideSelector` = dokumen satu halaman per rombel (cover).
// `onePage` = dokumen yang seharusnya 1 halaman per siswa: peringatan bila isinya lebih panjang dari kertas.
// `toolbar` = kontrol tambahan di bilah atas (mis. pilihan kop surat dokumen kelulusan).
// `data.roster` (opsional) = daftar pilihan siswa bila `data.students` hanya berisi siswa yang dipilih; `loading` = data
// siswa berikutnya sedang dimuat (tombol Cetak ditahan).
// `versionable` = tampilkan pilihan "Versi nilai" (?versi=resmi|murni, RPT-I04). Halaman pemanggil mengirim ?versi=
// ke API; data versi murni (`data.version === 'murni'`) selalu dicetak bertanda air dokumen internal & tanpa QR.
// `footerText(student)` (opsional) = teks footer di setiap lembar siswa itu + nomor halaman (RPT-G06).
export default function PrintShell({
  title,
  data,
  error,
  loading = false,
  renderDocument,
  hideSelector = false,
  toolbar = null,
  onePage = false,
  versionable = false,
  footerText = null,
  draftNote = 'Rapor rombel ini belum Final (Status & Validasi), jadi hasil cetak bertanda DRAF. Cetak resmi setelah divalidasi Waka Kurikulum.',
}) {
  const [searchParams, setSearchParams] = useSearchParams()
  const selected = searchParams.get('siswa') || ''

  const loaded = data?.students ?? []
  const students = data?.roster ?? loaded
  const index = students.findIndex((s) => String(s.id) === selected)
  const shown = selected ? loaded.filter((s) => String(s.id) === selected) : loaded
  const version = printVersion(searchParams.get('versi'))
  const chooseVersion = (value) => {
    const next = new URLSearchParams(searchParams)
    if (value === 'murni') next.set('versi', value)
    else next.delete('versi')
    setSearchParams(next, { replace: true })
  }
  const internal = needsInternalWatermark(data)
  const mark = internal ? INTERNAL_MARK : data?.copy ? COPY_MARK : null
  const localQr =
    isLocalHost(window.location.hostname) && shown.some((student) => student.verification)
  const choose = (value) => {
    const next = new URLSearchParams(searchParams)
    if (value) next.set('siswa', value)
    else next.delete('siswa')
    setSearchParams(next, { replace: true })
  }
  const step = (delta) => {
    const target = students[Math.min(Math.max(index + delta, 0), students.length - 1)]
    if (target) choose(String(target.id))
  }
  const [width, height] = PAPER_SIZES[data?.template.paper_size] ?? PAPER_SIZES.A4
  const margins = data?.template.margins

  // Ukur tinggi tiap halaman di layar (lebar & margin sama dengan kertas, jadi tinggi isinya sama dengan saat dicetak).
  const pagesRef = useRef(null)
  const [overflow, setOverflow] = useState([])
  useEffect(() => {
    const box = pagesRef.current
    if (!onePage || !box) return undefined
    const check = () => {
      const limit = (height * 96) / 25.4 + 1
      const names = [...box.querySelectorAll('[data-page]')]
        .filter((el) => el.offsetHeight > limit)
        .map((el) => el.dataset.page)
      setOverflow((old) => (old.join('|') === names.join('|') ? old : names))
    }
    const observer = new ResizeObserver(check)
    box.querySelectorAll('[data-page]').forEach((el) => observer.observe(el))
    check()
    return () => observer.disconnect()
  }, [onePage, height, data, selected])

  return (
    <div className="min-h-screen bg-slate-200 print:bg-white">
      {data && <style>{pageCss(data.template)}</style>}
      {data && footerText && (
        <style>
          {footerCss(
            shown.map((student) => ({ id: student.id, text: footerText(student) })),
            data.template,
          )}
        </style>
      )}
      <div className="sticky top-0 z-10 flex flex-wrap items-center justify-between gap-3 bg-white px-4 py-3 shadow-sm print:hidden">
        <div className="flex items-center gap-3">
          <button
            type="button"
            onClick={() => window.close()}
            className="inline-flex size-9 items-center justify-center rounded-full text-slate-700 ring-1 ring-slate-200 hover:bg-slate-100"
            aria-label="Tutup"
          >
            <ArrowLeft className="size-4" aria-hidden="true" />
          </button>
          <div>
            <h1 className="font-semibold text-slate-900">{title}</h1>
            <p className="text-xs text-slate-500">
              Kertas {data?.template.paper_size ?? '-'} · pilih &quot;Simpan sebagai PDF&quot; di
              dialog cetak untuk PDF.
            </p>
          </div>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          {!hideSelector && (
            <>
              <Button
                variant="secondary"
                size="sm"
                onClick={() => step(-1)}
                disabled={index <= 0}
                aria-label="Siswa sebelumnya"
              >
                <ChevronLeft className="size-4" aria-hidden="true" />
              </Button>
              <select
                aria-label="Pilih siswa"
                className="rounded-lg border border-slate-300 px-2 py-1.5 text-base sm:text-sm"
                value={selected}
                onChange={(e) => choose(e.target.value)}
              >
                <option value="">Semua siswa ({students.length})</option>
                {students.map((s, i) => (
                  <option key={s.id} value={String(s.id)}>
                    {i + 1}. {s.full_name}
                  </option>
                ))}
              </select>
              <Button
                variant="secondary"
                size="sm"
                onClick={() => step(1)}
                disabled={!students.length || index === students.length - 1}
                aria-label="Siswa berikutnya"
              >
                <ChevronRight className="size-4" aria-hidden="true" />
              </Button>
            </>
          )}
          {versionable && (
            <select
              aria-label="Versi nilai"
              title="Versi nilai yang dicetak"
              className="rounded-lg border border-slate-300 px-2 py-1.5 text-base sm:text-sm"
              value={version}
              onChange={(e) => chooseVersion(e.target.value)}
            >
              {Object.entries(PRINT_VERSIONS).map(([value, label]) => (
                <option key={value} value={value}>
                  Versi nilai: {label}
                </option>
              ))}
            </select>
          )}
          {toolbar}
          <Button onClick={() => window.print()} disabled={!data || loading || !shown.length}>
            <Printer className="size-4" aria-hidden="true" /> Cetak
          </Button>
        </div>
      </div>
      <div ref={pagesRef} className="space-y-4 p-4 print:space-y-0 print:p-0">
        {error && (
          <div className="mx-auto max-w-3xl">
            <Alert type="error">{error}</Alert>
          </div>
        )}
        {!error && (!data || (loading && !shown.length)) && (
          <div className="py-16 text-center text-brand-600">
            <Spinner className="size-8" />
          </div>
        )}
        {internal && (
          <div className="mx-auto max-w-3xl print:hidden">
            <Alert type="warning">
              Versi nilai murni untuk keperluan internal sekolah: dicetak bertanda &quot;
              {INTERNAL_WATERMARK}&quot; dan tanpa QR verifikasi. Untuk dinas, pilih versi resmi.
            </Alert>
          </div>
        )}
        {localQr && (
          <div className="mx-auto max-w-3xl print:hidden">
            <Alert type="warning">
              Dicetak dari komputer lokal: QR di dokumen ini mengarah ke {window.location.host} dan
              tidak bisa dibuka orang lain. Jangan dibagikan; cetak dokumen resmi dari alamat LMS
              sekolah.
            </Alert>
          </div>
        )}
        {data && !data.final && (
          <div className="mx-auto max-w-3xl print:hidden">
            <Alert type="warning">{draftNote}</Alert>
          </div>
        )}
        {overflow.length > 0 && (
          <div className="mx-auto max-w-3xl print:hidden">
            <Alert type="warning">
              {overflow.length === 1 ? `Dokumen ${overflow[0]}` : `${overflow.length} dokumen`}{' '}
              lebih dari satu halaman kertas {data?.template.paper_size}. Agar muat, ubah di
              Template Cetak: kertas F4, ukuran huruf lebih kecil, atau margin lebih sempit (atau
              pilih &quot;Tanpa kop&quot; / kurangi tinggi kop).
            </Alert>
          </div>
        )}
        {data && !loading && !shown.length && (
          <div className="mx-auto max-w-3xl">
            <Alert type="info">Rombel ini belum punya anggota.</Alert>
          </div>
        )}
        {/* Saat dicetak: satu tanda air `fixed` diulang browser di SETIAP halaman, termasuk halaman tanda tangan. */}
        {mark && <Watermark {...mark} place="hidden print:flex fixed" />}
        {shown.map((student) => {
          // `student.draft` (dokumen kelulusan) menimpa status rombel
          const draft = student.draft ?? !data.final
          return (
            <div
              key={student.id}
              data-page={student.full_name}
              className="relative mx-auto bg-white shadow-md not-last:break-after-page print:mx-0 print:w-auto! print:p-0! print:shadow-none"
              style={{
                ...(margins && {
                  width: `${width}mm`,
                  padding: `${margins.top}mm ${margins.right}mm ${margins.bottom}mm ${margins.left}mm`,
                }),
                ...(footerText && { page: studentPageName(student.id) }),
              }}
            >
              {draft && (
                <>
                  <span
                    aria-hidden="true"
                    className="pointer-events-none absolute top-24 right-6 -rotate-12 rounded border-2 border-red-400 px-2 text-sm font-bold text-red-500 print:hidden"
                  >
                    DRAF
                  </span>
                  <span
                    aria-hidden="true"
                    className="pointer-events-none absolute inset-0 z-0 hidden items-center justify-center print:flex"
                  >
                    <span className="-rotate-45 text-[90pt] font-bold tracking-widest text-slate-300/60">
                      DRAF
                    </span>
                  </span>
                </>
              )}
              <div className="relative z-[1]">
                {data.copy && <CopyNotice />}
                {renderDocument(student)}
                {/* Pratinjau saja; saat dicetak footer dibuat @page agar ada di setiap lembar. */}
                {footerText && (
                  <p className="mt-6 text-[8pt] text-black print:hidden">{footerText(student)}</p>
                )}
              </div>
              {mark && <Watermark {...mark} place="absolute flex print:hidden" />}
            </div>
          )
        })}
      </div>
    </div>
  )
}

// Tanda air diagonal di atas isi agar tidak bisa dipotong. `place` = kelas posisi & tampil.
export function InternalWatermark() {
  return <Watermark {...INTERNAL_MARK} place="absolute flex" />
}

function Watermark({ text, tone, place }) {
  return (
    <span
      data-watermark
      aria-hidden="true"
      className={`pointer-events-none inset-0 z-[2] items-center justify-center overflow-hidden ${place}`}
    >
      <span
        className={`-rotate-[35deg] text-center text-[30pt] leading-tight font-bold tracking-wide whitespace-nowrap ${tone}`}
      >
        {text}
      </span>
    </span>
  )
}

export function CopyNotice() {
  return (
    <p className="mb-2 border border-slate-500 py-0.5 text-center text-[8.5pt] font-semibold text-slate-700">
      {COPY_WATERMARK} – rapor asli bertanda tangan dikeluarkan oleh sekolah
    </p>
  )
}
