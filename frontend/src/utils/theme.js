import { buildPalette, normalizeHex } from './palette.js'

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

// Warna sendiri: paletnya dihitung dari theme_primary & theme_accent (utils/palette.js).
export const CUSTOM_THEME = { value: 'custom', label: 'Warna Sendiri' }

export const DEFAULT_THEME = 'green'
const THEME_KEY = 'lms_theme'

// Isian warna milik sekolah (atau form). Nilai kosong/tidak dikenal (mis. server lebih baru dari
// frontend) = hijau bawaan.
export function themeFields(source) {
  const primary = normalizeHex(source?.theme_primary) ?? ''
  const accent = normalizeHex(source?.theme_accent) ?? ''
  const custom = source?.theme_color === CUSTOM_THEME.value && primary
  const preset = THEMES.some((theme) => theme.value === source?.theme_color)
  return {
    theme_color: custom || preset ? source.theme_color : DEFAULT_THEME,
    theme_primary: primary,
    theme_accent: accent,
  }
}

// Variabel CSS untuk warna sendiri; tema siap pakai cukup lewat data-theme (index.css).
function themeVariables(theme) {
  if (theme.theme_color !== CUSTOM_THEME.value) return {}
  const palette = buildPalette(theme.theme_primary, theme.theme_accent)
  return Object.fromEntries(Object.entries(palette).map(([key, hex]) => [`--color-${key}`, hex]))
}

/** Atribut untuk mewarnai satu elemen saja (pratinjau, logo sekolah lain di daftar). */
export function themeProps(source) {
  const theme = themeFields(source)
  return { 'data-theme': theme.theme_color, style: themeVariables(theme) }
}

// Diingat agar kunjungan berikutnya langsung berwarna benar sebelum data sekolah termuat.
export function applyTheme(source) {
  const theme = themeFields(source)
  const root = document.documentElement
  root.dataset.theme = theme.theme_color
  ;[...root.style]
    .filter((name) => name.startsWith('--color-'))
    .forEach((name) => root.style.removeProperty(name))
  Object.entries(themeVariables(theme)).forEach(([name, hex]) => root.style.setProperty(name, hex))
  localStorage.setItem(THEME_KEY, JSON.stringify(theme))
  // Warna bilah alamat browser di HP.
  const color = getComputedStyle(root).getPropertyValue('--color-brand-600').trim()
  document.querySelector("meta[name='theme-color']")?.setAttribute('content', color)
}

export function applySavedTheme() {
  const saved = localStorage.getItem(THEME_KEY)
  try {
    applyTheme(JSON.parse(saved))
  } catch {
    applyTheme({ theme_color: saved }) // format lama: hanya nama tema
  }
}
