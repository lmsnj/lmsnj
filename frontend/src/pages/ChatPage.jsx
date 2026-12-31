import { MessagesSquare } from 'lucide-react'
import { useState } from 'react'
import { chatApi } from '../api/chat'
import Alert from '../components/Alert'
import ChatThread from '../components/chat/ChatThread'
import ContactPicker from '../components/chat/ContactPicker'
import ConversationList from '../components/chat/ConversationList'
import useFetch from '../hooks/useFetch'
import usePolling from '../hooks/usePolling'
import useQueryFlag from '../hooks/useQueryFlag'
import { getErrorMessage } from '../utils/errors'

const LIST_POLL_MS = 10000

// Ruang Obrolan: pesan langsung antar pengguna & grup kelas (aturan siapa-boleh-dengan-siapa ada di backend).
export default function ChatPage() {
  const openPicker = useQueryFlag('baru') === '1'
  // ?c=<id> dari pemberitahuan pesan baru: langsung buka percakapan itu.
  const linkedId = useQueryFlag('c')
  const [picking, setPicking] = useState(openPicker)
  // undefined = belum memilih (boleh memakai ?c=), null = sengaja menutup percakapan (tombol kembali).
  const [selected, setSelected] = useState(undefined)
  const [error, setError] = useState('')
  const conversations = useFetch(chatApi.conversations)
  usePolling(conversations.reload, LIST_POLL_MS)

  const pick = async (person) => {
    setPicking(false)
    setError('')
    try {
      const conversation = await chatApi.start(person.id)
      setSelected(conversation)
      conversations.reload()
    } catch (err) {
      setError(getErrorMessage(err))
    }
  }

  const list = conversations.data ?? []
  const linked =
    selected === undefined && linkedId ? list.find((c) => String(c.id) === linkedId) : null
  // Data percakapan terpilih diperbarui dari daftar (mis. status can_send).
  const active = selected ?? linked
  const current = active && (list.find((c) => c.id === active.id) ?? active)

  return (
    <>
      <Alert type="error" className="mb-3">
        {error || conversations.error}
      </Alert>
      {/* Di HP memenuhi layar di bawah bar atas (margin negatif membatalkan jarak tepi halaman). */}
      <div className="-mx-4 -my-6 grid h-[calc(100dvh-4rem)] grid-rows-[minmax(0,1fr)] overflow-hidden bg-white sm:mx-0 sm:my-0 sm:h-[calc(100dvh-8rem)] sm:min-h-[28rem] sm:rounded-2xl sm:shadow-sm sm:ring-1 sm:ring-slate-200 md:grid-cols-[20rem_1fr] xl:grid-cols-[24rem_1fr]">
        <aside className="min-h-0 min-w-0 border-slate-200 md:border-r">
          <ConversationList
            conversations={list}
            loading={conversations.loading}
            activeId={current?.id}
            onSelect={setSelected}
            onNew={() => setPicking(true)}
          />
        </aside>
        <section className={`min-h-0 min-w-0 ${current ? '' : 'hidden md:block'}`}>
          {current ? (
            <ChatThread
              key={current.id}
              conversation={current}
              onBack={() => setSelected(null)}
              onActivity={conversations.reload}
              onPrivate={pick}
            />
          ) : (
            <div className="chat-wallpaper flex h-full flex-col items-center justify-center p-6 text-center">
              <MessagesSquare className="size-16 text-brand-600" aria-hidden="true" />
              <p className="mt-4 text-lg font-semibold text-slate-900">Pilih percakapan</p>
              <p className="mt-1 max-w-xs text-sm text-slate-600">
                Buka percakapan di sebelah kiri, atau tekan “Pesan Baru”.
              </p>
            </div>
          )}
        </section>
      </div>

      {picking && <ContactPicker onClose={() => setPicking(false)} onPick={pick} />}
    </>
  )
}
