// Tampilan sel rekap asesmen (admin & wali kelas). Status dari backend results.py.
const STATUS_CLASSES = {
  passed: 'font-semibold text-brand-700',
  graded: 'text-slate-900',
  remedial: 'font-semibold text-amber-700',
  pending: 'text-amber-700',
  failed: 'font-semibold text-red-600',
  none: 'text-slate-300',
}

export function recapCellClass(status) {
  return STATUS_CLASSES[status] ?? STATUS_CLASSES.none
}

/** Teks singkat sel: nilai akhir, "Esai" (menunggu nilai esai), atau "-" (belum mengerjakan). */
export function recapCellText(cell, format) {
  if (!cell || cell.status === 'none') return '-'
  if (cell.status === 'pending') return 'Esai'
  // Nilai akhir remedial dibatasi KKM; nilai asli remedial tetap ditampilkan, mis. "35 (R: 80)".
  if (cell.remedial_score != null)
    return `${format(cell.score)} (R: ${format(cell.remedial_score)})`
  return format(cell.score)
}

/** Cocokkan grup asesmen dengan kata kunci (judul, mapel, kelas). */
export function matchGroup(group, query) {
  const words = query.toLowerCase().split(/\s+/).filter(Boolean)
  const text = `${group.title} ${group.subject_name} ${group.classrooms.join(' ')}`.toLowerCase()
  return words.every((word) => text.includes(word))
}
