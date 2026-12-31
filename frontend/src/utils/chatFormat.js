// Fungsi murni Ruang Obrolan (dipakai components/chat/; ada test-nya).

const timeFormat = new Intl.DateTimeFormat('id-ID', { hour: '2-digit', minute: '2-digit' })
const weekdayFormat = new Intl.DateTimeFormat('id-ID', { weekday: 'long' })
const dateFormat = new Intl.DateTimeFormat('id-ID', {
  day: 'numeric',
  month: 'long',
  year: 'numeric',
})
const shortDateFormat = new Intl.DateTimeFormat('id-ID', {
  day: '2-digit',
  month: '2-digit',
  year: '2-digit',
})

export const clockTime = (value) => timeFormat.format(new Date(value))

// Selisih hari kalender (bukan 24 jam): pesan pukul 23.59 kemarin tetap "Kemarin".
function daysAgo(value, now) {
  const midnight = (date) => new Date(date.getFullYear(), date.getMonth(), date.getDate())
  return Math.round((midnight(now) - midnight(new Date(value))) / 86400000)
}

/** Pemisah hari di isi obrolan: Hari ini, Kemarin, nama hari (sepekan terakhir), lalu tanggal. */
export function dayLabel(value, now = new Date()) {
  const days = daysAgo(value, now)
  if (days <= 0) return 'Hari ini'
  if (days === 1) return 'Kemarin'
  return (days < 7 ? weekdayFormat : dateFormat).format(new Date(value))
}

/** Waktu di daftar percakapan: jam untuk hari ini, selebihnya hari/tanggal singkat. */
export function listTime(value, now = new Date()) {
  if (!value) return ''
  const days = daysAgo(value, now)
  if (days <= 0) return clockTime(value)
  return days < 7 ? dayLabel(value, now) : shortDateFormat.format(new Date(value))
}

/** Teks di bawah nama lawan bicara; kosong jika ia belum pernah tercatat membuka aplikasi. */
export function presenceText(status, now = new Date()) {
  if (!status) return ''
  if (status.typing) return 'sedang mengetik…'
  if (status.online) return 'online'
  if (!status.last_seen_at) return ''
  const day = dayLabel(status.last_seen_at, now)
  return `terakhir dilihat ${day.toLowerCase()} pukul ${clockTime(status.last_seen_at)}`
}

/** Memecah teks menjadi potongan biasa dan tautan. Hanya http(s) & www yang menjadi tautan. */
export function linkParts(text) {
  const parts = []
  let last = 0
  for (const match of text.matchAll(/(?:https?:\/\/|www\.)[^\s<>"]+/gi)) {
    // Tanda baca penutup kalimat bukan bagian alamat.
    const url = match[0].replace(/[.,!?;:)\]}'’”]+$/, '')
    if (match.index > last) parts.push({ text: text.slice(last, match.index) })
    parts.push({ text: url, href: /^www\./i.test(url) ? `https://${url}` : url })
    last = match.index + url.length
  }
  if (last < text.length) parts.push({ text: text.slice(last) })
  return parts
}

/** Menggabungkan pesan tanpa ganda, urut dari yang terlama. Versi terbaru menang. */
export function mergeMessages(current, incoming) {
  if (!incoming.length) return current
  const byId = new Map(current.map((message) => [message.id, message]))
  incoming.forEach((message) => byId.set(message.id, message))
  return [...byId.values()].sort((a, b) => a.id - b.id)
}

/** Menerapkan hasil pengecekan berkala: pesan baru, centang dibaca, dan pesan yang dihapus. */
export function applySync(current, sync, userId) {
  const deleted = new Set(sync.deleted)
  const hideDeleted = (message) => {
    let next = message
    if (deleted.has(message.id) && !message.deleted) {
      next = { ...next, deleted: true, body: '', reply_to: null, attachment: null }
    }
    if (next.reply_to && deleted.has(next.reply_to.id) && !next.reply_to.deleted) {
      next = { ...next, reply_to: { ...next.reply_to, deleted: true, body: '' } }
    }
    if (next.sender === userId && !next.read_at && next.id <= sync.read_up_to) {
      next = { ...next, read_at: true }
    }
    return next
  }
  const merged = mergeMessages(current, sync.messages)
  const next = merged.map(hideDeleted)
  // Tanpa perubahan: kembalikan daftar yang sama agar layar tidak digambar ulang tiap 3 detik.
  return next.length === current.length && next.every((m, i) => m === current[i]) ? current : next
}

/** Baris yang ditampilkan: pemisah hari, pemisah "belum dibaca", dan pesan (`first` = berekor). */
export function threadRows(messages, firstUnreadId = null, now = new Date()) {
  const rows = []
  let day = null
  let sender = null
  messages.forEach((message) => {
    const label = dayLabel(message.created_at, now)
    if (label !== day) {
      rows.push({ type: 'day', key: `day-${message.id}`, label })
      day = label
      sender = null
    }
    if (message.id === firstUnreadId) {
      rows.push({ type: 'unread', key: 'unread' })
      sender = null
    }
    rows.push({ type: 'message', key: message.id, message, first: message.sender !== sender })
    sender = message.sender
  })
  return rows
}

/** Pesan bisa dihapus dalam 24 jam (sama dengan DELETE_WITHIN di backend). */
export const isDeletable = (message, now = new Date()) =>
  now - new Date(message.created_at) < 24 * 60 * 60 * 1000

/**
 * Id pesan pertama yang belum dibaca saat percakapan dibuka. `count` = jumlah belum dibaca di daftar
 * percakapan: dipakai jika riwayat termuat dua kali (muatan pertama sudah menandai semuanya dibaca).
 */
export function firstUnreadId(messages, userId, count = 0) {
  const incoming = messages.filter((m) => m.sender !== userId && !m.deleted)
  const unread = incoming.filter((m) => !m.read_at)
  const shown = unread.length || !count ? unread : incoming.slice(-count)
  return shown[0]?.id ?? null
}
