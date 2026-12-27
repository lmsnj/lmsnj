// Fungsi murni tab Analisis (RPT-H14).

/** Batas sumbu grafik rentang: kelipatan 10 yang memuat semua nilai. */
export function rangeDomain(subjects) {
  const values = subjects.flatMap((s) => [s.lowest, s.highest]).filter((v) => v !== null)
  if (!values.length) return [0, 100]
  const low = Math.floor(Math.min(...values) / 10) * 10
  const high = Math.ceil(Math.max(...values) / 10) * 10
  return low === high ? [Math.max(0, low - 10), low || 10] : [low, high]
}

/** sort: order (urutan rapor) | low (rata-rata terendah) | spread (selisih terbesar). Mapel tanpa nilai di akhir. */
export function sortSubjects(subjects, sort) {
  if (sort === 'order') return subjects
  const rank = (s) => {
    if (s.average === null) return Infinity
    return sort === 'low' ? s.average : s.lowest - s.highest
  }
  return [...subjects].sort((a, b) => (rank(a) === rank(b) ? 0 : rank(a) - rank(b)))
}

/** Kelengkapan data PKL satu rombel. */
export function pklProgress(students, objectives) {
  return {
    placed: students.filter((s) => s.place).length,
    mentored: students.filter((s) => s.mentor_name).length,
    graded: students.filter(
      (s) =>
        objectives.length > 0 && objectives.every((o) => (s.cells[o.id]?.score ?? null) !== null),
    ).length,
  }
}
