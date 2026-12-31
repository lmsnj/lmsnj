import { Ban, ChevronDown, Copy, Eye, MessageCircle, Reply, Trash2 } from 'lucide-react'
import { useCallback, useState } from 'react'
import useClickOutside from '../../hooks/useClickOutside'
import { clockTime, linkParts } from '../../utils/chatFormat'
import { DropdownItem } from '../Dropdown'
import Attachment from './Attachment'
import ReadTick from './ReadTick'

const MENU_HEIGHT = 230 // perkiraan tinggi menu + kotak tulis di bawahnya
const MENU_WIDTH = 220

function BubbleMenu({ canReply, onReply, onPrivate, onReaders, onCopy, onDelete }) {
  // null = tertutup; 'up' / 'down' = arah menu, agar menu pesan terbawah tidak terpotong.
  const [direction, setDirection] = useState(null)
  // Menu melebar ke sisi yang masih muat, agar tidak keluar dari layar HP.
  const [alignRight, setAlignRight] = useState(true)
  const close = useCallback(() => setDirection(null), [])
  const ref = useClickOutside(Boolean(direction), close)
  const run = (action) => () => {
    close()
    action()
  }
  const toggle = (event) => {
    const { bottom, right } = event.currentTarget.getBoundingClientRect()
    const panel = event.currentTarget.closest('.chat-wallpaper').getBoundingClientRect()
    setAlignRight(right - panel.left > MENU_WIDTH)
    setDirection(direction ? null : window.innerHeight - bottom < MENU_HEIGHT ? 'up' : 'down')
  }
  return (
    <div ref={ref} className="absolute top-0.5 right-0.5">
      <button
        type="button"
        onClick={toggle}
        aria-haspopup="menu"
        aria-expanded={Boolean(direction)}
        aria-label="Pilihan pesan"
        className={`rounded-full bg-white/60 p-1 text-slate-600 hover:bg-white focus-visible:opacity-100 pointer-fine:opacity-0 pointer-fine:group-hover:opacity-100 ${direction ? 'pointer-fine:opacity-100' : ''}`}
      >
        <ChevronDown className="size-4" aria-hidden="true" />
      </button>
      {direction && (
        <div
          role="menu"
          className={`absolute z-10 w-52 overflow-hidden rounded-xl bg-white py-1 text-sm text-slate-700 shadow-lg ring-1 ring-slate-200 ${alignRight ? 'right-0' : 'left-0'} ${direction === 'up' ? 'bottom-full' : 'top-full'}`}
        >
          {canReply && (
            <DropdownItem icon={Reply} onClick={run(onReply)}>
              Balas
            </DropdownItem>
          )}
          {onPrivate && (
            <DropdownItem icon={MessageCircle} onClick={run(onPrivate)}>
              Kirim pesan pribadi
            </DropdownItem>
          )}
          {onReaders && (
            <DropdownItem icon={Eye} onClick={run(onReaders)}>
              Dibaca oleh
            </DropdownItem>
          )}
          {onCopy && (
            <DropdownItem icon={Copy} onClick={run(onCopy)}>
              Salin teks
            </DropdownItem>
          )}
          {onDelete && (
            <DropdownItem icon={Trash2} onClick={run(onDelete)}>
              Hapus pesan
            </DropdownItem>
          )}
        </div>
      )}
    </div>
  )
}

// Warna nama di grup: tetap untuk orang yang sama, agar mudah dibedakan.
const NAME_COLORS = [
  'text-rose-700',
  'text-sky-700',
  'text-violet-700',
  'text-amber-700',
  'text-teal-700',
  'text-pink-700',
]
const nameColor = (id) => NAME_COLORS[id % NAME_COLORS.length]

