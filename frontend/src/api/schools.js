import api from './client'
import { requestBody } from './upload'

export const schoolsApi = {
  // Sekolah yang boleh dibuka user (admin yayasan: semua, termasuk yang nonaktif).
  list: () => api.get('/schools/').then((res) => res.data),
  // Admin yayasan: jumlah siswa, guru, kelas, materi, tugas per sekolah.
  summary: () => api.get('/schools/summary/').then((res) => res.data),
  // Identitas sekolah dari kode subdomain, untuk halaman login (publik).
  public: (code) => api.get('/schools/public/', { params: { code } }).then((res) => res.data),
  // { code, name, level, slogan, theme_color, theme_primary, theme_accent, is_active, logo (File), remove_logo,
  //   admin_username, admin_full_name, admin_password, features: "kode,kode" } -> respons + `admin` (password sekali tampil)
  create: (data) => api.post('/schools/', requestBody(data)).then((res) => res.data),
  // Admin sekolah hanya bisa mengubah name, slogan, logo, dan warna tema.
  update: (id, data) => api.patch(`/schools/${id}/`, requestBody(data)).then((res) => res.data),
  // Super Admin: katalog fitur (untuk sekolah baru) dan fitur satu sekolah tanpa membukanya dulu.
  featureCatalog: () => api.get('/schools/feature-catalog/').then((res) => res.data),
  features: (id) => api.get(`/schools/${id}/features/`).then((res) => res.data),
  // features: { kode: true/false }
  setFeatures: (id, features) =>
    api.put(`/schools/${id}/features/`, { features }).then((res) => res.data),
  remove: (id) => api.delete(`/schools/${id}/`),
}
