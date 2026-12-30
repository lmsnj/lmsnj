// Pilihan huruf tampilan (pengaturan `tampilan.huruf`). Kunci = FONT_CHOICES di
// backend/apps/common/appearance.py. Semua huruf dibundel (lisensi OFL/Apache), kecuali Segoe UI:
// milik Windows sehingga tidak boleh dibagikan; di perangkat lain diganti Open Sans yang mirip.
const ARABIC = "'Noto Naskh Arabic'"

export const DEFAULT_FONT = 'bawaan'
export const FONTS = {
  bawaan: {
    label: 'Ikut gaya tampilan',
    stack: null,
    note: 'Standar: Plus Jakarta Sans · Ringan: Segoe UI',
  },
  segoe: {
    label: 'Segoe UI',
    stack: `'Segoe UI', 'Open Sans Variable', ${ARABIC}, sans-serif`,
    note: 'Ringan & rapi',
  },
  jakarta: {
    label: 'Plus Jakarta Sans',
    stack: `'Plus Jakarta Sans Variable', ${ARABIC}, sans-serif`,
    note: 'Modern',
  },
  inter: {
    label: 'Inter',
    stack: `'Inter Variable', ${ARABIC}, sans-serif`,
    note: 'Bersih & tegas',
  },
  poppins: { label: 'Poppins', stack: `'Poppins', ${ARABIC}, sans-serif`, note: 'Bulat & elegan' },
  nunito: {
    label: 'Nunito',
    stack: `'Nunito Variable', ${ARABIC}, sans-serif`,
    note: 'Lembut & ramah',
  },
  roboto: {
    label: 'Roboto',
    stack: `'Roboto Variable', ${ARABIC}, sans-serif`,
    note: 'Seperti HP Android',
  },
  opensans: {
    label: 'Open Sans',
    stack: `'Open Sans Variable', ${ARABIC}, sans-serif`,
    note: 'Netral & jelas',
  },
  lexend: {
    label: 'Lexend',
    stack: `'Lexend Variable', ${ARABIC}, sans-serif`,
    note: 'Mudah dibaca',
  },
}

/** Huruf yang benar-benar dipakai: pilihan yang tidak dikenal dianggap mengikuti gaya. */
export const fontStack = (font) => FONTS[font]?.stack ?? null

export const FONT_OPTIONS = Object.entries(FONTS).map(([value, { label }]) => ({ value, label }))
export const STYLE_OPTIONS = [
  { value: 'standar', label: 'Standar' },
  { value: 'ringan', label: 'Ringan' },
]
