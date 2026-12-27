// Dokumen ujian panitia (Daftar Hadir, Berita Acara, Daftar Siswa per Lab): fungsi murni.
// Data dari GET /api/assessments/exam-documents/ (apps/assessments/exam_documents.py).

export const DOCUMENT_KINDS = [
  { id: 'hadir', label: 'Daftar Hadir' },
  { id: 'berita', label: 'Berita Acara' },
  { id: 'lab', label: 'Daftar Siswa per Sesi (tempel di lab)' },
]

// Ujian yang dibuatkan dokumen: `id` di alamat halaman (?ujian=), `api` = ?type= endpoint, `title` = tambahan
// judul lembar.
export const EXAM_TYPES = [
  { id: 'utama', api: 'main', label: 'Ujian utama', title: '' },
  { id: 'susulan', api: 'makeup', label: 'Susulan', title: 'Susulan' },
  { id: 'remedial', api: 'remedial', label: 'Remedial', title: 'Remedial' },
]

// Pilihan "tulis tangan": nama pengawas dikosongkan agar pengawas pengganti menulis namanya sendiri.
export const MANUAL = 'manual'

const DAYS = ['Ahad', 'Senin', 'Selasa', 'Rabu', 'Kamis', 'Jumat', 'Sabtu']
const MONTHS = [
  'Januari',
  'Februari',
  'Maret',
  'April',
  'Mei',
  'Juni',
  'Juli',
  'Agustus',
  'September',
  'Oktober',
  'November',
  'Desember',
]
const UNITS = [
  '',
  'satu',
  'dua',
  'tiga',
  'empat',
  'lima',
  'enam',
  'tujuh',
  'delapan',
  'sembilan',
  'sepuluh',
  'sebelas',
]

/** Angka 0-9999 dalam kata Bahasa Indonesia (untuk kalimat berita acara). */
export function spellNumber(n) {
  if (n === 0) return 'nol'
  if (n < 12) return UNITS[n]
  if (n < 20) return `${UNITS[n - 10]} belas`
  if (n < 100) {
    const rest = n % 10
    return `${UNITS[Math.floor(n / 10)]} puluh${rest ? ` ${UNITS[rest]}` : ''}`
  }
  if (n < 1000) {
    const head = n < 200 ? 'seratus' : `${UNITS[Math.floor(n / 100)]} ratus`
    return n % 100 ? `${head} ${spellNumber(n % 100)}` : head
  }
  const head = n < 2000 ? 'seribu' : `${spellNumber(Math.floor(n / 1000))} ribu`
  return n % 1000 ? `${head} ${spellNumber(n % 1000)}` : head
}

/** Bagian tanggal 'YYYY-MM-DD': hari, tanggal panjang, dan versi terbilang. */
export function dateParts(key) {
  const [year, month, day] = key.split('-').map(Number)
  const weekday = DAYS[new Date(Date.UTC(year, month - 1, day)).getUTCDay()]
  return {
    weekday,
    long: `${day} ${MONTHS[month - 1]} ${year}`,
    words: {
      day: spellNumber(day),
      month: MONTHS[month - 1],
      year: spellNumber(year),
    },
  }
}

/** Jam HH.MM di zona sekolah dari waktu ISO. */
export function clock(iso) {
  return new Intl.DateTimeFormat('id-ID', {
    timeZone: 'Asia/Jakarta',
    hour: '2-digit',
    minute: '2-digit',
    hour12: false,
  })
    .format(new Date(iso))
    .replace(':', '.')
}

export function sessionLabel(session) {
  if (session.label) return session.label
  return session.number ? `Sesi ${session.number}` : `Pukul ${session.time}`
}

/** Waktu ruang: jam dibuka sampai jam dibuka + durasi (maks. tenggat). */
export function roomTime(assessment) {
  const opens = new Date(assessment.opens_at)
  const due = new Date(assessment.due_at)
  const byDuration = assessment.duration_minutes
    ? new Date(opens.getTime() + assessment.duration_minutes * 60000)
    : due
  const end = byDuration < due ? byDuration : due
  return `${clock(assessment.opens_at)} – ${clock(end.toISOString())}`
}

