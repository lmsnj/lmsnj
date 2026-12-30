import { useLayoutEffect } from 'react'
import { fontStack } from '../utils/fonts'
import { loadFont } from '../utils/loadFont'

// Nilai dari server, atau pilihan terakhir yang diingat perangkat selama pengaturan belum dimuat.
function remember(key, loaded) {
  try {
    if (!loaded) return localStorage.getItem(key)
    localStorage.setItem(key, loaded)
  } catch {
    // Penyimpanan browser dimatikan: cukup menunggu pengaturan setiap kali.
  }
  return loaded
}

/**
 * Memasang gaya (`tampilan.gaya`) & huruf (`tampilan.huruf`) sekolah aktif di <html>. Gaya dibaca
 * varian CSS `ringan:` (index.css); huruf menimpa `--font-sans`. Hanya selama tata letak utama
 * tampil, jadi halaman cetak & login tetap standar. Mode Super Admin (schoolId kosong) memakai
 * pilihan di Identitas Aplikasi.
 */
export default function useAppearance(schoolId, loadedStyle, loadedFont) {
  useLayoutEffect(() => {
    const root = document.documentElement
    const id = schoolId ?? 'none'
    const style = remember(`lms_style_${id}`, loadedStyle)
    const font = remember(`lms_font_${id}`, loadedFont)
    const isLight = style === 'ringan'
    if (isLight) root.dataset.style = style
    const stack = fontStack(font)
    loadFont(stack ? font : isLight ? 'segoe' : null)
    if (stack) {
      root.dataset.font = font
      root.style.setProperty('--font-sans', stack)
    }
    return () => {
      delete root.dataset.style
      delete root.dataset.font
      root.style.removeProperty('--font-sans')
    }
  }, [schoolId, loadedStyle, loadedFont])
}
