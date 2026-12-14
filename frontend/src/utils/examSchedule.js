// Fungsi murni halaman Jadwal Ujian (admin/panitia). Ada test-nya di examSchedule.test.js.

export const EMPTY_SCHEDULE_FILTERS = { search: '', grade: '', subject: '', status: '' }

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
      (!filters.status || (filters.status === 'published') === a.is_published),
  )
}

/** Nama mapel unik, urut abjad (pilihan penyaring). */
export function subjectNames(list) {
  return [...new Set(list.map((a) => a.subject_name))].sort((a, b) => a.localeCompare(b, 'id'))
}

/**
 * Isi permintaan ke /assessments/schedule/ dari form. Isian kosong = tidak diubah;
 * `clearOpens` = hapus jam buka (langsung bisa dikerjakan begitu terbit).
 * `toIso` mengubah nilai datetime-local ke ISO (fromDatetimeLocal).
 */
export function schedulePayload(ids, form, toIso) {
  const data = { assessments: ids }
  if (form.clearOpens) data.opens_at = null
  else if (form.opens_at) data.opens_at = toIso(form.opens_at)
  if (form.due_at) data.due_at = toIso(form.due_at)
  if (form.duration_minutes !== '') data.duration_minutes = Number(form.duration_minutes)
  return data
}

/** true jika form berisi setidaknya satu perubahan. */
export const hasScheduleChange = (form) =>
  Boolean(form.clearOpens || form.opens_at || form.due_at || form.duration_minutes !== '')