/** Kehadiran ruang dari data ujian: punya pengerjaan = hadir. */
export function attendance(students) {
  const absent = students.filter((s) => s.status === 'absent')
  return { total: students.length, present: students.length - absent.length, absent }
}

/**
 * Pengawas yang dicetak untuk satu ruang. `choice` = pilihan panitia di halaman cetak (daftar id guru
 * atau MANUAL per kolom tanda tangan), tanpa pilihan = pengawas dari Jadwal Ujian. Hasil: daftar
 * { id, full_name, nip } atau null (dikosongkan, ditulis tangan). Minimal satu kolom tanda tangan.
 */
export function proctorSlots(room, choice, teachers) {
  const byId = new Map(teachers.map((t) => [t.id, t]))
  for (const p of room.proctors) byId.set(p.id, p)
  const picks = choice?.length ? choice : room.proctors.map((p) => p.id)
  const slots = picks.map((pick) => (pick === MANUAL ? null : (byId.get(pick) ?? null)))
  return slots.length ? slots : [null]
}

/** True jika pilihan cetak berbeda dengan pengawas yang tersimpan di sistem. */
export function proctorsChanged(room, choice) {
  if (!choice?.length) return false
  const ids = choice.filter((pick) => pick !== MANUAL)
  const saved = room.proctors.map((p) => p.id)
  return ids.length !== saved.length || ids.some((id, index) => id !== saved[index])
}

/** Sesi yang dicetak: semua, atau satu nomor/jam (`filter` = time sesi). */
export function filterSessions(sessions, filter) {
  return filter ? sessions.filter((s) => s.time === filter) : sessions
}

/** Pasangan [kiri, kanan] untuk tabel dua kolom (daftar siswa lab yang panjang tetap satu halaman). */
export function splitColumns(items, threshold = 24) {
  if (items.length <= threshold) return [items, []]
  const half = Math.ceil(items.length / 2)
  return [items.slice(0, half), items.slice(half)]
}

/**
 * Daftar Siswa per Lab (ditempel, lab bebas): satu lembar per SESI, siswa dikelompokkan per kelas tanpa mapel.
 * Kelas yang punya lebih dari satu asesmen di sesi yang sama hanya muncul sekali; siswanya digabung karena
 * peserta susulan/remedial bisa berbeda tiap mapel.
 */
export function sessionClasses(session) {
  const byClass = new Map()
  for (const room of session.rooms) {
    const entry = byClass.get(room.classroom.id) ?? {
      classroom: room.classroom,
      students: new Map(),
    }
    for (const student of room.students)
      if (!entry.students.has(student.id)) entry.students.set(student.id, student)
    byClass.set(room.classroom.id, entry)
  }
  return [...byClass.values()]
    .map(({ classroom, students }) => ({
      classroom,
      students: [...students.values()].sort((a, b) => a.full_name.localeCompare(b.full_name, 'id')),
    }))
    .sort((a, b) => a.classroom.name.localeCompare(b.classroom.name, 'id', { numeric: true }))
}

/** Waktu sesi: mulai paling awal sampai selesai paling akhir dari semua ruangnya. */
export function sessionTime(session) {
  const ranges = session.rooms.map((room) => roomTime(room.assessment).split(' – '))
  const start = ranges.map((r) => r[0]).sort()[0]
  const end = ranges
    .map((r) => r[1])
    .sort()
    .at(-1)
  return `${start} – ${end}`
}

/**
 * Daftar siswa per sesi dipisah per LAB (mis. putri & putra beda tempat). `labs` = {id kelas: nama lab} yang
 * diketik panitia. Hasil: [{ lab, rooms, classes }] urut nama lab; kelas tanpa lab dikumpulkan terakhir (lab '').
 */
