import { useLayoutEffect } from 'react'

const storageKey = (schoolId) => `lms_style_${schoolId ?? 'none'}`

/**
 * Memasang gaya tampilan sekolah (pengaturan `tampilan.gaya`) di <html data-style>, dibaca varian
 * CSS `ringan:` (index.css). Hanya selama tata letak utama tampil, jadi halaman cetak & login tetap
 * bergaya standar. Pilihan terakhir diingat di perangkat agar tidak berkedip saat dibuka.
 */
export default function useAppearance(schoolId, loaded) {
  useLayoutEffect(() => {
    const root = document.documentElement
    let style = loaded
    try {
      if (loaded) localStorage.setItem(storageKey(schoolId), loaded)
      else style = localStorage.getItem(storageKey(schoolId))
    } catch {
      // Penyimpanan browser dimatikan: cukup menunggu pengaturan setiap kali.
    }
    if (style && style !== 'standar') root.dataset.style = style
    return () => {
      delete root.dataset.style
    }
  }, [schoolId, loaded])
}