/** Kutipan pesan yang dibalas (di gelembung dan di atas kotak tulis). */
export function Quote({ quote, name, className = '' }) {
  return (
    <span
      className={`block border-l-4 border-brand-600 bg-black/5 px-2.5 py-1.5 text-left text-xs ${className}`}
    >
      <span className="block font-semibold text-brand-800">{name}</span>
      <span className="line-clamp-2 [overflow-wrap:anywhere] text-slate-600">
        {quote.deleted ? 'Pesan ini dihapus' : quote.body}
      </span>
    </span>
  )
}

/**
 * Satu gelembung pesan. `tick` = keadaan centang (pesan sendiri saja), `first` = pesan pertama dari
 * pengirim itu (berekor).
 */
export default function MessageBubble({
  message,
  mine,
  first,
  tick,
  quoteName,
  senderName,
  highlighted,
  menu,
  fileUrl,
  progress,
  onOpenQuote,
  onRetry,
}) {
  const color = mine ? 'bg-brand-100' : 'bg-white'
  return (
    <div
      id={`pesan-${message.id}`}
      className={`flex px-2 transition-colors duration-500 ${mine ? 'justify-end' : 'justify-start'} ${first ? 'mt-2' : 'mt-0.5'} ${highlighted ? 'bg-brand-600/20' : ''}`}
    >
      <div
        className={`group relative max-w-[82%] min-w-24 rounded-xl px-2.5 py-1.5 text-[15px] leading-snug text-slate-900 shadow-sm sm:max-w-[65%] sm:text-sm ${color} ${first ? (mine ? 'rounded-tr-none' : 'rounded-tl-none') : ''}`}
      >
        {first && (
          <span
            aria-hidden="true"
            className={`absolute top-0 size-2.5 ${color} ${
              mine
                ? '-right-2 [clip-path:polygon(0_0,100%_0,0_100%)]'
                : '-left-2 [clip-path:polygon(0_0,100%_0,100%_100%)]'
            }`}
          />
        )}
        {senderName && (
          <p className={`pr-5 text-xs font-semibold ${nameColor(message.sender)}`}>{senderName}</p>
        )}
        {message.reply_to && (
          <button
            type="button"
            onClick={() => onOpenQuote(message.reply_to.id)}
            aria-label={`Lihat pesan yang dibalas dari ${quoteName}`}
            className="mb-1 block w-full overflow-hidden rounded-lg pr-5"
          >
            <Quote quote={message.reply_to} name={quoteName} />
          </button>
        )}
        {message.attachment && (
          <div className={message.body ? 'mb-1' : ''}>
            <Attachment attachment={message.attachment} url={fileUrl} localUrl={message.localUrl} />
          </div>
        )}
        {message.deleted ? (
          <p className="flex items-center gap-1.5 text-slate-500 italic">
            <Ban className="size-4 shrink-0" aria-hidden="true" />
            {mine ? 'Anda menghapus pesan ini' : 'Pesan ini dihapus'}
          </p>
        ) : message.body ? (
          <p
            dir="auto"
            className={`[overflow-wrap:anywhere] whitespace-pre-wrap ${menu ? 'pr-5' : ''}`}
          >
            {linkParts(message.body).map((part, index) =>
              part.href ? (
                <a
                  key={index}
                  href={part.href}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="text-sky-700 underline"
                >
                  {part.text}
                </a>
              ) : (
                part.text
              ),
            )}
          </p>
        ) : null}
        <p className="mt-0.5 flex items-center justify-end gap-1 text-[11px] leading-none text-slate-500">
          {progress != null && <span className="mr-auto">Mengirim {progress}%</span>}
          {clockTime(message.created_at)}
          {tick && !message.deleted && <ReadTick state={tick} />}
        </p>
        {onRetry && (
          <button
            type="button"
            onClick={onRetry}
            className="mt-1 text-xs font-semibold text-red-700 underline"
          >
            Gagal terkirim. Kirim lagi
          </button>
        )}
        {menu && <BubbleMenu {...menu} />}
      </div>
    </div>
  )
}
