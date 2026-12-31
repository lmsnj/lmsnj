import { SendHorizontal, Smile, X } from 'lucide-react'
import { useCallback, useEffect, useLayoutEffect, useRef, useState } from 'react'
import useClickOutside from '../../hooks/useClickOutside'
import { Quote } from './MessageBubble'

const EMOJIS = [
  ...['😀', '😁', '😂', '🤣', '😊', '😇', '🙂', '😉', '😍', '🤩', '😎', '🤓'],
  ...['🤔', '😅', '😴', '😢', '😭', '😮', '😱', '😔', '🙄', '😷', '🤒', '🥳'],
  ...['👍', '👎', '👌', '👏', '🙏', '🤝', '💪', '👋', '☝️', '✌️', '🙌', '🤲'],
  ...['❤️', '💚', '⭐', '🔥', '🎉', '✅', '❌', '❓', '❗', '💡', '📚', '📝'],
  ...['📌', '📎', '📅', '⏰', '🏫', '🎓', '💻', '📱', '⚽', '🕌', '🌙', '☀️'],
]
const TYPING_EVERY_MS = 3000

function EmojiPicker({ onPick }) {
  const [open, setOpen] = useState(false)
  const close = useCallback(() => setOpen(false), [])
  const ref = useClickOutside(open, close)
  return (
    <div ref={ref} className="relative">
      <button
        type="button"
        onClick={() => setOpen(!open)}
        aria-label="Pilih emoji"
        aria-expanded={open}
        className="flex size-11 items-center justify-center rounded-full text-slate-500 hover:bg-slate-200"
      >
        <Smile className="size-6" aria-hidden="true" />
      </button>
      {open && (
        <div className="absolute bottom-full left-0 z-10 mb-2 grid max-h-56 w-72 grid-cols-6 gap-1 overflow-y-auto rounded-xl bg-white p-2 shadow-lg ring-1 ring-slate-200">
          {EMOJIS.map((emoji) => (
            <button
              key={emoji}
              type="button"
              onClick={() => onPick(emoji)}
              className="flex size-10 items-center justify-center rounded-lg text-2xl hover:bg-slate-100"
            >
              {emoji}
            </button>
          ))}
        </div>
      )}
    </div>
  )
}

/** Kotak tulis pesan: emoji, kutipan balasan, dan tinggi yang mengikuti isi. */
export default function Composer({ reply, onCancelReply, onSend, onTyping }) {
  const [draft, setDraft] = useState('')
  const inputRef = useRef(null)
  const lastTyping = useRef(0)

  useLayoutEffect(() => {
    const input = inputRef.current
    input.style.height = 'auto'
    input.style.height = `${Math.min(input.scrollHeight, 128)}px`
  }, [draft])

  useEffect(() => {
    if (reply) inputRef.current?.focus()
  }, [reply])

  const change = (value) => {
    setDraft(value)
    if (value.trim() && Date.now() - lastTyping.current > TYPING_EVERY_MS) {
      lastTyping.current = Date.now()
      onTyping()
    }
  }

  const insert = (emoji) => {
    const { selectionStart, selectionEnd } = inputRef.current
    change((draft.slice(0, selectionStart) + emoji + draft.slice(selectionEnd)).slice(0, 2000))
    // Kursor dipindah ke belakang emoji setelah React menulis isi yang baru.
    requestAnimationFrame(() => {
      const position = selectionStart + emoji.length
      inputRef.current?.setSelectionRange(position, position)
    })
  }

  const submit = (event) => {
    event.preventDefault()
    const body = draft.trim()
    if (!body) return
    onSend(body)
    setDraft('')
    lastTyping.current = 0
    inputRef.current?.focus()
  }

  const handleKey = (event) => {
    if (event.key === 'Escape' && reply) onCancelReply()
    // Enter = kirim di komputer; di HP Enter = baris baru (kirim lewat tombol).
    const touch = window.matchMedia('(pointer: coarse)').matches
    if (event.key === 'Enter' && !event.shiftKey && !touch && !event.nativeEvent.isComposing) {
      submit(event)
    }
  }

  return (
    <form onSubmit={submit} className="bg-slate-100 px-2 py-2">
      {reply && (
        <div className="mb-2 flex items-center gap-2 rounded-lg bg-white p-1.5">
          <div className="min-w-0 flex-1 overflow-hidden rounded-lg">
            <Quote quote={reply} name={reply.name} />
          </div>
          <button
            type="button"
            onClick={onCancelReply}
            aria-label="Batal membalas"
            className="rounded-full p-2 text-slate-500 hover:bg-slate-100"
          >
            <X className="size-5" aria-hidden="true" />
          </button>
        </div>
      )}
      <div className="flex items-end gap-1.5">
        <EmojiPicker onPick={insert} />
        <textarea
          ref={inputRef}
          value={draft}
          onChange={(event) => change(event.target.value)}
          onKeyDown={handleKey}
          rows={1}
          maxLength={2000}
          dir="auto"
          placeholder="Ketik pesan"
          aria-label="Ketik pesan"
          className="max-h-32 min-h-11 flex-1 resize-none rounded-3xl border-0 bg-white px-4 py-2.5 text-base ring-1 ring-slate-200 ring-inset focus:ring-2 focus:ring-brand-600 focus:outline-none sm:text-sm sm:leading-6"
        />
        <button
          type="submit"
          disabled={!draft.trim()}
          aria-label="Kirim pesan"
          className="flex size-11 shrink-0 items-center justify-center rounded-full bg-brand-600 text-white transition hover:bg-brand-700 disabled:opacity-50"
        >
          <SendHorizontal className="size-5" aria-hidden="true" />
        </button>
      </div>
    </form>
  )
}
