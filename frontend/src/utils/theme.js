// Warna tema per sekolah. Nilai = ThemeColor di backend (apps/schools/models.py); isi warnanya di
// index.css ([data-theme='...']).
export const THEMES = [
  { value: 'green', label: 'Hijau' },
  { value: 'teal', label: 'Toska' },
  { value: 'blue', label: 'Biru' },
  { value: 'navy', label: 'Biru Tua' },
  { value: 'purple', label: 'Ungu' },
  { value: 'maroon', label: 'Merah Marun' },
  { value: 'orange', label: 'Oranye' },
  { value: 'tealorange', label: 'Toska & Oranye' },
]

export const DEFAULT_THEME = 'green'
const THEME_KEY = 'lms_theme'

// Nilai kosong atau tidak dikenal (mis. server lebih baru dari frontend) = hijau bawaan.
export const themeOf = (value) =>
  THEMES.some((theme) => theme.value === value) ? value : DEFAULT_THEME

// Diingat agar kunjungan berikutnya langsung berwarna benar sebelum data sekolah termuat.
export function applyTheme(value) {
  const theme = themeOf(value)
  const root = document.documentElement
  root.dataset.theme = theme
  localStorage.setItem(THEME_KEY, theme)
  // Warna bilah alamat browser di HP.
  const color = getComputedStyle(root).getPropertyValue('--color-brand-600').trim()
  document.querySelector("meta[name='theme-color']")?.setAttribute('content', color)
}

export const applySavedTheme = () => applyTheme(localStorage.getItem(THEME_KEY))
