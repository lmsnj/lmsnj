// Fungsi murni halaman Jadwal Ujian (admin/panitia). Ada test-nya di examSchedule.test.js.

export const EMPTY_SCHEDULE_FILTERS = {
  search: '',
  grade: '',
  subject: '',
  status: '',
  questions: '',
}

/** Terbit, belum lewat tenggat, tanpa jam dibuka = siswa bisa mengerjakan SEKARANG juga. */
export const isOpenWithoutSchedule = (a) => a.is_published && !a.opens_at && !a.is_past_due

// Pilihan status di daftar. Empat yang terakhir = langkah yang masih perlu dikerjakan panitia.
export const STATUS_TESTS = {
  draft: (a) => !a.is_published,
  published: (a) => a.is_published,
  unscheduled: isOpenWithoutSchedule,
  noSchedule: (a) => !a.opens_at && !(a.is_published && a.is_past_due),
  noQuestions: (a) => !a.question_count && !a.is_past_due,
  toPublish: (a) =>
    !a.is_published && Boolean(a.opens_at) && !a.is_past_due && a.question_count > 0,
}

/**
 * Saring daftar asesmen: judul (huruf besar/kecil diabaikan), tingkat, mapel, draf/terbit, dan
 * ada/belum ada soal (`questions`: 'with' | 'without') agar yang siap bisa diterbitkan sekaligus.
 */
export function filterSchedule(list, filters) {
  const term = filters.search.trim().toLowerCase()
  return list.filter(
    (a) =>
      (!term ||
        a.title.toLowerCase().includes(term) ||
        a.classroom_name.toLowerCase().includes(term)) &&
      (!filters.grade || a.classroom_grade === filters.grade) &&
      (!filters.subject || a.subject_name === filters.subject) &&
      (!filters.status || STATUS_TESTS[filters.status](a)) &&
      (!filters.questions || (filters.questions === 'with') === a.question_count > 0),
  )
}

/** Nama mapel unik, urut abjad (pilihan penyaring). */
export function subjectNames(list) {
  return [...new Set(list.map((a) => a.subject_name))].sort((a, b) => a.localeCompare(b, 'id'))
}

// Mode isian: 'day' = satu tanggal + jam mulai & selesai (dibuka & tenggat di hari yang sama),
// 'free' = jam dibuka dan tenggat diisi bebas.
export const EMPTY_SCHEDULE_FORM = {
  mode: 'day',
  date: '',
  start: '07:30',
  end: '12:00',
  opens_at: '',
  due_at: '',
  duration_minutes: '',
  clearOpens: false,
}

/**
 * Isi permintaan ke /assessments/schedule/ dari form. Isian kosong = tidak diubah;
 * `clearOpens` = hapus jam buka (langsung bisa dikerjakan begitu terbit).
 * `toIso` mengubah nilai datetime-local ("2026-12-15T07:30") ke ISO (fromDatetimeLocal).
 */
export function schedulePayload(ids, form, toIso) {
  const data = { assessments: ids }
  if (form.mode === 'day') {
    data.opens_at = toIso(`${form.date}T${form.start}`)
    data.due_at = toIso(`${form.date}T${form.end}`)
  } else {
    if (form.clearOpens) data.opens_at = null
    else if (form.opens_at) data.opens_at = toIso(form.opens_at)
    if (form.due_at) data.due_at = toIso(form.due_at)
  }
  if (form.duration_minutes !== '') data.duration_minutes = Number(form.duration_minutes)
  return data
}

/** true jika form lengkap & berisi setidaknya satu perubahan. */
export function hasScheduleChange(form) {
  if (form.mode === 'day') return Boolean(form.date && form.start && form.end)
  return Boolean(form.clearOpens || form.opens_at || form.due_at || form.duration_minutes !== '')
}

/** Penjelasan singkat hasil isian, ditampilkan sebelum tombol Terapkan. */
export function scheduleSummary(form) {
  if (form.mode !== 'day' || !hasScheduleChange(form)) return ''
  const date = new Intl.DateTimeFormat('id-ID', { dateStyle: 'full' }).format(
    new Date(`${form.date}T00:00`),
  )
  return `Dibuka ${date} pukul ${form.start.replace(':', '.')} sampai ${form.end.replace(':', '.')}.`
}

/**
 * Isi form dari jadwal satu asesmen (tombol "Ubah" per baris). `toLocal` = toDatetimeLocal
 * ('YYYY-MM-DDTHH:mm' waktu setempat). Dibuka & tenggat di hari yang sama = mode "Satu hari",
 * selain itu (atau tanpa jam dibuka) = mode bebas.
 */
