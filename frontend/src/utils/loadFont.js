// Berkas huruf hanya diunduh saat dipilih (atau saat contohnya ditampilkan).
const poppins = () =>
  Promise.all([
    import('@fontsource/poppins/400.css'),
    import('@fontsource/poppins/500.css'),
    import('@fontsource/poppins/600.css'),
    import('@fontsource/poppins/700.css'),
    import('@fontsource/poppins/800.css'),
  ])
const openSans = () => import('@fontsource-variable/open-sans/index.css')

const LOADERS = {
  segoe: openSans, // pengganti di perangkat tanpa Segoe UI
  opensans: openSans,
  inter: () => import('@fontsource-variable/inter/index.css'),
  poppins,
  nunito: () => import('@fontsource-variable/nunito/index.css'),
  roboto: () => import('@fontsource-variable/roboto/index.css'),
  lexend: () => import('@fontsource-variable/lexend/index.css'),
}

export function loadFont(font) {
  // Gagal diunduh (jaringan putus): huruf cadangan di daftar tetap dipakai.
  LOADERS[font]?.().catch(() => {})
}
