// Fungsi murni panel pengawas ujian (pages/guru/ProctorTab.jsx).

// Keadaan satu siswa. `now` = jam server (ms) agar tidak tertipu jam komputer pengawas.
export function proctorState(attempt, now) {
  if (!attempt) return { id: 'not_started', label: 'Belum mulai', color: 'gray' }
  if (attempt.status === 'submitted') {
    return attempt.auto_submitted
      ? { id: 'submitted', label: 'Terkumpul otomatis', color: 'red' }
      : { id: 'submitted', label: 'Selesai', color: 'green' }
  }
  if (new Date(attempt.deadline).getTime() <= now) {
    return { id: 'inactive', label: 'Waktu habis', color: 'amber' }
  }
  if (!attempt.online) return { id: 'inactive', label: 'Tidak terhubung', color: 'amber' }
  return { id: 'working', label: 'Mengerjakan', color: 'blue' }
}

export const PROCTOR_FILTERS = [
  { id: 'all', label: 'Semua' },
  { id: 'not_started', label: 'Belum mulai' },
  { id: 'working', label: 'Mengerjakan' },
  { id: 'inactive', label: 'Perlu dicek' },
  { id: 'submitted', label: 'Selesai' },
]

export function countStates(rows, now) {
  const counts = { all: rows.length, not_started: 0, working: 0, inactive: 0, submitted: 0 }
  for (const row of rows) counts[proctorState(row.attempt, now).id] += 1
  return counts
}

export function filterRows(rows, filter, search, now) {
  const term = search.trim().toLowerCase()
  return rows.filter((row) => {
    if (filter !== 'all' && proctorState(row.attempt, now).id !== filter) return false
    if (!term) return true
    const s = row.student
    return [s.full_name, s.nis, s.username].some((v) => v?.toLowerCase().includes(term))
  })
}

// "12:05" sisa waktu; null jika sudah habis.
export function remainingText(deadline, now) {
  const seconds = Math.floor((new Date(deadline).getTime() - now) / 1000)
  if (seconds <= 0) return null
  const h = Math.floor(seconds / 3600)
  const m = Math.floor((seconds % 3600) / 60)
  const s = seconds % 60
  const pad = (n) => String(n).padStart(2, '0')
  return h ? `${h}:${pad(m)}:${pad(s)}` : `${pad(m)}:${pad(s)}`
}

// "baru saja" / "3 menit lalu".
export function lastSeenText(lastSeen, now) {
  const seconds = Math.max(0, Math.floor((now - new Date(lastSeen).getTime()) / 1000))
  if (seconds < 60) return 'baru saja'
  if (seconds < 3600) return `${Math.floor(seconds / 60)} menit lalu`
  return `${Math.floor(seconds / 3600)} jam lalu`
}
