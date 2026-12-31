// Fungsi murni lampiran obrolan (batas harus sama dengan backend/apps/chat/attachments.py; ada test-nya).
import { MAX_UPLOAD_MB } from './constants.js'

export const PHOTO_ACCEPT = 'image/jpeg,image/png,image/webp,image/gif'
export const DOCUMENT_ACCEPT = '.pdf,.doc,.docx,.xls,.xlsx,.ppt,.pptx,.zip'
export const MAX_AUDIO_SECONDS = 180
export const MAX_PHOTOS = 10 // sekali pilih
export const MAX_PHOTO_SIDE = 1600

/** "820 KB" / "1,4 MB". */
export function fileSize(bytes) {
  if (bytes < 1024 * 1024) return `${Math.max(1, Math.round(bytes / 1024))} KB`
  return `${(bytes / 1024 / 1024).toFixed(1).replace('.', ',')} MB`
}

/** Detik -> "0:07" / "2:05". */
export function clock(seconds) {
  const total = Math.max(0, Math.floor(seconds || 0))
  return `${Math.floor(total / 60)}:${String(total % 60).padStart(2, '0')}`
}

/** Pesan error untuk dokumen yang tidak bisa dikirim, atau kosong jika boleh. */
export function documentError(file) {
  const ext = `.${file.name.split('.').pop().toLowerCase()}`
  if (!DOCUMENT_ACCEPT.split(',').includes(ext)) {
    return 'Jenis file ini tidak bisa dikirim. Gunakan PDF, Word, Excel, PowerPoint, atau ZIP.'
  }
  if (file.size > MAX_UPLOAD_MB * 1024 * 1024) return `Ukuran file maksimal ${MAX_UPLOAD_MB} MB.`
  return ''
}

/** Ukuran foto setelah diperkecil, perbandingan sisinya tetap. */
export function fitPhoto(width, height, max = MAX_PHOTO_SIDE) {
  const scale = Math.min(1, max / Math.max(width, height))
  return { width: Math.round(width * scale), height: Math.round(height * scale) }
}

// AAC (m4a) didahulukan karena bisa diputar di semua HP; WEBM tidak didukung iPhone lama.
const RECORDING_TYPES = [
  ['audio/mp4;codecs=mp4a.40.2', 'm4a'],
  ['audio/webm;codecs=opus', 'webm'],
  ['audio/mp4', 'm4a'],
  ['audio/ogg;codecs=opus', 'ogg'],
]

/** Format rekaman pertama yang didukung browser: { mimeType, ext }, atau null. */
export function recordingFormat(isSupported) {
  const found = RECORDING_TYPES.find(([mimeType]) => isSupported(mimeType))
  return found ? { mimeType: found[0], ext: found[1] } : null
}

/** Teks kutipan untuk pesan yang dibalas (sama dengan `summary` di backend). */
export function messageSummary({ body, attachment }) {
  if (!attachment) return body
  if (attachment.kind === 'document') return `📄 ${body || attachment.name}`
  if (attachment.kind === 'audio') return '🎤 Pesan suara'
  return `📷 ${body || 'Foto'}`
}
