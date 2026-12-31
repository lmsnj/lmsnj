import { ArrowLeft, ChevronDown, Users } from 'lucide-react'
import { useCallback, useEffect, useLayoutEffect, useRef, useState } from 'react'
import { chatApi } from '../../api/chat'
import useAuth from '../../hooks/useAuth'
import usePolling from '../../hooks/usePolling'
import {
  applySync,
  firstUnreadId,
  isDeletable,
  mergeMessages,
  presenceText,
  threadRows,
} from '../../utils/chatFormat'
import { messageSummary } from '../../utils/chatFiles'
import { getErrorMessage } from '../../utils/errors'
import Alert from '../Alert'
import DeleteDialog from '../DeleteDialog'
import Spinner from '../Spinner'
import ChatAvatar from './ChatAvatar'
import Composer from './Composer'
import { MembersModal, ReadersModal } from './GroupModals'
import MessageBubble from './MessageBubble'
import { personMeta } from './personMeta'

const SYNC_MS = 3000
const PAGE_SIZE = 100 // sama dengan HISTORY_LIMIT di backend
const NEAR_BOTTOM_PX = 120

function Pill({ children, className = 'bg-white text-slate-600' }) {
  return (
    <p className="my-3 text-center">
      <span
        className={`inline-block rounded-lg px-3 py-1 text-xs font-medium shadow-sm ${className}`}
      >
        {children}
      </span>
    </p>
  )
}

