// Aturan halaman buku digital (menu Panduan). Halaman 0 = sampul, 1 = daftar isi, lalu isi, terakhir sampul belakang.
// Layar lebar menampilkan dua halaman seperti buku terbuka: sampul sendirian di kanan, lalu 1-2, 3-4, ...

export const FIRST_CONTENT = 2

/** Daftar halaman. Dua halaman: jumlahnya digenapkan agar sampul belakang ada di sisi kiri. */
export function bookPages(contentCount, double) {
  const pages = [{ kind: 'cover' }, { kind: 'toc' }]
  for (let index = 0; index < contentCount; index += 1) pages.push({ kind: 'content', index })
  if (double && pages.length % 2 === 0) pages.push({ kind: 'blank' })
  pages.push({ kind: 'back' })
  return pages
}

/** Halaman awal bukaan yang memuat `page`. */
export function spreadStart(page, double) {
  if (!double || page <= 0) return Math.max(0, page)
  return page % 2 === 1 ? page : page - 1
}

/** [halaman kiri, halaman kanan]; null = tidak ada. Satu halaman: selalu di "kanan". */
export function spreadPages(start, total, double) {
  if (!double || start === 0) return [null, start]
  return [start, start + 1 < total ? start + 1 : null]
}

/** Bukaan berikutnya (step 1) atau sebelumnya (step -1), tidak melewati ujung buku. */
export function turnPage(start, step, total, double) {
  const last = spreadStart(total - 1, double)
  if (!double) return Math.min(last, Math.max(0, start + step))
  if (step > 0) return Math.min(last, start === 0 ? 1 : start + 2)
  return Math.max(0, start <= 1 ? 0 : start - 2)
}

/** Ukuran satu halaman agar buku muat di layar. */
export function pageSize(width, height, double) {
  if (!double) return { width: Math.floor(width), height: Math.floor(height) }
  const pageWidth = Math.min(width / 2, height * 0.8, 640)
  return { width: Math.floor(pageWidth), height: Math.floor(Math.min(height, pageWidth * 1.42)) }
}

/** Potongan teks di sekitar kata yang dicari: [sebelum, kata, sesudah], atau null. */
export function snippet(text, query, around = 40) {
  const clean = text.replace(/\s+/g, ' ').trim()
  const word = query.trim().toLowerCase()
  const at = word ? clean.toLowerCase().indexOf(word) : -1
  if (at < 0) return null
  const from = Math.max(0, at - around)
  const end = at + word.length
  return [
    (from > 0 ? '…' : '') + clean.slice(from, at),
    clean.slice(at, end),
    clean.slice(end, end + around) + (end + around < clean.length ? '…' : ''),
  ]
}
