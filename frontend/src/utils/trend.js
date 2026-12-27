// Fungsi murni grafik perkembangan nilai siswa (RPT-L01..L03), dipakai `components/charts/LineChart.jsx` & TrendView.

/** Batas sumbu nilai: bawah = kelipatan 10 di bawah nilai terkecil (sisa 5 poin), atas selalu 100. */
export function scoreDomain(values) {
  const present = values.filter((v) => v !== null && v !== undefined)
  if (!present.length) return [0, 100]
  const low = Math.max(0, Math.floor((Math.min(...present) - 5) / 10) * 10)
  return [Math.min(low, 90), 100]
}

/** Garis kisi-kisi sumbu y tiap 10 (atau 20 jika rentang lebar). */
export function gridTicks([low, high]) {
  const step = high - low > 50 ? 20 : 10
  const ticks = []
  for (let v = low; v <= high; v += step) ticks.push(v)
  return ticks
}

/** Perintah path SVG; nilai kosong memutus garis (tidak disambung lurus melewati semester tanpa nilai). */
export function linePath(points) {
  let path = ''
  let pen = false
  for (const point of points) {
    if (point === null) {
      pen = false
      continue
    }
    path += `${pen ? 'L' : 'M'}${point[0].toFixed(1)},${point[1].toFixed(1)} `
    pen = true
  }
  return path.trim()
}

export function semesterLabel(semester) {
  return `Smt ${semester.semester_number}`
}

/** Teks perubahan dari semester sebelumnya: "+6,5" / "−2" / "tetap"; null = belum bisa dibandingkan. */
export function changeText(change) {
  if (change === null || change === undefined) return null
  if (change === 0) return 'tetap'
  const value = Math.abs(change).toLocaleString('id-ID', { maximumFractionDigits: 2 })
  return change > 0 ? `+${value}` : `−${value}`
}

export function formatScore(value) {
  if (value === null || value === undefined) return '–'
  return value.toLocaleString('id-ID', { maximumFractionDigits: 2 })
}

/** Tabel untuk tombol "Tabel": satu baris per semester, kolom rata-rata, peringkat, dan mapel pembanding. */
export function trendTable(data, subject) {
  const columns = ['Semester', 'Rata-rata', 'Peringkat']
  if (subject) columns.push(subject.name)
  const rows = data.semesters.map((s, index) => {
    const row = [
      `${semesterLabel(s)} · ${s.class_group_name} (${s.academic_year})`,
      formatScore(s.average),
      s.rank ? `${s.rank} dari ${s.class_size}` : '–',
    ]
    if (subject) row.push(formatScore(subject.scores[index]))
    return row
  })
  return { columns, rows }
}
