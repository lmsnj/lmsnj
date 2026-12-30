import { Check, ImageUp, Palette } from 'lucide-react'
import { useEffect, useState } from 'react'
import { colorsFromLogo } from '../utils/logoColors'
import { buildPalette, normalizeHex, suggestThemes } from '../utils/palette'
import { CUSTOM_THEME, themeProps, THEMES } from '../utils/theme'
import { inputClass } from './TextField'

const optionClass =
  'flex min-h-11 cursor-pointer items-center gap-2 rounded-lg bg-white px-3 py-2 text-left text-sm text-slate-700 ring-1 ring-slate-200 hover:bg-slate-50 has-checked:bg-brand-50 has-checked:font-semibold has-checked:ring-2 has-checked:ring-brand-600 has-focus-visible:ring-4 has-focus-visible:ring-brand-300'

// Lingkaran contoh: isi = warna utama, garis tepi = aksen (memakai palet elemen induknya).
function Swatch({ checked }) {
  return (
    <span className="flex size-7 shrink-0 items-center justify-center rounded-full border-3 border-accent bg-brand-600 text-white">
      {checked && <Check className="size-4" aria-hidden="true" />}
    </span>
  )
}

// Satu warna: kotak pemilih warna browser + kode hex yang bisa diketik atau ditempel.
function ColorField({ label, value, fallback, onChange, hint, error }) {
  // Teks yang sedang diketik disimpan terpisah; null = tampilkan nilai tersimpan.
  const [draft, setDraft] = useState(null)
  const invalid = draft !== null && draft !== '' && !normalizeHex(draft)
  const type = (text) => {
    setDraft(text)
    const hex = normalizeHex(text)
    if (hex) onChange(hex)
  }
  const message = error || (invalid && 'Tulis kode warna seperti #1f8a4c.')
  return (
    <div>
      <span className="mb-1 block text-sm font-medium text-slate-700">{label}</span>
      <div className="flex gap-2">
        <input
          type="color"
          aria-label={`Pilih ${label.toLowerCase()}`}
          value={value || fallback}
          onChange={(event) => {
            setDraft(null)
            onChange(event.target.value)
          }}
          className="h-10 w-12 shrink-0 cursor-pointer rounded-lg bg-white p-1 ring-1 ring-slate-300"
        />
        <input
          type="text"
          aria-label={`Kode ${label.toLowerCase()}`}
          aria-invalid={Boolean(message)}
          value={draft ?? value}
          placeholder={fallback}
          maxLength={7}
          onChange={(event) => type(event.target.value)}
          onBlur={() => setDraft(null)}
          className={`${inputClass} font-mono ${message ? 'ring-red-400' : 'ring-slate-300'}`}
        />
      </div>
      {message ? (
        <p className="mt-1 text-xs text-red-600">{message}</p>
      ) : (
        hint && <p className="mt-1 text-xs text-slate-500">{hint}</p>
      )}
    </div>
  )
}

// Tawaran kombinasi warna dari logo (File yang baru dipilih atau alamat logo tersimpan).
function useLogoSuggestions(logo) {
  const [result, setResult] = useState({ logo: null, themes: [], failed: false })
  useEffect(() => {
    if (!logo) return
    let active = true
    colorsFromLogo(logo)
      .then((colors) => active && setResult({ logo, themes: suggestThemes(colors), failed: false }))
      .catch(() => active && setResult({ logo, themes: [], failed: true }))
    return () => {
      active = false
    }
  }, [logo])
  // Hasil logo sebelumnya tidak ditampilkan selama logo baru dibaca.
  return { ...result, loading: Boolean(logo) && result.logo !== logo }
}

/**
 * Pilihan warna tema sekolah: dari logo, siap pakai, atau warna sendiri.
 * `value` = { theme_color, theme_primary, theme_accent }; `onChange` menerima isian yang berubah.
 */
