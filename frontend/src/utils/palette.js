// Membuat palet tema dari satu warna utama + satu aksen, dan membaca warna dari logo.
// Semua fungsi murni (ada test-nya). Hitungan memakai OKLCH: L = terang (0-1), C = kepekatan,
// H = rona (derajat), karena perubahan L-nya terlihat merata di mata untuk semua warna.

const WHITE = '#ffffff'
const DEFAULT_ACCENT = { gold: '#ffb020', accent: '#ffb900', light: '#ffd230' }

// "#1F8A4C", "1f8a4c", atau "#abc" -> "#1f8a4c"; selain itu null.
export function normalizeHex(text) {
  const hex = String(text ?? '')
    .trim()
    .replace(/^#/, '')
    .toLowerCase()
  if (/^[0-9a-f]{6}$/.test(hex)) return `#${hex}`
  if (/^[0-9a-f]{3}$/.test(hex)) return `#${[...hex].map((c) => c + c).join('')}`
  return null
}

const toLinear = (c) => (c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4)
const toGamma = (c) => (c <= 0.0031308 ? c * 12.92 : 1.055 * c ** (1 / 2.4) - 0.055)
const linearRgb = (hex) => [1, 3, 5].map((i) => toLinear(parseInt(hex.slice(i, i + 2), 16) / 255))

// Rasio kontras WCAG antara dua warna (4,5 = teks biasa terbaca, 3 = teks besar).
export function contrast(a, b) {
  const [high, low] = [a, b]
    .map((hex) => {
      const [red, green, blue] = linearRgb(hex)
      return 0.2126 * red + 0.7152 * green + 0.0722 * blue
    })
    .sort((x, y) => y - x)
  return (high + 0.05) / (low + 0.05)
}

export function toOklch(hex) {
  const [r, g, b] = linearRgb(hex)
  const l = Math.cbrt(0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * b)
  const m = Math.cbrt(0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * b)
  const s = Math.cbrt(0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * b)
  const x = 1.9779984951 * l - 2.428592205 * m + 0.4505937099 * s
  const y = 0.0259040371 * l + 0.7827717662 * m - 0.808675766 * s
  return {
    L: 0.2104542553 * l + 0.793617785 * m - 0.0040720468 * s,
    C: Math.hypot(x, y),
    H: ((Math.atan2(y, x) * 180) / Math.PI + 360) % 360,
  }
}

function oklchToRgb(L, C, H) {
  const x = C * Math.cos((H * Math.PI) / 180)
  const y = C * Math.sin((H * Math.PI) / 180)
  const l = (L + 0.3963377774 * x + 0.2158037573 * y) ** 3
  const m = (L - 0.1055613458 * x - 0.0638541728 * y) ** 3
  const s = (L - 0.0894841775 * x - 1.291485548 * y) ** 3
  return [
    4.0767416621 * l - 3.3077115913 * m + 0.2309699292 * s,
    -1.2684380046 * l + 2.6097574011 * m - 0.3413193965 * s,
    -0.0041960863 * l - 0.7034186147 * m + 1.707614701 * s,
  ]
}

// Warna yang terlalu pekat untuk layar diturunkan kepekatannya sampai bisa ditampilkan.
export function fromOklch(L, C, H) {
  let chroma = C
  let rgb = oklchToRgb(L, chroma, H)
  while (chroma > 0.001 && rgb.some((c) => c < -0.0005 || c > 1.0005)) {
    chroma -= 0.002
    rgb = oklchToRgb(L, Math.max(chroma, 0), H)
  }
  const channel = (c) => Math.round(toGamma(Math.min(1, Math.max(0, c))) * 255)
  return `#${rgb.map((c) => channel(c).toString(16).padStart(2, '0')).join('')}`
}

// Geser terang sebuah warna sedikit demi sedikit sampai kontrasnya dengan `other` cukup.
function shiftUntil(color, step, other, min) {
  let { L } = color
  let hex = fromOklch(L, color.C, color.H)
  while (contrast(hex, other) < min && L + step >= 0 && L + step <= 1) {
    L += step
    hex = fromOklch(L, color.C, color.H)
  }
  return hex
}

/**
 * Isi variabel --color-* satu tema; kuncinya sama dengan blok [data-theme] di index.css.
 * Tombol (brand-600) = warna utama, digelapkan bila teks putih di atasnya sulit dibaca.
 * `accent` kosong = kuning bawaan.
 */
export function buildPalette(primary, accent) {
  const source = toOklch(primary)
  const { C, H } = source
  const main = contrast(primary, WHITE) >= 4.5 ? primary : shiftUntil(source, -0.005, WHITE, 4.6)
  const L = toOklch(main).L
  const shade = (lightness, chroma) => fromOklch(lightness, C * chroma, H)
  // Warna utama yang sudah sangat gelap (mis. biru dongker): 700-900 tetap lebih gelap lagi.
  const palette = {
    'brand-50': shade(0.975, 0.1),
    'brand-100': shade(0.94, 0.24),
    'brand-200': shade(0.88, 0.45),
    'brand-300': shade(0.8, 0.7),
    'brand-400': shade(Math.max(0.7, L + 0.1), 0.95),
    'brand-500': shade(L + 0.08, 1),
    'brand-600': main,
    'brand-700': shade(L * 0.86, 0.95),
    'brand-800': shade(L * 0.73, 0.8),
    'brand-900': shade(Math.min(L * 0.62, 0.36), 0.6),
    'sas-forest': shade(Math.min(L * 0.48, 0.25), 0.45),
    'sas-line': shade(0.93, 0.08),
    'sas-ink': fromOklch(0.23, Math.min(C, 0.03), H),
    'sas-muted': fromOklch(0.47, Math.min(C, 0.03), H),
  }
  if (!accent) {
    return {
      ...palette,
      'sas-gold': DEFAULT_ACCENT.gold,
      accent: DEFAULT_ACCENT.accent,
      'accent-light': DEFAULT_ACCENT.light,
    }
  }
  const tone = toOklch(accent)
  // Menu aktif = teks gelap di atas aksen, jadi aksen yang gelap diterangkan.
  const gold = shiftUntil(tone, 0.005, palette['sas-ink'], 5)
  const light = { L: 0.86, C: tone.C * 0.6, H: tone.H }
  return {
    ...palette,
    'sas-gold': gold,
    accent: gold,
    'accent-light': shiftUntil(light, 0.005, main, 3.1),
  }
}

const hueDistance = (a, b) => Math.min(Math.abs(a - b), 360 - Math.abs(a - b))

/**
 * Warna-warna utama sebuah gambar, dari yang paling luas. `pixels` = data RGBA dari canvas.
 * Putih, hitam, abu-abu, dan bagian transparan diabaikan; rona yang berdekatan digabung.
 */
export function extractColors(pixels, max = 3) {
  // 1. Kelompokkan piksel yang warnanya nyaris sama (32 tingkat per saluran).
  const groups = new Map()
  for (let i = 0; i < pixels.length; i += 4) {
    const [r, g, b, alpha] = pixels.slice(i, i + 4)
    if (alpha < 200) continue
    const key = ((r >> 3) << 10) | ((g >> 3) << 5) | (b >> 3)
    const group = groups.get(key) ?? { count: 0, sum: [0, 0, 0] }
    group.count += 1
    group.sum = [group.sum[0] + r, group.sum[1] + g, group.sum[2] + b]
    groups.set(key, group)
  }
  // 2. Gabungkan per rona; warna terbanyak di kelompoknya menjadi wakil.
  const colors = [...groups.values()]
    .map(({ count, sum }) => {
      const channels = sum.map((value) => Math.round(value / count))
      const hex = `#${channels.map((c) => c.toString(16).padStart(2, '0')).join('')}`
      return { hex, count, ...toOklch(hex) }
    })
    .filter((color) => color.C >= 0.05)
    .sort((a, b) => b.count - a.count)
  const clusters = []
  for (const color of colors) {
    const near = clusters.find((cluster) => hueDistance(cluster.H, color.H) < 30)
    if (near) near.count += color.count
    else clusters.push({ ...color })
  }
  const total = clusters.reduce((sum, cluster) => sum + cluster.count, 0)
  return clusters
    .filter((cluster) => cluster.count >= total * 0.05) // buang bercak kecil (sisa kompresi)
    .sort((a, b) => b.count - a.count)
    .slice(0, max)
    .map((cluster) => cluster.hex)
}

// Oranye & kuning cerah menjadi cokelat jika digelapkan untuk tombol; lebih cocok sebagai aksen.
function turnsBrown(hex) {
  const { H } = toOklch(hex)
  return H > 35 && H < 115 && contrast(hex, WHITE) < 3.5
}

// Kombinasi yang ditawarkan dari warna logo: dua warna terluas bolak-balik, lalu satu warna saja.
export function suggestThemes(colors) {
  const [largest, next, third] = colors
  const swap = next && turnsBrown(largest) && !turnsBrown(next)
  const [first, second] = swap ? [next, largest] : [largest, next]
  if (!first) return []
  if (!second) return [{ primary: first, accent: '' }]
  return [
    { primary: first, accent: second },
    { primary: second, accent: first },
    third ? { primary: first, accent: third } : { primary: first, accent: '' },
  ]
}
