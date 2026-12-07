// Aturan mengulang permintaan saat server hosting sibuk (dipakai api/client.js).
//
// 502/503 dikirim server web (LiteSpeed) SEBELUM permintaan sampai ke aplikasi, misalnya saat CPU penuh
// karena puluhan siswa login bersamaan. Permintaan itu belum diproses, jadi aman diulang, termasuk
// simpan jawaban & kumpulkan ujian. 504 tidak diulang karena aplikasi mungkin sudah memprosesnya.

export const MAX_RETRIES = 4

export function isRetryableStatus(status) {
  return status === 502 || status === 503
}

/** Jeda sebelum percobaan ke-`attempt` (1, 2, ...): 1, 2, 3, 4 detik + acak agar tidak serentak. */
export function retryDelay(attempt, random = Math.random) {
  return attempt * 1000 + Math.floor(random() * 700)
}

/** Refresh token ditolak karena memang tidak berlaku (bukan gangguan jaringan/server sibuk). */
export function isInvalidSession(error) {
  const status = error?.response?.status
  return status === 400 || status === 401
}
