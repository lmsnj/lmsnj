import api from './client'

// Monitoring progres guru (Mapel Umum Tahap 8, apps/monitoring di backend).
// `params` = periode & penyaring: { period, date_from, date_to, major, category, classroom, teacher }.
const get = (url, params) => api.get(url, { params }).then((res) => res.data)

export const monitoringApi = {
  // { allowed, feature, position } — untuk menu; semua pengguna login boleh bertanya.
  access: () => get('/monitoring/access/'),
  options: () => get('/monitoring/options/'),
  summary: (params) => get('/monitoring/summary/', params),
  teachers: (params) => get('/monitoring/teachers/', params),
  teacher: ({ id, ...params }) => get(`/monitoring/teachers/${id}/`, params),
  classroom: ({ id, ...params }) => get(`/monitoring/classrooms/${id}/`, params),
  student: ({ id, ...params }) => get(`/monitoring/students/${id}/`, params),
  alerts: (params) => get('/monitoring/alerts/', params),
  export: (params) =>
    api.get('/monitoring/export/', { params, responseType: 'blob' }).then((res) => res.data),
  // Catat aktivitas yang tidak lewat endpoint lain (mode presentasi). Gagal = diabaikan.
  log: (data) => api.post('/monitoring/log/', data).catch(() => null),
}

// Akses pimpinan (Kepala Sekolah, Waka, ...) — dikelola admin sekolah.
export const leadersApi = {
  list: () => api.get('/monitoring/leaders/').then((res) => res.data),
  create: (data) => api.post('/monitoring/leaders/', data).then((res) => res.data),
  update: (id, data) => api.patch(`/monitoring/leaders/${id}/`, data).then((res) => res.data),
  remove: (id) => api.delete(`/monitoring/leaders/${id}/`),
}

// --- Surat teguran (Tahap 8b) ---
export const lettersApi = {
  // Pimpinan: semua surat sekolah (filter `teacher`); guru: surat miliknya. `mine: 1` = milik sendiri.
  list: (params) => get('/monitoring/letters/', params),
  get: (id) => get(`/monitoring/letters/${id}/`),
  // Khusus Kepala Sekolah: rancangan isi dari data Monitoring ({ teacher, ...periode }).
  draft: (params) => get('/monitoring/letters/draft/', params),
  create: (data) => api.post('/monitoring/letters/', data).then((res) => res.data),
  read: (id) => api.post(`/monitoring/letters/${id}/read/`).then((res) => res.data),
  cancel: (id, reason) =>
    api.post(`/monitoring/letters/${id}/cancel/`, { reason }).then((res) => res.data),
  markWhatsapp: (id) => api.post(`/monitoring/letters/${id}/whatsapp/`).then((res) => res.data),
  unreadCount: () => get('/monitoring/letters/unread-count/'),
}

// Kop surat sekolah (ubah: admin).
export const letterheadApi = {
  get: () => get('/monitoring/letterhead/'),
  save: (data) => api.put('/monitoring/letterhead/', data).then((res) => res.data),
}

// Nomor WhatsApp akun guru/admin.
export const contactsApi = {
  get: (userId) => get(`/monitoring/contacts/${userId}/`),
  save: (userId, whatsapp) =>
    api.put(`/monitoring/contacts/${userId}/`, { whatsapp }).then((res) => res.data),
}
