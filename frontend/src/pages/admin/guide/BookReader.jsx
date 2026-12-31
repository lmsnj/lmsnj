import {
  AArrowDown,
  AArrowUp,
  ChevronLeft,
  ChevronRight,
  Download,
  List,
  Maximize,
  Search,
  X,
} from 'lucide-react'
import { memo, useCallback, useEffect, useLayoutEffect, useMemo, useRef, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import {
  bookPages,
  FIRST_CONTENT,
  pageSize,
  snippet,
  spreadPages,
  spreadStart,
  turnPage,
} from '../../../utils/digitalBook'
import './book.css'
import BookCover from './BookCover'

const DOUBLE_MIN_WIDTH = 900
const FONT_SIZES = [13, 14.5, 16, 18, 20]
const TOOL =
  'inline-flex size-10 items-center justify-center rounded-lg text-white/90 transition hover:bg-white/15 focus-visible:outline-2 focus-visible:outline-white disabled:opacity-35'

const reducedMotion = () => window.matchMedia('(prefers-reduced-motion: reduce)').matches

/** Ukuran halaman & isi menurut layar. */
function useBookSize(stageRef) {
  const [stage, setStage] = useState(null)
  useLayoutEffect(() => {
    const observer = new ResizeObserver(([entry]) =>
      setStage({ width: entry.contentRect.width, height: entry.contentRect.height }),
    )
    observer.observe(stageRef.current)
    return () => observer.disconnect()
  }, [stageRef])
  return useMemo(() => {
    if (!stage) return null
    const double = window.innerWidth >= DOUBLE_MIN_WIDTH
    const page = pageSize(stage.width, stage.height, double)
    const padding = double ? Math.round(page.width * 0.085) : 20
    return {
      double,
      page,
      padding,
      column: page.width - padding * 2,
      // Ruang 36px di bawah untuk nomor halaman.
      height: page.height - padding - 36,
    }
  }, [stage])
}

const flowStyle = (size, fontSize) => ({
  width: size.column,
  height: size.height,
  columnWidth: size.column,
  columnGap: size.padding * 2,
  fontSize,
})

// Isi buku digeser ke kolom ke-`index`; setiap halaman adalah jendela ke isi yang sama.
const ContentPage = memo(function ContentPage({ html, index, size, fontSize }) {
  return (
    <div
      className="absolute overflow-hidden"
      style={{ inset: `${size.padding}px ${size.padding}px 36px` }}
    >
      <div
        className="book-flow"
        style={{
          ...flowStyle(size, fontSize),
          transform: `translateX(${-index * (size.column + size.padding * 2)}px)`,
        }}
        dangerouslySetInnerHTML={{ __html: html }}
      />
    </div>
  )
})

function Contents({ book, starts, onOpen, size, fontSize }) {
  return (
    <div
      className="absolute inset-0 overflow-y-auto"
      style={{ padding: size.padding, fontSize: Math.min(fontSize, 16) }}
    >
      <h2 className="mb-3 border-b-[3px] border-accent pb-2 text-[1.5em] font-extrabold text-brand-800">
        Daftar Isi
      </h2>
      <ol>
        {book.chapters.map((chapter) => (
          <li key={chapter.number}>
            <button
              type="button"
              onClick={() => onOpen(starts[chapter.number])}
              className="flex w-full items-baseline gap-2 rounded-md px-1 py-[0.42em] text-left text-slate-700 hover:bg-brand-50 hover:text-brand-800"
            >
              <span className="w-[1.6em] shrink-0 font-bold text-brand-700">{chapter.number}</span>
              <span className="font-medium">{chapter.title}</span>
              <span
                className="min-w-4 flex-1 border-b-2 border-dotted border-slate-300"
                aria-hidden="true"
              />
              <span className="tabular-nums">{starts[chapter.number]}</span>
            </button>
          </li>
        ))}
      </ol>
    </div>
  )
}

/** Panel samping: daftar bab atau pencarian. */
function SidePanel({ mode, book, starts, current, flowRef, pageOf, onOpen, onClose }) {
  const [query, setQuery] = useState('')
  const [results, setResults] = useState([])
  const search = (text) => {
    setQuery(text)
    const found = []
    const blocks =
      text.trim().length < 2 ? [] : flowRef.current.querySelectorAll('h2, h3, p, li, tr')
    for (const block of blocks) {
      if (block.parentElement.closest('li')) continue // isi butir sudah terbaca dari butirnya
      const parts = snippet(block.textContent, text)
      if (!parts) continue
      const number = Number(block.closest('[data-chapter]').dataset.chapter)
      found.push({ parts, page: pageOf(block), number })
      if (found.length === 30) break
    }
    setResults(found)
  }
  const titleOf = (number) =>
    book.chapters.find((chapter) => chapter.number === number)?.title ?? 'Tentang buku ini'

  return (
    <aside
      aria-label={mode === 'search' ? 'Cari di buku' : 'Daftar isi'}
      className="absolute inset-y-0 left-0 z-20 flex w-80 max-w-[88vw] flex-col bg-white shadow-2xl"
    >
      <div className="flex items-center gap-2 border-b border-slate-200 p-3">
        {mode === 'search' ? (
          <input
            type="search"
            autoFocus
            value={query}
            onChange={(event) => search(event.target.value)}
            placeholder="Cari, mis. reset password"
            aria-label="Cari di buku"
            className="min-w-0 flex-1 rounded-lg border border-slate-300 px-3 py-2 text-base text-slate-900 focus:border-brand-600 focus:outline-none sm:text-sm"
          />
        ) : (
          <h2 className="flex-1 px-1 font-bold text-slate-900">Daftar Isi</h2>
        )}
        <button
          type="button"
          onClick={onClose}
          aria-label="Tutup panel"
          className="rounded-lg p-2 text-slate-500 hover:bg-slate-100"
        >
          <X className="size-5" />
        </button>
      </div>
      <div className="flex-1 overflow-y-auto p-2" aria-live="polite">
        {mode === 'search' ? (
          <>
            {results.map((result, index) => (
              <button
                key={index}
                type="button"
                onClick={() => onOpen(result.page)}
                className="block w-full rounded-lg px-3 py-2 text-left text-sm text-slate-700 hover:bg-brand-50"
              >
                <span className="block text-xs font-semibold text-brand-700">
                  {titleOf(result.number)} · hal. {result.page}
                </span>
                {result.parts[0]}
                <mark className="rounded bg-amber-200 px-0.5">{result.parts[1]}</mark>
                {result.parts[2]}
              </button>
            ))}
            {results.length === 0 && (
              <p className="p-3 text-sm text-slate-500">
                {query.trim().length < 2 ? 'Ketik minimal 2 huruf.' : 'Tidak ditemukan.'}
              </p>
            )}
          </>
        ) : (
          book.chapters.map((chapter) => (
            <button
              key={chapter.number}
              type="button"
              onClick={() => onOpen(starts[chapter.number])}
              aria-current={current === chapter.number ? 'true' : undefined}
              className={`flex w-full gap-3 rounded-lg px-3 py-2.5 text-left text-sm font-medium ${
                current === chapter.number
                  ? 'bg-brand-50 text-brand-800'
                  : 'text-slate-700 hover:bg-slate-50'
              }`}
            >
              <span className="w-5 shrink-0 font-bold text-brand-700">{chapter.number}</span>
              <span className="flex-1">{chapter.title}</span>
              <span className="text-slate-500 tabular-nums">{starts[chapter.number]}</span>
            </button>
          ))
        )}
      </div>
    </aside>
  )
}

/**
 * Pembaca buku digital: dua halaman di layar lebar, satu di HP. Isi dibagi menjadi halaman oleh kolom CSS
 * (salinan tersembunyi `flowRef` diukur), jadi jumlah halaman mengikuti ukuran layar & huruf.
 */
export default function BookReader({ guide, book, html }) {
  const navigate = useNavigate()
  const stageRef = useRef(null)
  const flowRef = useRef(null)
  const size = useBookSize(stageRef)
  const [fontIndex, setFontIndex] = useState(1)
  const fontSize = FONT_SIZES[fontIndex]
  const [layout, setLayout] = useState({ count: 1, starts: {} })
  const [position, setPosition] = useState(0)
  const [turn, setTurn] = useState(null) // { from, to } saat lembar sedang dibalik
  const [panel, setPanel] = useState(null)
  const [zoom, setZoom] = useState(null)
  const swipe = useRef(null)

  const step = size ? size.column + size.padding * 2 : 1
  const pageOf = useCallback(
    (element) => {
      const left = element.getClientRects()[0].left - flowRef.current.getBoundingClientRect().left
      return FIRST_CONTENT + Math.max(0, Math.floor((left + 1) / step))
    },
    [step],
  )

  // Hitung jumlah halaman & halaman awal tiap bab; diulang jika layar, huruf, atau font berubah.
  useLayoutEffect(() => {
    if (!size) return undefined
    let ignore = false
    const measure = () => {
      const flow = flowRef.current
      if (ignore || !flow) return
      const starts = {}
      flow.querySelectorAll('[data-chapter]').forEach((chapter) => {
        starts[chapter.dataset.chapter] = pageOf(chapter.firstElementChild)
      })
      setLayout({ count: Math.round((flow.scrollWidth + size.padding * 2) / step), starts })
    }
    measure()
    document.fonts?.ready.then(measure)
    return () => {
      ignore = true
    }
  }, [size, step, fontSize, pageOf])

  const double = size?.double ?? false
  const pages = useMemo(() => bookPages(layout.count, double), [layout.count, double])
  const total = pages.length
  const start = spreadStart(Math.min(position, total - 1), double)
  const last = spreadStart(total - 1, double)
  const chapter = Object.entries(layout.starts).reduce(
    (found, [number, page]) =>
      page <= (double ? start + 1 : start) && Number(number) > found ? Number(number) : found,
    0,
  )

  const open = useCallback(
    (page) => {
      const to = spreadStart(Math.min(Math.max(0, page), total - 1), double)
      if (to === start) return
      setPosition(to)
      setTurn(reducedMotion() ? null : { from: start, to })
    },
    [start, total, double],
  )
  const flip = useCallback(
    (direction) => open(turnPage(start, direction, total, double)),
    [open, start, total, double],
  )
  // Huruf berubah -> jumlah halaman berubah; tetap di bab yang sedang dibaca.
  const reading = useRef(null)
  const changeFont = (delta) => {
    reading.current = start >= FIRST_CONTENT ? chapter : null
    setTurn(null)
    setFontIndex((index) => Math.min(FONT_SIZES.length - 1, Math.max(0, index + delta)))
  }
  useEffect(() => {
    if (reading.current === null) return
    setPosition(layout.starts[reading.current])
    reading.current = null
  }, [layout])

  useEffect(() => {
    const onKey = (event) => {
      if (event.key === 'Escape') {
        if (zoom) setZoom(null)
        else setPanel(null)
        return
      }
      if (zoom || event.target.closest?.('input')) return
      const actions = {
        ArrowRight: () => flip(1),
        PageDown: () => flip(1),
        ArrowLeft: () => flip(-1),
        PageUp: () => flip(-1),
        Home: () => open(0),
        End: () => open(last),
      }
      if (actions[event.key]) {
        event.preventDefault()
        actions[event.key]()
      }
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [flip, open, last, zoom])

  const choose = (page) => {
    open(page)
    setPanel(null)
  }
  const onPointerUp = (event) => {
    const from = swipe.current
    swipe.current = null
    if (!from || event.pointerType === 'mouse') return
    const x = event.clientX - from.x
    if (Math.abs(x) > 50 && Math.abs(x) > Math.abs(event.clientY - from.y) * 1.5)
      flip(x < 0 ? 1 : -1)
  }
  const toggleFullscreen = () => {
    if (document.fullscreenElement) document.exitFullscreen()
    else document.documentElement.requestFullscreen?.().catch(() => {})
  }

  const renderPage = (number, side) => {
    const page = pages[number]
    if (!page) return null
    const cover = page.kind === 'cover' || page.kind === 'back'
    return (
      <div
        className={`absolute inset-0 overflow-hidden bg-white ${side === 'left' ? 'rounded-l-md' : 'rounded-r-md'} ${double ? '' : 'rounded-md'}`}
      >
        {page.kind === 'cover' && <BookCover title={book.title} />}
        {page.kind === 'back' && <BookCover title={book.title} back />}
        {page.kind === 'toc' && (
          <Contents
            book={book}
            starts={layout.starts}
            onOpen={open}
            size={size}
            fontSize={fontSize}
          />
        )}
        {page.kind === 'content' && (
          <ContentPage html={html} index={page.index} size={size} fontSize={fontSize} />
        )}
        {!cover && page.kind !== 'blank' && (
          <span
            className={`absolute bottom-3 text-xs text-slate-500 tabular-nums ${side === 'left' ? 'left-6' : 'right-6'}`}
          >
            {number}
          </span>
        )}
        {/* Bayangan lipatan di dekat jilidan. */}
        {double && !cover && (
          <span
            aria-hidden="true"
            className={`pointer-events-none absolute inset-y-0 w-10 from-black/15 to-transparent ${side === 'left' ? 'right-0 bg-gradient-to-l' : 'left-0 bg-gradient-to-r'}`}
          />
        )}
      </div>
    )
  }

  // Saat membalik: halaman di bawah sudah halaman tujuan, lembar yang berputar membawa halaman lama.
  const forward = turn ? turn.to > turn.from : true
  const [left, right] = spreadPages(start, total, double)
  const old = turn ? spreadPages(turn.from, total, double) : [null, null]
  const under = turn ? (forward ? [old[0], right] : [left, old[1]]) : [left, right]
  const leaf = turn && (forward ? { front: old[1], back: left } : { front: right, back: old[0] })
  // Sampul tertutup digeser ke tengah.
  const shift = !double ? 0 : left === null ? -25 : right === null ? 25 : 0

  return (
    <div className="fixed inset-0 flex flex-col overflow-hidden bg-gradient-to-br from-slate-700 to-slate-900 text-white">
      <header className="flex items-center gap-1 px-2 py-2 sm:px-4">
        <button
          type="button"
          onClick={() => navigate('/admin/panduan')}
          className={TOOL}
          aria-label="Tutup buku"
          title="Tutup buku"
        >
          <X className="size-5" />
        </button>
        <h1 className="min-w-0 flex-1 truncate px-1 text-sm font-semibold sm:text-base">
          {book.title}
        </h1>
        <button
          type="button"
          onClick={() => changeFont(-1)}
          disabled={fontIndex === 0}
          className={TOOL}
          aria-label="Perkecil huruf"
          title="Perkecil huruf"
        >
          <AArrowDown className="size-5" />
        </button>
        <button
          type="button"
          onClick={() => changeFont(1)}
          disabled={fontIndex === FONT_SIZES.length - 1}
          className={TOOL}
          aria-label="Perbesar huruf"
          title="Perbesar huruf"
        >
          <AArrowUp className="size-5" />
        </button>
        <button
          type="button"
          onClick={toggleFullscreen}
          className={`${TOOL} max-sm:hidden`}
          aria-label="Layar penuh"
          title="Layar penuh"
        >
          <Maximize className="size-5" />
        </button>
        <a
          href={guide.pdf}
          download={`${guide.title}.pdf`}
          className={TOOL}
          aria-label="Unduh PDF"
          title="Unduh PDF"
        >
          <Download className="size-5" />
        </a>
      </header>

      <div className="flex min-h-0 flex-1 items-stretch px-2 sm:px-4">
        <button
          type="button"
          onClick={() => flip(-1)}
          disabled={start === 0}
          aria-label="Halaman sebelumnya"
          className="hidden w-14 shrink-0 items-center justify-center rounded-xl hover:bg-white/10 disabled:opacity-25 lg:flex"
        >
          <ChevronLeft className="size-9" aria-hidden="true" />
        </button>
        <div
          ref={stageRef}
          className="relative flex min-w-0 flex-1 touch-pan-y items-center justify-center"
          onPointerDown={(event) => (swipe.current = { x: event.clientX, y: event.clientY })}
          onPointerUp={onPointerUp}
          onPointerCancel={() => (swipe.current = null)}
          onClick={(event) =>
            event.target.matches('.book-flow img') &&
            setZoom({ src: event.target.getAttribute('src'), alt: event.target.alt })
          }
        >
          {size && (
            <>
              <div
                className="relative shrink-0 transition-transform duration-500 [perspective:2400px] motion-reduce:transition-none"
                style={{
                  width: size.page.width * (double ? 2 : 1),
                  height: size.page.height,
                  transform: `translateX(${shift}%)`,
                }}
              >
                {[0, 1].map(
                  (side) =>
                    under[side] !== null && (
                      <div
                        key={side}
                        className="absolute inset-y-0 shadow-2xl"
                        style={{
                          width: size.page.width,
                          left: double && side === 1 ? size.page.width : 0,
                        }}
                      >
                        {renderPage(under[side], side === 0 ? 'left' : 'right')}
                      </div>
                    ),
                )}
                {leaf && (
                  <div
                    key={`${turn.from}-${turn.to}`}
                    data-direction={forward ? 'next' : 'prev'}
                    className="book-leaf pointer-events-none absolute inset-y-0 z-10 origin-left"
                    style={{ width: size.page.width, left: double ? size.page.width : 0 }}
                    onAnimationEnd={(event) =>
                      event.target === event.currentTarget && setTurn(null)
                    }
                  >
                    <div className="absolute inset-0 shadow-2xl">
                      {renderPage(leaf.front, 'right')}
                    </div>
                    <div className="absolute inset-0 [transform:rotateY(180deg)] shadow-2xl">
                      {double ? (
                        renderPage(leaf.back, 'left')
                      ) : (
                        <div className="size-full rounded-md bg-slate-100" />
                      )}
                    </div>
                  </div>
                )}
              </div>
              {/* Salinan tersembunyi untuk mengukur halaman & mencari teks. */}
              <div
                className="invisible absolute top-0 left-0 h-0 w-0 overflow-hidden"
                aria-hidden="true"
              >
                <div
                  ref={flowRef}
                  className="book-flow"
                  style={flowStyle(size, fontSize)}
                  dangerouslySetInnerHTML={{ __html: html }}
                />
              </div>
            </>
          )}
        </div>
        <button
          type="button"
          onClick={() => flip(1)}
          disabled={start === last}
          aria-label="Halaman berikutnya"
          className="hidden w-14 shrink-0 items-center justify-center rounded-xl hover:bg-white/10 disabled:opacity-25 lg:flex"
        >
          <ChevronRight className="size-9" aria-hidden="true" />
        </button>
      </div>

      <footer className="flex items-center gap-1 px-2 py-2 sm:gap-2 sm:px-4">
        <button
          type="button"
          onClick={() => setPanel(panel === 'contents' ? null : 'contents')}
          className={TOOL}
          aria-label="Daftar isi"
          title="Daftar isi"
        >
          <List className="size-5" />
        </button>
        <button
          type="button"
          onClick={() => setPanel(panel === 'search' ? null : 'search')}
          className={TOOL}
          aria-label="Cari di buku"
          title="Cari di buku"
        >
          <Search className="size-5" />
        </button>
        <button
          type="button"
          onClick={() => flip(-1)}
          disabled={start === 0}
          className={`${TOOL} lg:hidden`}
          aria-label="Halaman sebelumnya"
        >
          <ChevronLeft className="size-6" />
        </button>
        <input
          type="range"
          min={0}
          max={total - 1}
          value={start}
          onChange={(event) => {
            setTurn(null)
            setPosition(Number(event.target.value))
          }}
          aria-label="Geser ke halaman"
          className="min-w-0 flex-1 accent-accent"
        />
        <button
          type="button"
          onClick={() => flip(1)}
          disabled={start === last}
          className={`${TOOL} lg:hidden`}
          aria-label="Halaman berikutnya"
        >
          <ChevronRight className="size-6" />
        </button>
        <span className="min-w-14 text-right text-sm tabular-nums" aria-live="polite">
          <span className="sr-only">Halaman </span>
          {start} / {total - 1}
        </span>
      </footer>

      {panel && (
        <>
          <button
            type="button"
            aria-label="Tutup panel"
            onClick={() => setPanel(null)}
            className="absolute inset-0 z-10 bg-black/40"
          />
          <SidePanel
            mode={panel}
            book={book}
            starts={layout.starts}
            current={start >= FIRST_CONTENT ? chapter : null}
            flowRef={flowRef}
            pageOf={pageOf}
            onOpen={choose}
            onClose={() => setPanel(null)}
          />
        </>
      )}
      {zoom && (
        <button
          type="button"
          onClick={() => setZoom(null)}
          aria-label="Tutup gambar"
          className="absolute inset-0 z-30 flex cursor-zoom-out items-center justify-center overflow-auto bg-black/85 p-3"
        >
          <img
            src={zoom.src}
            alt={zoom.alt}
            className="max-h-full max-w-full rounded-lg object-contain"
          />
        </button>
      )}
    </div>
  )
}