export function labGroups(session, labs) {
  const groups = new Map()
  for (const room of session.rooms) {
    const lab = (labs[room.classroom.id] ?? '').trim().replace(/\s+/g, ' ')
    const key = placeKey(lab)
    if (!groups.has(key)) groups.set(key, { lab, rooms: [] })
    groups.get(key).rooms.push(room)
  }
  return [...groups.entries()]
    .sort(([a], [b]) => (!a ? 1 : !b ? -1 : a.localeCompare(b, 'id', { numeric: true })))
    .map(([key, { lab, rooms }]) => ({ key, lab, rooms, classes: sessionClasses({ rooms }) }))
}

/** Lembar susulan/remedial per KELAS: semua mapel kelas itu di satu lembar, ruangnya diisi di lembar. */
export function classSheets(session) {
  return sessionClasses(session)
    .filter(({ students }) => students.length)
    .map(({ classroom, students }) => ({
      place: '',
      title: '',
      classroom,
      rooms: session.rooms.filter((room) => room.classroom.id === classroom.id),
      entries: [{ classroom, students, total: students.length }],
    }))
}

/** Kunci tempat: huruf besar/kecil & spasi ganda diabaikan ("lab  putra" = "Lab Putra"). */
export function placeKey(name) {
  return (name ?? '').trim().replace(/\s+/g, ' ').toLowerCase()
}

/** Kelas yang ujian pada tanggal itu (semua sesi), untuk isian lab tiap kelas. */
export function dayClasses(sessions) {
  const byId = new Map()
  for (const session of sessions)
    for (const room of session.rooms) byId.set(room.classroom.id, room.classroom)
  return [...byId.values()].sort((a, b) => a.name.localeCompare(b.name, 'id', { numeric: true }))
}

/** Jurusan dari nama kelas: tanpa tingkat (kata pertama) dan nomor rombel. "XI TKJ 1" -> "TKJ". */
export function majorOf(name) {
  return name
    .trim()
    .split(/\s+/)
    .slice(1)
    .filter((word) => !/^\d+$/.test(word))
    .join(' ')
}

/** Saran nama lab: "Lab <jurusan>" untuk jurusan kelas hari itu, lab putra/putri, dan yang pernah diketik. */
export function labSuggestions(classes, labs) {
  const majors = classes.map((c) => majorOf(c.name)).filter(Boolean)
  return [
    ...new Set([
      ...majors.map((m) => `Lab ${m}`),
      'Lab Putra',
      'Lab Putri',
      ...Object.values(labs).map((lab) => lab.trim()),
    ]),
  ].filter(Boolean)
}

/**
 * Daftar lab & kapasitas dari teks panitia -> [{ name, capacity }]. Longgar, karena diketik bebas:
 * "Lab RPL=15, Lab DKV: 20, lab tkj 15 komputer, Lab X (12)". Bagian tanpa angka diabaikan.
 */
