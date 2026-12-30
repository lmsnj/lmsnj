// Fungsi murni seputar sekolah aktif (dipakai AuthProvider & BrandingProvider; ada test-nya).

// Sekolah yang dibuka: yang tersimpan sebelumnya jika masih boleh dibuka, selain itu sekolah
// pertama. Sekolah nonaktif (hanya terlihat oleh admin yayasan) tidak bisa dibuka.
// `firstAsDefault: false` (admin yayasan): tanpa pilihan tersimpan = mode yayasan (null).
export function pickSchool(schools, storedId, { firstAsDefault = true } = {}) {
  const open = schools.filter((school) => school.is_active !== false)
  const stored = open.find((school) => String(school.id) === String(storedId))
  return stored ?? (firstAsDefault ? open[0] : null) ?? null
}

// Identitas yang tampil: identitas yayasan/aplikasi, ditimpa nama, slogan, logo, dan warna tema
// sekolah yang sedang dibuka. Sekolah tanpa logo memakai logo yayasan. Nama aplikasi (judul tab) tetap.
export function mergeBranding(app, school) {
  if (!school) return app
  return {
    ...app,
    school_name: school.name,
    slogan: school.slogan,
    logo_url: school.logo_url ?? app.logo_url,
    theme_color: school.theme_color,
    theme_primary: school.theme_primary,
    theme_accent: school.theme_accent,
  }
}

// Inisial untuk logo bawaan (sekolah tanpa logo): huruf awal dua kata pertama setelah jenjang,
// mis. "SMK Insan Terpadu" -> "IT", "SMP Negeri 1 Paiton" -> "1P".
const LEVEL_WORDS =
  /^(sd|sdn|sdi|sdit|mi|min|smp|smpn|smpit|mts|mtsn|sma|sman|smas|ma|man|mas|smk|smkn|smks|negeri|swasta)$/i
export function schoolInitials(name = '') {
  const words = name.split(/\s+/).filter((word) => /^[\p{L}\p{N}]/u.test(word))
  const main = words.filter((word) => !LEVEL_WORDS.test(word))
  return (main.length ? main : words)
    .slice(0, 2)
    .map((word) => [...word][0].toUpperCase())
    .join('')
}
