// Fungsi murni surat teguran (Monitoring Tahap 8b, apps/monitoring/letters.py di backend).

const MONTHS = [
  'Januari',
  'Februari',
  'Maret',
  'April',
  'Mei',
  'Juni',
  'Juli',
  'Agustus',
  'September',
  'Oktober',
  'November',
  'Desember',
]

/** "2026-11-30" -> "30 November 2026" (tanggal surat resmi). */
export function letterDate(value) {
  if (!value) return ''
  const [year, month, day] = value.split('-').map(Number)
  return `${day} ${MONTHS[month - 1]} ${year}`
}

/**
 * Isi surat (teks biasa) -> blok tampilan: paragraf, atau daftar bernomor untuk baris "1. ...".
 * Baris kosong memisahkan paragraf.
 */
export function letterBlocks(body) {
  const blocks = []
  for (const line of (body ?? '').split('\n')) {
    const text = line.trim()
    const item = text.match(/^(\d+)\.\s+(.*)$/)
    const last = blocks.at(-1)
    if (!text) {
      blocks.push(null)
    } else if (item) {
      if (last?.type === 'list') last.items.push(item[2])
      else blocks.push({ type: 'list', items: [item[2]] })
    } else if (last?.type === 'paragraph') {
      last.text += ` ${text}`
    } else {
      blocks.push({ type: 'paragraph', text })
    }
  }
  return blocks.filter(Boolean)
}

/** Baris alamat & kontak di bawah nama sekolah pada kop. */
export function letterheadLines(head) {
  if (!head) return []
  const contact = [
    head.phone && `Telp. ${head.phone}`,
    head.email && `Email: ${head.email}`,
    head.website,
  ].filter(Boolean)
  return [head.address, contact.join(' · '), head.npsn && `NPSN: ${head.npsn}`].filter(Boolean)
}

/** Pesan WhatsApp untuk surat: ringkas + tautan untuk membuka surat ber-kop di LMS. */
export function letterMessage(letter, link) {
  return [
    `Assalamu'alaikum Bapak/Ibu ${letter.teacher_name},`,
    '',
    `Dengan hormat, bersama ini kami sampaikan ${letter.level_label} dari ${letter.signer_title}:`,
    `Nomor  : ${letter.number}`,
    `Perihal: ${letter.subject}`,
    `Tanggal: ${letterDate(letter.issued_on)}`,
    '',
    `Surat lengkap (dengan kop resmi) dapat dibuka di LMS: ${link}`,
    'Mohon dibaca dan ditindaklanjuti. Terima kasih.',
  ].join('\n')
}

/** Status pengiriman untuk ditampilkan ke Kepala Sekolah. */
export function letterStatus(letter) {
  if (letter.status === 'cancelled') return { label: 'Dibatalkan', tone: 'slate' }
  if (letter.read_at) return { label: 'Sudah dibaca', tone: 'green' }
  return { label: 'Belum dibaca', tone: 'amber' }
}
