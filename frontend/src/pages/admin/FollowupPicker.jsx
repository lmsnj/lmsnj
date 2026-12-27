import { entryKey, roomsBySubject } from '../../utils/examDocuments'

/** Kotak centang untuk sekelompok peserta: setengah tercentang jika hanya sebagian yang dicetak. */
function GroupCheck({ keys, skip, onToggle, children }) {
  const picked = keys.filter((key) => !skip.has(key)).length
  return (
    <label className="flex items-center gap-2">
      <input
        type="checkbox"
        className="size-4 rounded border-slate-300 text-brand-600"
        checked={picked === keys.length}
        ref={(el) => {
          if (el) el.indeterminate = picked > 0 && picked < keys.length
        }}
        onChange={() => onToggle(keys, picked < keys.length)}
      />
      {children}
      <span className="text-xs text-slate-500">
        {picked}/{keys.length}
      </span>
    </label>
  )
}

/**
 * Pilihan peserta susulan/remedial yang dicetak: per mapel, per kelas, atau per siswa. Yang disimpan adalah
 * daftar yang TIDAK dicentang (`excluded`), jadi peserta baru otomatis ikut.
 */
export default function FollowupPicker({ sessions, excluded, onChange, hint }) {
  const skip = new Set(excluded)
  const groups = roomsBySubject(sessions)
  const all = groups.flatMap((g) => g.keys)
  const toggle = (keys, include) => {
    const next = new Set(skip)
    for (const key of keys) {
      if (include) next.delete(key)
      else next.add(key)
    }
    onChange([...next])
  }
  return (
    <details className="text-sm">
      <summary className="cursor-pointer font-medium text-slate-700">
        Peserta yang dicetak ({all.filter((key) => !skip.has(key)).length}/{all.length} siswa ×
        mapel)
      </summary>
      <p className="mt-2 text-xs text-slate-500">{hint}</p>
      <div className="mt-2 max-h-72 space-y-2 overflow-y-auto">
        <GroupCheck keys={all} skip={skip} onToggle={toggle}>
          <span className="font-medium">Semua</span>
        </GroupCheck>
        <div className="grid gap-2 sm:grid-cols-2 lg:grid-cols-3">
          {groups.map(({ subject, rooms, keys }) => (
            <div key={subject.id} className="rounded-lg p-2 ring-1 ring-slate-200">
              <GroupCheck keys={keys} skip={skip} onToggle={toggle}>
                <span className="font-medium text-slate-800">{subject.name}</span>
              </GroupCheck>
              {rooms.map((room) => (
                <details key={room.assessment.id} className="mt-1 pl-6">
                  <summary className="cursor-pointer text-slate-600">
                    {room.classroom.name} ({room.students.length} siswa)
                  </summary>
                  <div className="space-y-1 py-1 pl-4">
                    <GroupCheck
                      keys={room.students.map((s) => entryKey(room, s))}
                      skip={skip}
                      onToggle={toggle}
                    >
                      Semua {room.classroom.name}
                    </GroupCheck>
                    {room.students.map((student) => {
                      const key = entryKey(room, student)
                      return (
                        <label key={student.id} className="flex items-center gap-2">
                          <input
                            type="checkbox"
                            className="size-4 rounded border-slate-300 text-brand-600"
                            checked={!skip.has(key)}
                            onChange={(e) => toggle([key], e.target.checked)}
                          />
                          {student.full_name}
                        </label>
                      )
                    })}
                  </div>
                </details>
              ))}
            </div>
          ))}
        </div>
      </div>
    </details>
  )
}