export function parseLabs(text) {
  return (text ?? '')
    .split(/[,;\n]/)
    .map((part) => part.trim().match(/^(.*?)[\s:=(]*(\d+)\b.*$/))
    .filter((match) => match && match[1].trim())
    .map((match) => ({ name: match[1].trim(), capacity: Number(match[2]) }))
}

// Lab milik jurusan: salah satu kata nama lab (selain "lab") = jurusan atau awalannya ("Lab TK" -> TKJ).
const wordIn = (text, major) =>
  !!major &&
  text
    .toUpperCase()
    .split(/\s+/)
    .some((word) => word !== 'LAB' && word.length >= 2 && major.toUpperCase().startsWith(word))

/**
 * Bagi siswa satu sesi ke beberapa lab sesuai kapasitas (tempat duduk bebas; mapel tidak dibedakan).
 * 1) Kelas masuk dulu ke lab jurusannya (nama lab memuat jurusan, mis. "Lab TKJ" untuk XI TKJ 1) sebanyak muat.
 * 2) Sisanya (urut terbesar) masuk utuh ke lab yang paling pas; jika tidak ada yang muat, dipecah ke lab
 *    dengan sisa tempat terbanyak.
 * 3) Yang tetap tidak kebagian komputer ditaruh di lab tempat kelasnya paling banyak (`over` = pakai laptop).
 * Siswa tetap urut nama dalam kelasnya. Hasil: [{ name, capacity, over, entries: [{ classroom, students, total }] }].
 */
export function allocateLabs(classes, labs) {
  const left = new Map(labs.map((lab) => [lab.name, lab.capacity]))
  const placed = new Map(labs.map((lab) => [lab.name, []]))
  const put = (lab, classroom, students, total) => {
    placed.get(lab).push({ classroom, students, total })
    left.set(lab, left.get(lab) - students.length)
  }
  const pending = []
  const bySize = [...classes].sort((a, b) => b.students.length - a.students.length)
  for (const { classroom, students } of bySize) {
    const own = labs.find((lab) => wordIn(lab.name, majorOf(classroom.name)))
    const take = own ? Math.min(students.length, Math.max(left.get(own.name), 0)) : 0
    if (take) put(own.name, classroom, students.slice(0, take), students.length)
    if (take < students.length)
      pending.push({ classroom, students: students.slice(take), total: students.length })
  }
  pending.sort((a, b) => b.students.length - a.students.length)
  for (const chunk of pending) {
    let rest = chunk.students
    const fits = labs
      .filter((lab) => left.get(lab.name) >= rest.length)
      .sort((a, b) => left.get(a.name) - left.get(b.name))
    if (fits.length) {
      put(fits[0].name, chunk.classroom, rest, chunk.total)
      continue
    }
    for (;;) {
      const roomy = labs
        .filter((lab) => left.get(lab.name) > 0)
        .sort((a, b) => left.get(b.name) - left.get(a.name))[0]
      if (!roomy || !rest.length) break
      const take = Math.min(rest.length, left.get(roomy.name))
      put(roomy.name, chunk.classroom, rest.slice(0, take), chunk.total)
      rest = rest.slice(take)
    }
    if (rest.length) {
      // Tidak ada komputer tersisa: ke lab tempat kelasnya paling banyak, utamakan lab jurusannya (pakai laptop).
      const major = majorOf(chunk.classroom.name)
      const home =
        labs
          .map((lab) => ({
            lab,
            count: placed
              .get(lab.name)
              .filter((e) => e.classroom.id === chunk.classroom.id)
              .reduce((sum, e) => sum + e.students.length, 0),
          }))
          .sort(
            (a, b) =>
              b.count - a.count ||
              wordIn(b.lab.name, major) - wordIn(a.lab.name, major) ||
              b.lab.capacity - a.lab.capacity,
          )[0]?.lab ?? labs[0]
      put(home.name, chunk.classroom, rest, chunk.total)
    }
  }
  return labs.map((lab) => {
    // Potongan kelas yang sama di lab yang sama digabung, urut nama kelas.
    const merged = new Map()
    for (const entry of placed.get(lab.name)) {
      const prev = merged.get(entry.classroom.id)
      merged.set(
        entry.classroom.id,
        prev ? { ...prev, students: [...prev.students, ...entry.students] } : entry,
      )
    }
    const entries = [...merged.values()]
      .map((e) => ({
        ...e,
        students: [...e.students].sort((a, b) => a.full_name.localeCompare(b.full_name, 'id')),
      }))
      .sort((a, b) => a.classroom.name.localeCompare(b.classroom.name, 'id', { numeric: true }))
    const count = entries.reduce((sum, e) => sum + e.students.length, 0)
    return { ...lab, over: Math.max(count - lab.capacity, 0), entries }
  })
}

/** Tambah menit ke jam 'HH:MM' (maks. 23:59). */
export function addMinutes(time, minutes) {
  const [hour, minute] = time.split(':').map(Number)
  const total = Math.min(hour * 60 + minute + minutes, 23 * 60 + 59)
  return `${String(Math.floor(total / 60)).padStart(2, '0')}:${String(total % 60).padStart(2, '0')}`
}

/** Durasi terpanjang asesmen di satu sesi (menit), untuk jam selesai bawaan susulan. */
export function longestDuration(rooms) {
  return Math.max(0, ...rooms.map((r) => r.assessment.duration_minutes ?? 0)) || 90
}

/**
 * Sesi susulan: waktunya diketik panitia (`start`/`end` 'HH:MM'), karena sistem tidak menyimpan jadwal susulan.
 * Tenggat asli tetap dibawa (`real_due_at`) untuk peringatan `closedRooms`.
 */
export function makeupSession(session, { date, start, end }, now = new Date()) {
  const iso = (time) => `${date}T${time}:00+07:00`
  return {
    ...session,
    label: 'Sesi Susulan',
    time: start.replace(':', '.'),
    rooms: session.rooms.map((room) => ({
      ...room,
      assessment: {
        ...room.assessment,
        opens_at: iso(start),
        due_at: iso(end),
        duration_minutes: null,
        real_due_at: room.assessment.due_at,
        // Kehadiran baru diisi otomatis setelah jam susulan dimulai.
        started: new Date(iso(start)) <= now,
      },
    })),
  }
}

/** Ruang susulan yang tenggat asesmennya sudah lewat saat susulan dimulai: siswa tidak akan bisa mulai. */
export function closedRooms(session) {
  return session.rooms.filter(
    ({ assessment: a }) => a.real_due_at && new Date(a.real_due_at) <= new Date(a.opens_at),
  )
}

/** Kunci satu peserta-mapel, untuk daftar yang tidak dicetak. */
export const entryKey = (room, student) => `${room.assessment.id}-${student.id}`

/** Buang peserta-mapel yang tidak dicentang panitia; ruang & sesi yang jadi kosong ikut hilang. */
export function withoutExcluded(sessions, excluded) {
  const skip = new Set(excluded)
  return sessions
    .map((session) => ({
      ...session,
      rooms: session.rooms
        .map((room) => ({
          ...room,
          students: room.students.filter((s) => !skip.has(entryKey(room, s))),
        }))
        .filter((room) => room.students.length),
    }))
    .filter((session) => session.rooms.length)
}

/** Ruang dikelompokkan per mapel untuk daftar centang: [{ subject, rooms, keys }]. */
export function roomsBySubject(sessions) {
  const groups = new Map()
  for (const room of sessions.flatMap((s) => s.rooms)) {
    if (!groups.has(room.subject.id))
      groups.set(room.subject.id, { subject: room.subject, rooms: [], keys: [] })
    const group = groups.get(room.subject.id)
    group.rooms.push(room)
    group.keys.push(...room.students.map((s) => entryKey(room, s)))
  }
  return [...groups.values()].sort((a, b) => a.subject.name.localeCompare(b.subject.name, 'id'))
}

/**
 * Peserta satu lembar susulan/remedial: satu baris per siswa (satu tanda tangan) walau mapelnya lebih dari satu.
 * Hadir jika mengerjakan minimal satu mapel; `missed` = mapel yang tidak dikerjakan.
 */
export function followupRows(sheet) {
  return sheet.entries.flatMap(({ classroom, students }) =>
    students.map((student) => {
      const items = sheet.rooms
        .filter((room) => room.classroom.id === classroom.id)
        .flatMap((room) => {
          const found = room.students.find((s) => s.id === student.id)
          return found ? [{ subject: room.subject.name, status: found.status }] : []
        })
      const present = items.find((item) => item.status !== 'absent')
      return {
        ...student,
        classroom,
        status: present ? present.status : 'absent',
        subjects: items.map((item) => item.subject),
        missed: items.filter((item) => item.status === 'absent').map((item) => item.subject),
      }
    }),
  )
}

/** Rekap berita acara susulan/remedial per kelas-mapel, hanya siswa yang ada di lembar itu. */
export function followupRecap(sheet) {
  const onSheet = new Set(sheet.entries.flatMap((e) => e.students.map((s) => s.id)))
  return sheet.rooms
    .map((room) => ({
      key: room.assessment.id,
      classroom: room.classroom,
      subjects: room.subject.name,
      counts: attendance(room.students.filter((s) => onSheet.has(s.id))),
    }))
    .filter((row) => row.counts.total)
}
