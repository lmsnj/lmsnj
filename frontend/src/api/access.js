import api from './client'

// Hak Akses dinamis (apps/access di backend): fitur admin yang dipinjamkan Super Admin ke guru.
export const accessApi = {
  // { modules: [kode], is_full } milik akun ini di sekolah aktif.
  mine: () => api.get('/access/me/').then((res) => res.data),
  // Khusus Super Admin: { modules, positions, accounts, history }.
  matrix: () => api.get('/access/').then((res) => res.data),
  // { position | user, modules, is_full }; tanpa fitur = hak dicabut. Mengembalikan matriks terbaru.
  save: (data) => api.put('/access/', data).then((res) => res.data),
}
