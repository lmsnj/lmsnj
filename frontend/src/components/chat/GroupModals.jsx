import { chatApi } from '../../api/chat'
import useFetch from '../../hooks/useFetch'
import Alert from '../Alert'
import Modal from '../Modal'
import Spinner from '../Spinner'
import ChatAvatar from './ChatAvatar'

function PeopleList({ title, people, empty, note }) {
  return (
    <section className="mb-4 last:mb-0">
      <h3 className="text-sm font-semibold text-slate-900">
        {title} ({people.length})
      </h3>
      {people.length ? (
        <ul className="mt-1 divide-y divide-slate-100">
          {people.map((person) => (
            <li key={person.id} className="flex items-center gap-3 py-2">
              <ChatAvatar name={person.full_name} className="size-8 text-xs" />
              <span className="min-w-0 flex-1 truncate text-sm text-slate-800">
                {person.full_name}
              </span>
              {note?.(person) && (
                <span className="rounded-full bg-brand-100 px-2 py-0.5 text-xs font-medium text-brand-800">
                  {note(person)}
                </span>
              )}
            </li>
          ))}
        </ul>
      ) : (
        <p className="mt-1 text-sm text-slate-500">{empty}</p>
      )}
    </section>
  )
}

function Loading({ request }) {
  return request.error ? (
    <Alert type="error">{request.error}</Alert>
  ) : (
    <div className="py-8 text-center text-brand-600">
      <Spinner />
    </div>
  )
}

/** Anggota grup kelas. */
export function MembersModal({ conversation, onClose }) {
  const members = useFetch(chatApi.members, conversation.id)
  return (
    <Modal open title={conversation.other.full_name} onClose={onClose}>
      {members.data ? (
        <>
          <p className="mb-4 text-sm text-slate-600">
            Guru yang mengajar di kelas ini dan wali kelasnya bisa mengirim pesan. Siswa hanya
            membaca. Anggota mengikuti data kelas.
          </p>
          <PeopleList
            title="Guru"
            people={members.data.teachers}
            empty="Belum ada guru di kelas ini."
            note={(person) => person.is_homeroom && 'Wali kelas'}
          />
          <PeopleList
            title="Siswa"
            people={members.data.students}
            empty="Belum ada siswa di kelas ini."
          />
        </>
      ) : (
        <Loading request={members} />
      )}
    </Modal>
  )
}

/** Siswa yang belum & sudah membaca satu pesan (khusus guru). */
export function ReadersModal({ conversation, message, onClose }) {
  const readers = useFetch(chatApi.readers, { id: conversation.id, messageId: message.id })
  return (
    <Modal open title="Dibaca oleh" onClose={onClose}>
      {readers.data ? (
        <>
          <PeopleList
            title="Belum membaca"
            people={readers.data.unread}
            empty="Semua siswa sudah membaca. 🎉"
          />
          <PeopleList
            title="Sudah membaca"
            people={readers.data.read}
            empty="Belum ada siswa yang membaca."
          />
        </>
      ) : (
        <Loading request={readers} />
      )}
    </Modal>
  )
}
