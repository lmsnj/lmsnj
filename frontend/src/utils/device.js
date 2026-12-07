// Kode perangkat ujian (asesmen "Kunci satu perangkat"): acak, disimpan di browser ini.
// Bukan identitas perangkat yang sebenarnya: menghapus data browser / mode penyamaran = perangkat baru.
const KEY = 'lms-perangkat-ujian'

export function makeDeviceId(random = Math.random) {
  if (typeof crypto !== 'undefined' && crypto.randomUUID) return crypto.randomUUID()
  return Array.from({ length: 32 }, () => Math.floor(random() * 16).toString(16)).join('')
}

export function deviceId(storage = globalThis.localStorage) {
  try {
    let id = storage.getItem(KEY)
    if (!id) {
      id = makeDeviceId()
      storage.setItem(KEY, id)
    }
    return id
  } catch {
    // localStorage diblokir: kode berlaku selama halaman terbuka.
    deviceId.fallback ??= makeDeviceId()
    return deviceId.fallback
  }
}