export default function ThemePicker({ value, onChange, logo, errors = {} }) {
  const suggestions = useLogoSuggestions(logo)
  const isCustom = value.theme_color === CUSTOM_THEME.value
  const custom = (primary, accent) =>
    onChange({ theme_color: CUSTOM_THEME.value, theme_primary: primary, theme_accent: accent })
  const darkened =
    isCustom && buildPalette(value.theme_primary)['brand-600'] !== value.theme_primary

  return (
    <fieldset className="space-y-4">
      <legend className="mb-2 text-sm font-medium text-slate-700">Warna tema</legend>

      <div>
        <p className="mb-2 flex items-center gap-1.5 text-xs font-semibold text-slate-500">
          <ImageUp className="size-4" aria-hidden="true" /> Dari logo sekolah
        </p>
        {suggestions.loading ? (
          <p className="text-xs text-slate-500">Membaca warna logo...</p>
        ) : logo && suggestions.themes.length > 0 ? (
          <div className="grid gap-2 sm:grid-cols-3">
            {suggestions.themes.map(({ primary, accent }, index) => {
              const checked =
                isCustom && value.theme_primary === primary && value.theme_accent === accent
              const theme = { theme_color: 'custom', theme_primary: primary, theme_accent: accent }
              return (
                <label key={`${primary}${accent}`} {...themeProps(theme)} className={optionClass}>
                  <input
                    type="radio"
                    name="theme_color"
                    checked={checked}
                    onChange={() => custom(primary, accent)}
                    className="sr-only"
                  />
                  <Swatch checked={checked} />
                  {index === 0 ? 'Disarankan' : `Pilihan ${index + 1}`}
                </label>
              )
            })}
          </div>
        ) : (
          <p className="text-xs text-slate-500">
            {!logo
              ? 'Unggah logo, lalu kombinasi warnanya ditawarkan di sini.'
              : suggestions.failed
                ? 'Warna logo tidak bisa dibaca. Pilih warna di bawah.'
                : 'Logo ini hitam-putih. Pilih warna di bawah.'}
          </p>
        )}
      </div>

      <div>
        <p className="mb-2 flex items-center gap-1.5 text-xs font-semibold text-slate-500">
          <Palette className="size-4" aria-hidden="true" /> Siap pakai
        </p>
        <div className="grid grid-cols-2 gap-2 sm:grid-cols-3">
          {THEMES.map((theme) => (
            <label key={theme.value} data-theme={theme.value} className={optionClass}>
              <input
                type="radio"
                name="theme_color"
                checked={value.theme_color === theme.value}
                onChange={() => onChange({ theme_color: theme.value })}
                className="sr-only"
              />
              <Swatch checked={value.theme_color === theme.value} />
              {theme.label}
            </label>
          ))}
          <label {...themeProps({ ...value, theme_color: 'custom' })} className={optionClass}>
            <input
              type="radio"
              name="theme_color"
              checked={isCustom}
              onChange={() => custom(value.theme_primary || '#1f8a4c', value.theme_accent)}
              className="sr-only"
            />
            <Swatch checked={isCustom} />
            {CUSTOM_THEME.label}
          </label>
        </div>
        {errors.theme_color && <p className="mt-1 text-xs text-red-600">{errors.theme_color}</p>}
      </div>

      {isCustom && (
        <div className="grid gap-4 rounded-xl bg-slate-50 p-4 ring-1 ring-slate-200 sm:grid-cols-2">
          <ColorField
            label="Warna utama"
            value={value.theme_primary}
            fallback="#1f8a4c"
            onChange={(hex) => custom(hex, value.theme_accent)}
            error={errors.theme_primary}
            hint={
              darkened
                ? 'Tombol dibuat sedikit lebih gelap agar tulisan putihnya terbaca.'
                : 'Tombol, banner, dan sidebar.'
            }
          />
          <div>
            <ColorField
              label="Warna aksen"
              value={value.theme_accent}
              fallback="#ffb020"
              onChange={(hex) => custom(value.theme_primary, hex)}
              error={errors.theme_accent}
              hint="Menu aktif dan hiasan banner."
            />
            {value.theme_accent && (
              <button
                type="button"
                onClick={() => custom(value.theme_primary, '')}
                className="mt-1 text-xs font-medium text-brand-700 hover:underline"
              >
                Pakai kuning bawaan
              </button>
            )}
          </div>
        </div>
      )}
      <p className="text-xs text-slate-500">
        Dipakai di semua halaman sekolah ini. Tanda benar, lulus, dan hadir tetap hijau.
      </p>
    </fieldset>
  )
}
