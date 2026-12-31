import { MessageCircle, MessageCirclePlus, Search } from 'lucide-react'
import { useState } from 'react'
import { listTime } from '../../utils/chatFormat'
import { matchesSearch } from '../../utils/listFilters'
import Spinner from '../Spinner'
import ChatAvatar from './ChatAvatar'
import { personMeta } from './personMeta'
import ReadTick from './ReadTick'

function ConversationRow({ conversation, active, onSelect }) {
  const { other, unread, last_message: lastMessage } = conversation
  const showTick = conversation.last_message_is_mine && !conversation.last_message_deleted
  return (
    <button
      type="button"
      onClick={onSelect}
      aria-current={active ? 'true' : undefined}
      className={`flex w-full items-center gap-3 px-3 text-left transition ${active ? 'bg-brand-50' : 'hover:bg-slate-50'}`}
    >
      <ChatAvatar name={other.full_name} group={conversation.is_group} className="size-12" />
      <span className="min-w-0 flex-1 border-b border-slate-100 py-3">
        <span className="flex items-baseline justify-between gap-2">
          <span className="truncate font-semibold text-slate-900">{other.full_name}</span>
          <span
            className={`shrink-0 text-xs ${unread ? 'font-semibold text-brand-700' : 'text-slate-500'}`}
          >
            {listTime(conversation.last_message_at)}
          </span>
        </span>
        <span className="mt-0.5 flex items-center gap-1">
          {showTick && <ReadTick state={conversation.last_message_read ? 'read' : 'sent'} />}
          <span
            className={`min-w-0 flex-1 truncate text-sm ${unread ? 'font-medium text-slate-800' : 'text-slate-500'} ${conversation.last_message_deleted ? 'italic' : ''}`}
          >
            {lastMessage ?? personMeta(other)}
          </span>
          {unread > 0 && (
            <span
              aria-label={`${unread} pesan belum dibaca`}
              className="flex h-5 min-w-5 shrink-0 items-center justify-center rounded-full bg-brand-600 px-1.5 text-[11px] font-bold text-white"
            >
              {unread > 99 ? '99+' : unread}
            </span>
          )}
        </span>
      </span>
    </button>
  )
}

const FILTERS = {
  all: () => true,
  unread: (c) => c.unread > 0,
  group: (c) => c.is_group,
}

/** Daftar percakapan: judul, tombol pesan baru, pencarian, penyaring belum dibaca & grup. */
export default function ConversationList({ conversations, loading, activeId, onSelect, onNew }) {
  const [search, setSearch] = useState('')
  const [filter, setFilter] = useState('all')
  const shown = conversations.filter(
    (c) => matchesSearch(c.other.full_name, search) && FILTERS[filter](c),
  )
  const unreadChats = conversations.filter((c) => c.unread > 0).length
  return (
    <div className="flex h-full flex-col bg-white">
      <div className="px-3 pt-3 pb-2">
        <div className="flex items-center justify-between">
          <h1 className="px-1 text-xl font-extrabold text-slate-900">Obrolan</h1>
          <button
            type="button"
            onClick={onNew}
            className="flex items-center gap-1.5 rounded-full bg-brand-600 px-3.5 py-2 text-sm font-semibold text-white hover:bg-brand-700"
          >
            <MessageCirclePlus className="size-4" aria-hidden="true" /> Pesan Baru
          </button>
        </div>
        <label className="mt-3 flex items-center gap-2 rounded-full bg-slate-100 px-4 py-2 focus-within:ring-2 focus-within:ring-brand-600">
          <Search className="size-4 shrink-0 text-slate-500" aria-hidden="true" />
          <input
            type="search"
            value={search}
            onChange={(event) => setSearch(event.target.value)}
            placeholder="Cari nama..."
            aria-label="Cari percakapan"
            className="min-w-0 flex-1 border-0 bg-transparent p-0 text-base focus:ring-0 focus:outline-none sm:text-sm"
          />
        </label>
        <div className="mt-2 flex gap-2">
          {[
            ['all', 'Semua'],
            ['unread', unreadChats ? `Belum dibaca (${unreadChats})` : 'Belum dibaca'],
            ...(conversations.some((c) => c.is_group) ? [['group', 'Grup']] : []),
          ].map(([value, label]) => (
            <button
              key={label}
              type="button"
              aria-pressed={filter === value}
              onClick={() => setFilter(value)}
              className={`rounded-full px-3 py-1 text-sm font-medium ${filter === value ? 'bg-brand-100 text-brand-800' : 'bg-slate-100 text-slate-600 hover:bg-slate-200'}`}
            >
              {label}
            </button>
          ))}
        </div>
      </div>
      <div className="min-h-0 flex-1 overflow-y-auto">
        {loading && !conversations.length ? (
          <div className="py-10 text-center text-brand-600">
            <Spinner />
          </div>
        ) : shown.length === 0 ? (
          <div className="p-6 text-center">
            <MessageCircle className="mx-auto size-10 text-slate-300" aria-hidden="true" />
            <p className="mt-3 text-sm text-slate-500">
              {conversations.length
                ? 'Tidak ada percakapan yang cocok.'
                : 'Belum ada percakapan. Tekan “Pesan Baru” untuk memulai.'}
            </p>
          </div>
        ) : (
          <ul>
            {shown.map((c) => (
              <li key={c.id}>
                <ConversationRow
                  conversation={c}
                  active={c.id === activeId}
                  onSelect={() => onSelect(c)}
                />
              </li>
            ))}
          </ul>
        )}
      </div>
    </div>
  )
}