export function formFromAssessment(assessment, toLocal) {
  const opens = assessment.opens_at ? toLocal(assessment.opens_at) : ''
  const due = toLocal(assessment.due_at)
  const duration = assessment.duration_minutes ? String(assessment.duration_minutes) : ''
  const base = { ...EMPTY_SCHEDULE_FORM, duration_minutes: duration }
  if (opens && opens.slice(0, 10) === due.slice(0, 10)) {
    return {
      ...base,
      mode: 'day',
      date: opens.slice(0, 10),
      start: opens.slice(11),
      end: due.slice(11),
    }
  }
  return { ...base, mode: 'free', opens_at: opens, due_at: due }
}

// --- Pengaturan ujian sekaligus (POST /assessments/bulk-settings/). '' = tidak diubah. ---
export const EMPTY_SETTINGS_FORM = {
  passing_score: '', // '' | 'none' | angka
  remedial_attempts: '', // '' | '0'..'3'
  remedialDue: '', // '' | 'follow' (sama dengan tenggat utama) | 'date'
  remedial_due_at: '', // datetime-local jika remedialDue = 'date'
  remedialOpens: '', // '' | 'now' (langsung setelah nilai keluar) | 'date' (hari remedial)
  remedial_opens_at: '', // datetime-local jika remedialOpens = 'date'
  show_answers: '', // '' | 'yes' | 'no' (juga kolom Ya/Tidak lain)
  max_violations: '', // '' | '0' (tanpa kumpul otomatis) | angka
  require_fullscreen: '',
  shuffle_questions: '',
  shuffle_choices: '',
  lock_device: '',
  exam_event: '', // '' | 'none' | id
  proctorsMode: '', // '' | 'set' (ganti dengan pilihan; kosong = hapus semua)
  proctors: [],
}

export const SETTING_BOOLEANS = [
  ['show_answers', 'Tampilkan kunci setelah tenggat'],
  ['require_fullscreen', 'Wajib layar penuh'],
  ['shuffle_questions', 'Acak urutan soal'],
  ['shuffle_choices', 'Acak pilihan PG'],
  ['lock_device', 'Kunci satu perangkat'],
]

/** Isi `settings` dari form: hanya isian yang diubah. `toIso` = fromDatetimeLocal. */
export function settingsPayload(form, toIso) {
  const settings = {}
  if (form.passing_score !== '')
    settings.passing_score = form.passing_score === 'none' ? null : Number(form.passing_score)
  if (form.remedial_attempts !== '') settings.remedial_attempts = Number(form.remedial_attempts)
  if (form.remedialDue === 'follow') settings.remedial_due_at = null
  if (form.remedialDue === 'date' && form.remedial_due_at)
    settings.remedial_due_at = toIso(form.remedial_due_at)
  if (form.remedialOpens === 'now') settings.remedial_opens_at = null
  if (form.remedialOpens === 'date' && form.remedial_opens_at)
    settings.remedial_opens_at = toIso(form.remedial_opens_at)
  if (form.max_violations !== '') settings.max_violations = Number(form.max_violations)
  for (const [key] of SETTING_BOOLEANS) {
    if (form[key] !== '') settings[key] = form[key] === 'yes'
  }
  if (form.exam_event !== '')
    settings.exam_event = form.exam_event === 'none' ? null : Number(form.exam_event)
  if (form.proctorsMode === 'set') settings.proctors = form.proctors
  return settings
}

/** Ringkasan pengaturan satu asesmen untuk kolom tabel, mis. "KKM 75 · Remedial 2× · Acak soal". */
export function settingsSummary(a) {
  const parts = []
  if (a.passing_score != null) parts.push(`KKM ${a.passing_score}`)
  if (a.remedial_attempts) parts.push(`Remedial ${a.remedial_attempts}×`)
  if (a.remedial_attempts && a.remedial_opens_at) {
    const day = new Date(a.remedial_opens_at)
    parts.push(`Remedial dibuka ${day.getDate()}/${day.getMonth() + 1}`)
  }
  if (a.max_violations) parts.push(`Kumpul otomatis ${a.max_violations}× keluar`)
  if (a.require_fullscreen) parts.push('Layar penuh')
  if (a.shuffle_questions) parts.push('Acak soal')
  if (a.shuffle_choices) parts.push('Acak pilihan')
  if (a.lock_device) parts.push('1 perangkat')
  if (a.exam_event_name) parts.push(`Kartu: ${a.exam_event_name}`)
  if (a.proctors?.length) parts.push(`${a.proctors.length} pengawas`)
  return parts.join(' · ')
}
