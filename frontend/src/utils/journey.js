// Fungsi murni grafik perjalanan nilai (RPT-B10).

/**
 * Titik grafik dari reportTimeline: posisi x & y dalam persen (y = 0 di atas). Semester tanpa rata-rata: y = null.
 * Rentang dipersempit ke nilai yang ada supaya naik-turunnya terlihat; angkanya selalu ditulis di tiap titik.
 */
export function journeyPoints(reports) {
  const values = reports.map((r) => r.average).filter((v) => v !== null && v !== undefined)
  const low = Math.min(...values)
  const high = Math.max(...values)
  const span = Math.max(high - low, 4)
  const middle = (low + high) / 2
  return reports.map((report, index) => ({
    key: report.key,
    x: ((index + 0.5) * 100) / reports.length,
    y:
      report.average === null || report.average === undefined
        ? null
        : 50 - ((report.average - middle) / span) * 100,
  }))
}

/** Garis SVG antar titik; terputus di semester tanpa nilai. */
export function journeyPath(points) {
  let pen = false
  return points
    .map((p) => {
      if (p.y === null) {
        pen = false
        return ''
      }
      const command = `${pen ? 'L' : 'M'}${p.x.toFixed(2)},${p.y.toFixed(2)}`
      pen = true
      return command
    })
    .filter(Boolean)
    .join(' ')
}

/** Jumlah mapel per predikat (urutan predikat dipertahankan, yang nol dibuang). */
export function predicateCounts(subjects, predicates) {
  return (predicates ?? [])
    .map((p, index) => ({
      name: p.name,
      index, // untuk warna
      count: subjects.filter(
        (s) => s.score !== null && s.score >= p.min_score && s.score <= p.max_score,
      ).length,
    }))
    .filter((p) => p.count)
}
