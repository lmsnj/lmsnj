// Fungsi murni halaman Jadwal Ujian (admin/panitia). Ada test-nya di examSchedule.test.js.

export const EMPTY_SCHEDULE_FILTERS = { search: '', grade: '', subject: '', status: '' }

/** Terbit, belum lewat tenggat, tanpa jam dibuka = siswa bisa mengerjakan SEKARANG juga. */
export const isOpenWithoutSchedule = (a) => a.is_published && !a.opens_at && !a.is_past_due

/** Saring daftar asesmen: judul (huruf besar/kecil diabaikan), tingkat, mapel, draf/terbit. */
export function filterSchedule(list, filters) {
  const term = filters.search.trim().toLowerCase()
  return list.filter(
    (a) =>
      (!term ||
        a.title.toLowerCase().includes(term) ||
        a.classroom_name.toLowerCase().includes(term)) &&
      (!filters.grade || a.classroom_grade === filters.grade) &&
      (!filters.subject || a.subject_name === filters.subject) &&
      (!filters.status ||
        (filters.status === 'unscheduled'
          ? isOpenWithoutSchedule(a)
          : (filters.status === 'published') === a.is_published)),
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
