// Fungsi murni untuk pengumuman & pop-up pengumuman siswa (ada test-nya).

export const LEVEL_OPTIONS = [
  { value: 'info', label: 'Info' },
  { value: 'important', label: 'Penting' },
  { value: 'warning', label: 'Peringatan' },
]

export const levelLabel = (level) =>
  LEVEL_OPTIONS.find((option) => option.value === level)?.label ?? 'Info'

/** Halaman mengerjakan asesmen: pop-up tidak boleh menutupi soal atau mengganggu waktu ujian. */
export const isExamPath = (pathname) => /^\/siswa\/asesmen\/[^/]+/.test(pathname)

/** Pop-up yang masih harus ditampilkan, tanpa yang sudah ditutup di layar ini. */
export const popupQueue = (items, dismissed) =>
  (items ?? []).filter((item) => !dismissed.includes(item.id))

/** Keterangan pop-up di kartu pengumuman; `today` = "YYYY-MM-DD" (null = bukan pop-up). */
export function popupStatus(announcement, today) {
  if (!announcement.show_popup) return null
  const ended = announcement.popup_until && announcement.popup_until < today
  return `${ended ? 'Pop-up berakhir' : 'Pop-up siswa'} · dibaca ${announcement.read_count} siswa`
}
