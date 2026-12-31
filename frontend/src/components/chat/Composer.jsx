import {
  Camera,
  FileText,
  Image,
  Mic,
  Paperclip,
  SendHorizontal,
  Smile,
  Trash2,
  X,
} from 'lucide-react'
import { useCallback, useEffect, useLayoutEffect, useRef, useState } from 'react'
import useClickOutside from '../../hooks/useClickOutside'
import useVoiceRecorder from '../../hooks/useVoiceRecorder'
import {
  clock,
  DOCUMENT_ACCEPT,
  documentError,
  fileSize,
  MAX_AUDIO_SECONDS,
  MAX_PHOTOS,
  PHOTO_ACCEPT,
} from '../../utils/chatFiles'
import { preparePhoto } from '../../utils/preparePhoto'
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

function AttachMenu({ onPhotos, onDocument }) {
  const [open, setOpen] = useState(false)
  const close = useCallback(() => setOpen(false), [])
  const ref = useClickOutside(open, close)
  const options = [
    { label: 'Foto', icon: Image, color: 'bg-violet-600', accept: PHOTO_ACCEPT, multiple: true },
    {
      label: 'Kamera',
      icon: Camera,
      color: 'bg-pink-600',
      accept: 'image/*',
      capture: 'environment',
    },
    { label: 'Dokumen', icon: FileText, color: 'bg-sky-600', accept: DOCUMENT_ACCEPT },
  ]
  const choose = (option) => (event) => {
    const files = [...event.target.files]
    event.target.value = '' // file yang sama boleh dipilih lagi
    close()
    if (!files.length) return
    if (option.label === 'Dokumen') onDocument(files[0])
    else onPhotos(files)
  }
  return (
    <div ref={ref} className="relative">
      <button
        type="button"
        onClick={() => setOpen(!open)}
        aria-label="Kirim foto atau dokumen"
        aria-expanded={open}
        className="flex size-11 items-center justify-center rounded-full text-slate-500 hover:bg-slate-200"
      >
        <Paperclip className="size-5" aria-hidden="true" />
      </button>
      {open && (
        <div className="absolute bottom-full left-0 z-10 mb-2 w-44 overflow-hidden rounded-xl bg-white py-1 text-sm shadow-lg ring-1 ring-slate-200">
          {options.map((option) => (
            <label
              key={option.label}
              // Kamera hanya berguna di HP; di komputer pilihannya sama dengan Foto.
              className={`flex cursor-pointer items-center gap-3 px-3 py-2 focus-within:bg-slate-100 hover:bg-slate-50 ${option.capture ? 'pointer-fine:hidden' : ''}`}
            >
              <span
                className={`flex size-8 items-center justify-center rounded-full text-white ${option.color}`}
              >
                <option.icon className="size-4" aria-hidden="true" />
              </span>
              {option.label}
              <input
                type="file"
                accept={option.accept}
                multiple={option.multiple}
                capture={option.capture}
                onChange={choose(option)}
                className="sr-only"
              />
            </label>
          ))}
        </div>
      )}
    </div>
  )
}

/** File yang akan dikirim; teks di kotak tulis menjadi keterangannya. */
function FilePreview({ files, onRemove }) {
  return (
    <ul className="mb-2 flex gap-2 overflow-x-auto rounded-lg bg-white p-2">
      {files.map((item, index) => (
        <li key={item.url} className="relative shrink-0">
          {item.kind === 'image' ? (
            <img src={item.url} alt={item.file.name} className="size-20 rounded-lg object-cover" />
          ) : (
            <span className="flex h-14 max-w-64 items-center gap-2 rounded-lg bg-slate-100 pr-9 pl-3 text-sm">
              <FileText className="size-6 shrink-0 text-brand-700" aria-hidden="true" />
              <span className="min-w-0">
                <span className="block truncate font-medium">{item.file.name}</span>
                <span className="text-xs text-slate-500">{fileSize(item.file.size)}</span>
              </span>
            </span>
          )}
          <button
            type="button"
            onClick={() => onRemove(index)}
            aria-label={`Batal mengirim ${item.file.name}`}
            className="absolute top-1 right-1 rounded-full bg-slate-900/70 p-1 text-white"
          >
            <X className="size-3.5" aria-hidden="true" />
          </button>
        </li>
      ))}
    </ul>
  )
}

function RecordingBar({ recorder, onSend }) {
  const full = recorder.state === 'full'
  return (
    <div className="flex items-center gap-2">
      <button
        type="button"
        onClick={recorder.cancel}
        aria-label="Buang rekaman"
        className="flex size-11 items-center justify-center rounded-full text-red-600 hover:bg-red-50"
      >
        <Trash2 className="size-5" aria-hidden="true" />
      </button>
      <p className="flex min-h-11 flex-1 items-center gap-2 rounded-3xl bg-white px-4 text-sm text-slate-700 ring-1 ring-slate-200">
        <span
          aria-hidden="true"
          className={`size-2.5 rounded-full bg-red-600 ${full ? '' : 'motion-safe:animate-pulse'}`}
        />
        <span className="font-semibold tabular-nums">{clock(recorder.seconds)}</span>
        <span className="truncate text-slate-500">
          {full ? 'Batas waktu tercapai' : `Merekam… maks. ${clock(MAX_AUDIO_SECONDS)}`}
        </span>
      </p>
      <button
        type="button"
        onClick={onSend}
        aria-label="Kirim pesan suara"
        className="flex size-11 shrink-0 items-center justify-center rounded-full bg-brand-600 text-white hover:bg-brand-700"
      >
        <SendHorizontal className="size-5" aria-hidden="true" />
      </button>
    </div>
  )
}

