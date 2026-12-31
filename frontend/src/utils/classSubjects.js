/** Perubahan daftar mapel rombel: jumlah yang berubah + mapel bernilai yang baru dikeluarkan (perlu konfirmasi). */
export function subjectChanges(subjects, excluded) {
  const changed = subjects.filter((s) => s.excluded !== excluded.includes(s.id))
  return { count: changed.length, graded: changed.filter((s) => !s.excluded && s.graded > 0) }
}