/** Isi satu percakapan. Di HP menutupi seluruh layar, di layar lebar menjadi panel kanan. */
export default function ChatThread({ conversation, onBack, onActivity, onPrivate }) {
  const { user } = useAuth()
  const other = conversation.other
  const isGroup = conversation.is_group
  const [messages, setMessages] = useState(null)
  const [pending, setPending] = useState([]) // pesan yang belum diterima server
  const [firstUnread, setFirstUnread] = useState(null)
  const [hasOlder, setHasOlder] = useState(false)
  const [loadingOlder, setLoadingOlder] = useState(false)
  const [status, setStatus] = useState(null)
  const [reply, setReply] = useState(null)
  const [deleting, setDeleting] = useState(null)
  const [error, setError] = useState('')
  const [showMembers, setShowMembers] = useState(false)
  const [readersOf, setReadersOf] = useState(null)
  const [highlighted, setHighlighted] = useState(null)
  const [atBottom, setAtBottom] = useState(true)
  const [missed, setMissed] = useState(0) // pesan masuk saat pembaca sedang di atas
  const scrollRef = useRef(null)
  const stickRef = useRef(true)
  const olderHeight = useRef(null)
  // Id terakhir yang diterima dari SERVER lewat pengecekan. Bukan id pesan yang baru dikirim: pesan
  // lawan bicara yang masuk sesaat sebelumnya bisa terlewat.
  const syncedId = useRef(0)
  const sendQueue = useRef(Promise.resolve())
  const pendingKey = useRef(0)
  const unreadAtOpen = useRef(conversation.unread)

  useEffect(() => {
    let ignore = false
    chatApi
      .messages(conversation.id)
      .then((data) => {
        if (ignore) return
        syncedId.current = data.at(-1)?.id ?? 0
        setFirstUnread(firstUnreadId(data, user.id, unreadAtOpen.current))
        setHasOlder(data.length === PAGE_SIZE)
        setMessages(data)
      })
      .catch((err) => !ignore && setError(getErrorMessage(err)))
    return () => {
      ignore = true
    }
  }, [conversation.id, user.id])

  const sync = useCallback(async () => {
    const data = await chatApi.sync(conversation.id, syncedId.current).catch(() => null)
    if (!data) return // jaringan putus sebentar: dicoba lagi di pengecekan berikutnya
    syncedId.current = Math.max(syncedId.current, data.messages.at(-1)?.id ?? 0)
    setStatus(data.other)
    setMessages((current) => applySync(current ?? [], data, user.id))
    const incoming = data.messages.filter((m) => m.sender !== user.id).length
    if (incoming) {
      if (!stickRef.current) setMissed((count) => count + incoming)
      onActivity()
    }
  }, [conversation.id, onActivity, user.id])
  usePolling(sync, SYNC_MS, Boolean(messages), true)

  // Tetap di bawah saat ada pesan baru, kecuali pembaca sedang menggulir ke atas. Setelah memuat
  // pesan lama, posisi baca dipertahankan.
  useLayoutEffect(() => {
    const box = scrollRef.current
    if (olderHeight.current !== null) {
      box.scrollTop += box.scrollHeight - olderHeight.current
      olderHeight.current = null
    } else if (stickRef.current) {
      box.scrollTop = box.scrollHeight
    }
  }, [messages, pending, reply, status?.typing])

  // Kotak mengecil saat keyboard HP muncul: pesan terakhir tetap terlihat.
  useEffect(() => {
    const box = scrollRef.current
    const observer = new ResizeObserver(() => {
      if (stickRef.current) box.scrollTop = box.scrollHeight
    })
    observer.observe(box)
    return () => observer.disconnect()
  }, [])

  const loadOlder = async () => {
    if (loadingOlder || !hasOlder || !messages?.length) return
    setLoadingOlder(true)
    try {
      const older = await chatApi.older(conversation.id, messages[0].id)
      olderHeight.current = scrollRef.current?.scrollHeight ?? null
      setHasOlder(older.length === PAGE_SIZE)
      setMessages((current) => mergeMessages(current, older))
    } catch (err) {
      setError(getErrorMessage(err))
    } finally {
      setLoadingOlder(false)
    }
  }

  const handleScroll = (event) => {
    const box = event.currentTarget
    const bottom = box.scrollHeight - box.scrollTop - box.clientHeight < NEAR_BOTTOM_PX
    stickRef.current = bottom
    setAtBottom(bottom)
    if (bottom) setMissed(0)
    if (box.scrollTop < 80 && !error) loadOlder()
  }

  const toBottom = () => {
    stickRef.current = true
    scrollRef.current.scrollTop = scrollRef.current.scrollHeight
  }

  const deliver = (item) => {
    setError('')
    // Dikirim satu per satu agar urutan pesan sama dengan urutan mengetik.
    sendQueue.current = sendQueue.current.then(async () => {
      try {
        const message = item.upload
          ? await chatApi.sendFile(
              conversation.id,
              item.upload,
              item.body,
              item.reply_to?.id,
              (progress) =>
                setPending((list) => list.map((p) => (p.id === item.id ? { ...p, progress } : p))),
            )
          : await chatApi.send(conversation.id, item.body, item.reply_to?.id)
        if (item.localUrl) URL.revokeObjectURL(item.localUrl)
        setMessages((current) => mergeMessages(current ?? [], [message]))
        setPending((list) => list.filter((p) => p.id !== item.id))
        onActivity()
      } catch (err) {
        setPending((list) =>
          list.map((p) => (p.id === item.id ? { ...p, failed: true, progress: null } : p)),
        )
        setError(
          err.response?.status === 429
            ? 'Terlalu banyak pesan dalam waktu singkat. Tunggu sebentar.'
            : getErrorMessage(err),
        )
      }
    })
  }

  // upload: { file, kind, duration?, width?, height? } untuk foto, dokumen, dan pesan suara.
  const send = (body, upload = null, quoted = true) => {
    pendingKey.current += 1
    const item = {
      id: `kirim-${pendingKey.current}`,
      sender: user.id,
      body,
      reply_to: quoted ? reply : null,
      created_at: new Date().toISOString(),
      upload,
      attachment: upload && { ...upload, name: upload.file.name, size: upload.file.size },
      localUrl: upload && URL.createObjectURL(upload.file),
    }
    stickRef.current = true
    setFirstUnread(null)
    setReply(null)
    setPending((list) => [...list, item])
    deliver(item)
  }

  const retry = (item) => {
    setPending((list) => list.map((p) => (p.id === item.id ? { ...p, failed: false } : p)))
    deliver(item)
  }

  const nameOf = (message) => (message.sender === user.id ? 'Anda' : message.sender_name)

  const openQuote = (id) => {
    const element = document.getElementById(`pesan-${id}`)
    if (!element) {
      setError('Pesan itu sudah lama. Gulir ke atas untuk memuatnya.')
      return
    }
    setError('')
    element.scrollIntoView({ block: 'center' })
    setHighlighted(id)
    setTimeout(() => setHighlighted((current) => (current === id ? null : current)), 1500)
  }

  const copy = (message) =>
    navigator.clipboard
      .writeText(message.body)
      .catch(() => setError('Teks tidak bisa disalin di browser ini.'))

  const menuFor = (message) => {
    if (message.deleted) return null
    const mine = message.sender === user.id
    return {
      canReply: conversation.can_send,
      onReply: () =>
        setReply({
          id: message.id,
          sender: message.sender,
          sender_name: message.sender_name,
          body: messageSummary(message),
          name: nameOf(message),
        }),
      onPrivate: isGroup && !mine ? () => onPrivate({ id: message.sender }) : null,
      onReaders: isGroup && conversation.can_send ? () => setReadersOf(message) : null,
      onCopy: message.body ? () => copy(message) : null,
      onDelete: mine && isDeletable(message) ? () => setDeleting(message) : null,
    }
  }

  const presence = presenceText(status)

  return (
    <div className="fixed inset-0 z-40 flex h-dvh flex-col bg-white md:static md:z-auto md:h-full">
      <div className="flex items-center gap-3 border-b border-slate-200 bg-white px-3 py-2.5">
        <button
          type="button"
          onClick={onBack}
          className="-mr-1 rounded-full p-2 text-slate-600 hover:bg-slate-100 md:hidden"
          aria-label="Kembali ke daftar percakapan"
        >
          <ArrowLeft className="size-5" aria-hidden="true" />
        </button>
        <ChatAvatar name={other.full_name} group={isGroup} className="size-10 text-sm" />
        <div className="min-w-0">
          <p className="truncate font-semibold text-slate-900">{other.full_name}</p>
          <p className="truncate text-xs text-slate-500">
            {presence && (
              <span className={status.typing || status.online ? 'font-semibold text-ok-700' : ''}>
                {presence} ·{' '}
              </span>
            )}
            {isGroup ? 'Guru mengirim, siswa membaca' : personMeta(other)}
          </p>
        </div>
        {isGroup && (
          <button
            type="button"
            onClick={() => setShowMembers(true)}
            className="ml-auto flex shrink-0 items-center gap-1.5 rounded-full px-3 py-2 text-sm font-medium text-brand-700 hover:bg-brand-50"
          >
            <Users className="size-4" aria-hidden="true" /> Anggota
          </button>
        )}
      </div>

      <div className="relative min-h-0 flex-1">
        <div
          ref={scrollRef}
          onScroll={handleScroll}
          className="chat-wallpaper h-full overflow-y-auto overscroll-contain px-2 py-3 sm:px-6"
        >
          {!messages ? (
            !error && (
              <div className="py-10 text-center text-brand-600">
                <Spinner />
              </div>
            )
          ) : (
            <>
              {hasOlder && (
                <p className="mb-2 text-center">
                  <button
                    type="button"
                    onClick={loadOlder}
                    disabled={loadingOlder}
                    className="rounded-lg bg-white px-3 py-1.5 text-xs font-semibold text-brand-700 shadow-sm"
                  >
                    {loadingOlder ? 'Memuat...' : 'Muat pesan lama'}
                  </button>
                </p>
              )}
              {!messages.length && !pending.length && (
                <Pill>
                  {isGroup
                    ? 'Belum ada pesan di grup ini.'
                    : 'Belum ada pesan. Mulai percakapan dengan sopan. 🙂'}
                </Pill>
              )}
              {threadRows(messages, firstUnread).map((row) => {
                if (row.type === 'day') return <Pill key={row.key}>{row.label}</Pill>
                if (row.type === 'unread') {
                  return (
                    <Pill key={row.key} className="bg-brand-600 text-white">
                      Pesan belum dibaca
                    </Pill>
                  )
                }
                const { message } = row
                const mine = message.sender === user.id
                return (
                  <MessageBubble
                    key={row.key}
                    message={message}
                    mine={mine}
                    first={row.first}
                    tick={mine ? (message.read_at ? 'read' : 'sent') : null}
                    quoteName={message.reply_to && nameOf(message.reply_to)}
                    senderName={isGroup && !mine && row.first ? message.sender_name : null}
                    highlighted={highlighted === message.id}
                    menu={menuFor(message)}
                    fileUrl={chatApi.fileUrl(conversation.id, message.id)}
                    onOpenQuote={openQuote}
                  />
                )
              })}
              {pending.map((item) => (
                <MessageBubble
                  key={item.id}
                  message={item}
                  mine
                  first={false}
                  tick={item.failed ? 'failed' : 'sending'}
                  progress={item.progress}
                  quoteName={item.reply_to?.name}
                  onOpenQuote={openQuote}
                  onRetry={item.failed ? () => retry(item) : null}
                />
              ))}
              {status?.typing && (
                <div className="mt-2 flex px-2" aria-hidden="true">
                  <span className="flex gap-1 rounded-xl rounded-tl-none bg-white px-3.5 py-3 shadow-sm">
                    {[0, 150, 300].map((delay) => (
                      <span
                        key={delay}
                        style={{ animationDelay: `${delay}ms` }}
                        className="size-2 rounded-full bg-slate-400 motion-safe:animate-bounce"
                      />
                    ))}
                  </span>
                </div>
              )}
            </>
          )}
        </div>
        {!atBottom && (
          <button
            type="button"
            onClick={toBottom}
            aria-label={missed ? `${missed} pesan baru, ke pesan terakhir` : 'Ke pesan terakhir'}
            className="absolute right-4 bottom-4 flex size-10 items-center justify-center rounded-full bg-white text-slate-600 shadow-md ring-1 ring-slate-200"
          >
            <ChevronDown className="size-5" aria-hidden="true" />
            {missed > 0 && (
              <span className="absolute -top-1.5 -right-1 flex h-5 min-w-5 items-center justify-center rounded-full bg-brand-600 px-1 text-[11px] font-bold text-white">
                {missed}
              </span>
            )}
          </button>
        )}
      </div>

      {error && (
        <div className="bg-slate-100 px-3 pt-2">
          <Alert type="error">{error}</Alert>
        </div>
      )}
      {conversation.can_send ? (
        <Composer
          reply={reply}
          onCancelReply={() => setReply(null)}
          onSend={send}
          onError={setError}
          onTyping={() => !isGroup && chatApi.typing(conversation.id).catch(() => {})}
        />
      ) : (
        <p className="bg-slate-100 p-3 text-center text-sm text-slate-600">
          {isGroup
            ? 'Hanya guru dan wali kelas yang bisa mengirim di grup ini. Ingin bertanya? Tekan panah di pesan guru, lalu “Kirim pesan pribadi”.'
            : 'Anda tidak bisa lagi mengirim pesan ke pengguna ini (misalnya siswa sudah pindah kelas).'}
        </p>
      )}

      {showMembers && (
        <MembersModal conversation={conversation} onClose={() => setShowMembers(false)} />
      )}
      {readersOf && (
        <ReadersModal
          conversation={conversation}
          message={readersOf}
          onClose={() => setReadersOf(null)}
        />
      )}

      <DeleteDialog
        item={deleting}
        title="Hapus pesan?"
        message={() =>
          `Pesan akan hilang dari layar ${isGroup ? 'semua anggota' : 'Anda berdua'}. Salinannya tetap tersimpan untuk pemeriksaan sekolah.`
        }
        onDelete={(message) => chatApi.remove(conversation.id, message.id)}
        onDeleted={(message) => {
          setMessages((current) =>
            applySync(current, { messages: [], read_up_to: 0, deleted: [message.id] }, user.id),
          )
          if (reply?.id === message.id) setReply(null)
          setDeleting(null)
          onActivity()
        }}
        onClose={() => setDeleting(null)}
      />
    </div>
  )
}
