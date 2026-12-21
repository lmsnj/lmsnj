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
  { id: 'violations', label: 'Keluar halaman' },
]

export function countStates(rows, now) {
  const counts = {
    all: rows.length,
    not_started: 0,
    working: 0,
    inactive: 0,
    submitted: 0,
    violations: 0, // siswa yang sama juga terhitung di keadaannya
  }
  for (const row of rows) {
    counts[proctorState(row.attempt, now).id] += 1
    if (row.attempt?.violation_count > 0) counts.violations += 1
  }
  return counts
}

export function filterRows(rows, filter, search, now) {
  const term = search.trim().toLowerCase()
  return rows.filter((row) => {
    if (filter === 'violations') {
      if (!row.attempt?.violation_count) return false
    } else if (filter !== 'all' && proctorState(row.attempt, now).id !== filter) return false
    if (!term) return true
    const s = row.student
    return [s.full_name, s.nis, s.username].some((v) => v?.toLowerCase().includes(term))
  })
}

export const PROCTOR_SORTS = [
  { value: 'name', label: 'Nama A-Z' },
  { value: 'attention', label: 'Perlu perhatian dulu' },
  { value: 'progress', label: 'Paling sedikit dijawab' },
]

// Makin besar makin perlu didatangi pengawas.
function attentionScore({ attempt }, now) {
  const state = proctorState(attempt, now).id
  if (state === 'submitted') return attempt.auto_submitted ? 50 : -1
  if (state === 'not_started') return 10
  const violations = Math.min(attempt.violation_count || 0, 9)
  return (attempt.other_device_at ? 200 : 0) + (state === 'inactive' ? 100 : 0) + violations * 5 + 1
}

export function sortRows(rows, sort, now) {
  const byName = (a, b) => a.student.full_name.localeCompare(b.student.full_name, 'id')
  // Yang sudah selesai tidak perlu didorong lagi, jadi di akhir.
  const progress = ({ attempt }) =>
    attempt?.status === 'submitted' ? Infinity : (attempt?.answered ?? 0)
  return [...rows].sort((a, b) => {
    if (sort === 'attention') return attentionScore(b, now) - attentionScore(a, now) || byName(a, b)
    if (sort === 'progress') {
      const [pa, pb] = [progress(a), progress(b)]
      return pa === pb ? byName(a, b) : pa - pb
    }
    return byName(a, b)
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
