import axios from 'axios'
import { tenantFromHost } from '../utils/tenant'
import { isInvalidSession, isRetryableStatus, MAX_RETRIES, retryDelay } from '../utils/retry'

const BASE_URL = import.meta.env.VITE_API_URL ?? 'http://localhost:8000/api'
const REFRESH_KEY = 'lms_refresh_token'
const SCHOOL_KEY = 'lms_school'
const MODE_KEY = 'lms_mode'
const IMPERSONATOR_KEY = 'lms_impersonator'

// Alamat yang sedang dibuka: subdomain sekolah, alamat Super Admin, atau mode lama (lihat utils/tenant.js).
export const BASE_DOMAIN = import.meta.env.VITE_BASE_DOMAIN ?? ''
export const TENANT = tenantFromHost(window.location.hostname, BASE_DOMAIN)

// Access token hanya disimpan di memori (hilang saat tab ditutup) agar lebih aman.
// Refresh token disimpan di localStorage supaya pengguna tetap login setelah reload.
let accessToken = null
let refreshPromise = null
let onSessionExpired = () => {}

export const tokenStore = {
  getRefresh: () => localStorage.getItem(REFRESH_KEY),
  set({ access, refresh }) {
    accessToken = access ?? null
    if (refresh) localStorage.setItem(REFRESH_KEY, refresh)
  },
  clear() {
    accessToken = null
    localStorage.removeItem(REFRESH_KEY)
  },
}

// Sekolah yang sedang dibuka (id). Dikirim lewat header X-School pada setiap request; backend
// mengecek bahwa user memang boleh membuka sekolah itu. Diingat agar tetap sama setelah reload.
export const schoolStore = {
  get: () => localStorage.getItem(SCHOOL_KEY),
  set: (id) => localStorage.setItem(SCHOOL_KEY, String(id)),
  clear: () => localStorage.removeItem(SCHOOL_KEY),
}

// Mode Admin guru yang diberi Hak Akses ('admin' atau null), dikirim lewat header X-Mode. Nilai yang dipakai
// disimpan per tab (memori) agar tab yang masih di Mode Guru tidak ikut berubah; localStorage = untuk tab baru.
let currentMode = localStorage.getItem(MODE_KEY)
export const modeStore = {
  get: () => currentMode,
  set(mode) {
    currentMode = mode
    if (mode) localStorage.setItem(MODE_KEY, mode)
    else localStorage.removeItem(MODE_KEY)
  },
}

// Sesi admin yayasan yang disimpan sementara selama ia "masuk sebagai" pengguna lain:
// { refresh, school }. Dipakai untuk kembali ke akunnya tanpa login ulang.
export const impersonatorStore = {
  get() {
    try {
      return JSON.parse(localStorage.getItem(IMPERSONATOR_KEY))
    } catch {
      return null
    }
  },
  set: (session) => localStorage.setItem(IMPERSONATOR_KEY, JSON.stringify(session)),
  clear: () => localStorage.removeItem(IMPERSONATOR_KEY),
}

// Alamat lengkap untuk path dari API (mis. "/api/branding/logo/?v=1"), untuk <img src>.
export const apiUrl = (path) => new URL(path, BASE_URL).href

export function setSessionExpiredHandler(handler) {
  onSessionExpired = handler
}

const api = axios.create({ baseURL: BASE_URL })

api.interceptors.request.use((config) => {
  if (accessToken) config.headers.Authorization = `Bearer ${accessToken}`
  // Di subdomain sekolah, sekolah aktif ditentukan backend dari kode sekolah (X-School-Code);
  // di alamat lain dipakai pilihan "Ganti Sekolah" (X-School).
  if (TENANT.mode === 'school') config.headers['X-School-Code'] = TENANT.code
  else {
    const school = schoolStore.get()
    if (school) config.headers['X-School'] = school
  }
  if (modeStore.get()) config.headers['X-Mode'] = modeStore.get()
  return config
})

const wait = (ms) => new Promise((resolve) => setTimeout(resolve, ms))

// Refresh dengan pengulangan saat 502/503 (permintaan belum sampai ke aplikasi, jadi token lama belum dipakai).
async function postRefresh(refresh) {
  for (let attempt = 1; ; attempt += 1) {
    try {
      return await axios.post(`${BASE_URL}/auth/refresh/`, { refresh })
    } catch (error) {
      if (attempt > MAX_RETRIES || !isRetryableStatus(error.response?.status)) throw error
      await wait(retryDelay(attempt))
    }
  }
}

// Refresh token dirotasi oleh backend (sekali pakai), jadi beberapa request yang
// bersamaan harus berbagi satu proses refresh yang sama.
export function refreshAccessToken() {
  if (!refreshPromise) {
    const refresh = tokenStore.getRefresh()
    if (!refresh) return Promise.reject(new Error('Tidak ada refresh token'))
    refreshPromise = postRefresh(refresh)
      .then(({ data }) => {
        tokenStore.set(data)
        return data.access
      })
      .catch((error) => {
        // Server sibuk / jaringan putus: sesi JANGAN dihapus (siswa yang sedang ujian tidak boleh
        // terlempar ke halaman login); cukup gagal sekarang dan dicoba lagi pada permintaan berikutnya.
        if (isInvalidSession(error)) tokenStore.clear()
        throw error
      })
      .finally(() => {
        refreshPromise = null
      })
  }
  return refreshPromise
}

api.interceptors.response.use(
  (response) => response,
  async (error) => {
    const original = error.config
    // Server sibuk (lihat utils/retry.js): ulangi diam-diam dengan jeda bertahap.
    if (original && !original.noBusyRetry && isRetryableStatus(error.response?.status)) {
      original._busyRetries = (original._busyRetries ?? 0) + 1
      if (original._busyRetries <= MAX_RETRIES) {
        await wait(retryDelay(original._busyRetries))
        return api(original)
      }
    }
    const isAuthRequest = original?.url?.startsWith('/auth/login')
    if (error.response?.status === 401 && original && !original._retry && !isAuthRequest) {
      original._retry = true
      try {
        await refreshAccessToken()
        return api(original)
      } catch (refreshError) {
        if (!isInvalidSession(refreshError) && tokenStore.getRefresh()) throw error
        onSessionExpired()
      }
    }
    return Promise.reject(error)
  },
)

export default api
