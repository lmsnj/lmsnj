// Fungsi murni untuk menu berkelompok (layouts/navigation.js): halaman aktif, pencarian, jumlah.

const matches = (item, pathname) =>
  Boolean(item.to) && (pathname === item.to || pathname.startsWith(`${item.to}/`))

/**
 * Menu yang sedang dibuka: { group, item } (null jika tidak ada, mis. di Beranda).
 * Alamat terpanjang yang menang, jadi /guru/kelas/3 tetap menandai "Ruang Kelas".
 */
export function activeMenu(nav, pathname) {
  let found = null
  for (const group of nav.groups) {
    for (const item of group.items) {
      if (matches(item, pathname) && item.to.length > (found?.item.to.length ?? 0)) {
        found = { group, item }
      }
    }
  }
  return found
}

export const countMenu = (nav) => nav.groups.reduce((sum, group) => sum + group.items.length, 0)

/** Item yang cocok dengan semua kata pencarian (label, penjelasan, atau nama kelompoknya). */
export function searchMenu(nav, text) {
  const words = text.toLowerCase().split(/\s+/).filter(Boolean)
  if (!words.length) return []
  return nav.groups.flatMap((group) =>
    group.items
      .filter((item) => {
        const haystack = `${item.label} ${item.info ?? ''} ${group.label}`.toLowerCase()
        return words.every((word) => haystack.includes(word))
      })
      .map((item) => ({ group, item })),
  )
}

/** Jumlah pemberitahuan di dalam satu kelompok (tampil saat kelompoknya dilipat). */
export const groupBadge = (group, badges) =>
  group.items.reduce((sum, item) => sum + (badges[item.badge] ?? 0), 0)
