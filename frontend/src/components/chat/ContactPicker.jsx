import { useState } from 'react'
import { chatApi } from '../../api/chat'
import useDebounce from '../../hooks/useDebounce'
import useFetch from '../../hooks/useFetch'
import Modal from '../Modal'
import Spinner from '../Spinner'
import TextField from '../TextField'
import ChatAvatar from './ChatAvatar'
import { personMeta } from './personMeta'

export default function ContactPicker({ onClose, onPick }) {
  const [search, setSearch] = useState('')
  const debounced = useDebounce(search, 300)
  const contacts = useFetch(chatApi.contacts, debounced)
  return (
    <Modal open title="Pesan Baru" onClose={onClose}>
      <TextField
        placeholder="Cari nama..."
        value={search}
        onChange={(event) => setSearch(event.target.value)}
        aria-label="Cari kontak"
        autoFocus
      />
      <p className="mt-2 text-xs text-slate-500">
        Siswa dapat mengirim pesan ke admin, wali kelas, dan guru yang mengajar di kelasnya.
      </p>
      <ul className="mt-3 max-h-80 divide-y divide-slate-100 overflow-y-auto">
        {contacts.loading && !contacts.data ? (
          <li className="py-6 text-center text-brand-600">
            <Spinner />
          </li>
        ) : !contacts.data?.length ? (
          <li className="py-6 text-center text-sm text-slate-500">Tidak ada kontak yang cocok.</li>
        ) : (
          contacts.data.map((person) => (
            <li key={person.id}>
              <button
                type="button"
                onClick={() => onPick(person)}
                className="flex w-full items-center gap-3 px-2 py-2.5 text-left hover:bg-slate-50"
              >
                <ChatAvatar name={person.full_name} className="size-9 text-sm" />
                <span className="min-w-0">
                  <span className="block truncate font-medium text-slate-900">
                    {person.full_name}
                  </span>
                  <span className="block truncate text-xs text-slate-500">
                    {personMeta(person)}
                  </span>
                </span>
              </button>
            </li>
          ))
        )}
      </ul>
    </Modal>
  )
}