/** Kotak tulis pesan: lampiran, pesan suara, emoji, kutipan balasan, dan tinggi yang mengikuti isi. */
export default function Composer({ reply, onCancelReply, onSend, onTyping, onError }) {
  const [draft, setDraft] = useState('')
  const [files, setFiles] = useState([]) // { file, kind, url, width?, height? }
  const recorder = useVoiceRecorder()
  const inputRef = useRef(null)
  const filesRef = useRef(files)
  const lastTyping = useRef(0)

  useLayoutEffect(() => {
    const input = inputRef.current
    if (!input) return // sedang merekam suara
    input.style.height = 'auto'
    input.style.height = `${Math.min(input.scrollHeight, 128)}px`
  }, [draft, recorder.state])

  useEffect(() => {
    if (reply) inputRef.current?.focus()
  }, [reply])

  // Pratinjau yang belum terkirim dibuang dari memori saat percakapan ditutup.
  useEffect(() => {
    filesRef.current = files
  }, [files])
  useEffect(() => () => filesRef.current.forEach((item) => URL.revokeObjectURL(item.url)), [])

  const addPhotos = async (picked) => {
    onError('')
    const room = MAX_PHOTOS - files.filter((item) => item.kind === 'image').length
    if (picked.length > room) onError(`Maksimal ${MAX_PHOTOS} foto sekali kirim.`)
    const ready = []
    // Satu per satu: memproses banyak foto kamera sekaligus bisa membuat HP kehabisan memori.
    for (const file of picked.slice(0, Math.max(0, room))) {
      const photo = await preparePhoto(file)
      ready.push({ ...photo, kind: 'image', url: URL.createObjectURL(photo.file) })
    }
    setFiles((list) => [...list, ...ready])
    inputRef.current?.focus()
  }

  const addDocument = (file) => {
    const problem = documentError(file)
    onError(problem)
    if (problem) return
    setFiles((list) => [...list, { file, kind: 'document', url: URL.createObjectURL(file) }])
    inputRef.current?.focus()
  }

  const removeFile = (index) => {
    URL.revokeObjectURL(files[index].url)
    setFiles(files.filter((_, i) => i !== index))
  }

  const handlePaste = (event) => {
    const images = [...event.clipboardData.files].filter((file) => file.type.startsWith('image/'))
    if (!images.length) return
    event.preventDefault()
    addPhotos(images)
  }

  const startRecording = () => {
    onError('')
    recorder.start().catch((error) => onError(error.message))
  }

  const sendRecording = async () => {
    const recording = await recorder.finish()
    if (recording) onSend('', { ...recording, kind: 'audio' })
    else onError('Rekaman terlalu pendek.')
  }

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
    if (!body && !files.length) return
    if (files.length) {
      // Setiap file menjadi satu pesan; keterangan ditulis di file pertama.
      files.forEach(({ url, ...upload }, index) => {
        URL.revokeObjectURL(url)
        onSend(index === 0 ? body : '', upload, index === 0)
      })
      setFiles([])
    } else onSend(body)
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
      {files.length > 0 && <FilePreview files={files} onRemove={removeFile} />}
      {recorder.state !== 'idle' ? (
        <RecordingBar recorder={recorder} onSend={sendRecording} />
      ) : (
        <div className="flex items-end gap-1">
          <EmojiPicker onPick={insert} />
          <AttachMenu onPhotos={addPhotos} onDocument={addDocument} />
          <textarea
            ref={inputRef}
            value={draft}
            onChange={(event) => change(event.target.value)}
            onKeyDown={handleKey}
            onPaste={handlePaste}
            rows={1}
            maxLength={2000}
            dir="auto"
            placeholder={files.length ? 'Tambah keterangan' : 'Ketik pesan'}
            aria-label="Ketik pesan"
            className="max-h-32 min-h-11 min-w-0 flex-1 resize-none rounded-3xl border-0 bg-white px-4 py-2.5 text-base ring-1 ring-slate-200 ring-inset focus:ring-2 focus:ring-brand-600 focus:outline-none sm:text-sm sm:leading-6"
          />
          {draft.trim() || files.length ? (
            <button
              type="submit"
              aria-label="Kirim pesan"
              className="flex size-11 shrink-0 items-center justify-center rounded-full bg-brand-600 text-white transition hover:bg-brand-700"
            >
              <SendHorizontal className="size-5" aria-hidden="true" />
            </button>
          ) : (
            <button
              type="button"
              onClick={startRecording}
              aria-label="Rekam pesan suara"
              className="flex size-11 shrink-0 items-center justify-center rounded-full bg-brand-600 text-white transition hover:bg-brand-700"
            >
              <Mic className="size-5" aria-hidden="true" />
            </button>
          )}
        </div>
      )}
    </form>
  )
}
