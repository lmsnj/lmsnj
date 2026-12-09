// Progres "Panduan SAS" guru: centang tiap butir langkah, disimpan di perangkat (localStorage).
// Bukan data penting — jika localStorage diblokir, centang hanya berlaku selama halaman terbuka.

export function guideKey(userId) {
  return `sas-guide:${userId ?? 'tamu'}`
}

/** Daftar id butir yang sudah dicentang (array string). Isi rusak = kosong. */
export function loadChecks(key, storage = globalThis.localStorage) {
  try {
    const value = JSON.parse(storage?.getItem(key) ?? '[]')
    return Array.isArray(value) ? value.filter((id) => typeof id === 'string') : []
  } catch {
    return []
  }
}

export function saveChecks(key, checks, storage = globalThis.localStorage) {
  try {
    storage?.setItem(key, JSON.stringify(checks))
  } catch {
    // localStorage penuh/diblokir: abaikan.
  }
}

/** Centang/batalkan satu butir; mengembalikan array baru. */
export function toggleCheck(checks, id) {
  return checks.includes(id) ? checks.filter((item) => item !== id) : [...checks, id]
}

/** Langkah selesai jika semua butirnya dicentang. */
export function stepDone(step, checks) {
  return step.items.length > 0 && step.items.every((item) => checks.includes(item.id))
}

/** {done, total, percent} dihitung per butir, agar bilah progres bergerak tiap kali mencentang. */
export function guideProgress(steps, checks) {
  const ids = steps.flatMap((step) => step.items.map((item) => item.id))
  const done = ids.filter((id) => checks.includes(id)).length
  return {
    done,
    total: ids.length,
    percent: ids.length ? Math.round((done / ids.length) * 100) : 0,
  }
}

/** Langkah pertama yang belum selesai (untuk dibuka saat halaman dimuat); semua selesai = langkah terakhir. */
export function firstOpenStep(steps, checks) {
  const index = steps.findIndex((step) => !stepDone(step, checks))
  return index === -1 ? steps.length - 1 : index
}
