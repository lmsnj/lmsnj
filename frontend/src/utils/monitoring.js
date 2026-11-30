// Fungsi murni halaman Monitoring (lihat apps/monitoring di backend).

export const PERIODS = [
  { value: 'minggu_ini', label: 'Minggu ini' },
  { value: 'bulan_ini', label: 'Bulan ini' },
  { value: 'semester_ini', label: 'Semester ini' },
  { value: 'rentang', label: 'Rentang tanggal' },
]

export const EMPTY_FILTERS = {
  period: '',
  date_from: '',
  date_to: '',
  major: '',
  category: '',
  classroom: '',
  teacher: '',
}

/** Parameter query tanpa isian kosong; tanggal hanya dikirim untuk periode rentang. */
export function filterParams(filters) {
  const params = {}
  for (const [key, value] of Object.entries(filters)) {
    if (value === '' || value === null || value === undefined) continue
    if ((key === 'date_from' || key === 'date_to') && filters.period !== 'rentang') continue
    params[key] = value
  }
  // Rentang belum lengkap: periode bawaan sekolah yang dipakai.
  if (params.period === 'rentang' && !(params.date_from && params.date_to)) {
    delete params.period
    delete params.date_from
    delete params.date_to
  }
  return params
}

/** Warna status menurut posisinya di monitoring.ambang_status (0 = tertinggi, terakhir = merah). */
export function statusTone(level, bandCount = 3) {
  if (level === null || level === undefined) return 'bg-slate-100 text-slate-500 ring-slate-200'
  if (level === 0) return 'bg-brand-50 text-brand-700 ring-brand-200'
  if (level >= bandCount - 1) return 'bg-red-50 text-red-700 ring-red-200'
  return 'bg-amber-50 text-amber-700 ring-amber-200'
}

const number = (value) => Number(value).toLocaleString('id-ID', { maximumFractionDigits: 1 })

export function formatPercent(value) {
  if (value === null || value === undefined) return '–'
  return `${number(value)}%`
}

/** "3 / 4,5" — target bisa pecahan (target per pekan x pekan). */
export function formatProgress(achieved, target) {
  if (!target) return `${number(achieved)} / –`
  return `${number(achieved)} / ${number(target)}`
}

export function formatDateTime(value) {
  if (!value) return 'Belum ada'
  return new Intl.DateTimeFormat('id-ID', { dateStyle: 'medium', timeStyle: 'short' }).format(
    new Date(value),
  )
}

/** Tanggal "YYYY-MM-DD" (tanpa jam) dibaca sebagai tanggal lokal agar tidak bergeser sehari. */
export function formatDay(value) {
  if (!value) return '–'
  const [year, month, day] = value.split('-').map(Number)
  return new Intl.DateTimeFormat('id-ID', { dateStyle: 'medium' }).format(
    new Date(year, month - 1, day),
  )
}

export function periodLabel(period) {
  if (!period) return ''
  return `${formatDay(period.date_from)} – ${formatDay(period.date_to)}`
}

/** Cari nama/NIP/kelas-mapel guru, saring status, lalu urutkan (`score` = terendah dulu). */
export function filterTeachers(rows, { search = '', status = '', sort = 'name' } = {}) {
  const query = search.trim().toLowerCase()
  const result = rows.filter((row) => {
    if (status === 'none' && row.status !== null) return false
    if (status && status !== 'none' && row.status !== status) return false
    if (!query) return true
    return `${row.full_name} ${row.nip ?? ''} ${row.assignments.join(' ')}`
      .toLowerCase()
      .includes(query)
  })
  if (sort === 'score') {
    // Guru tanpa skor (belum punya jadwal/kelas) di paling bawah.
    result.sort((a, b) => (a.score ?? Infinity) - (b.score ?? Infinity))
  }
  return result
}

/** Indikator katalog yang belum dipilih (tombol "Tambah indikator" di Pengaturan). */
export function unusedIndicators(catalog, rows) {
  const used = new Set(rows.map((row) => row.code))
  return catalog.filter((indicator) => !used.has(indicator.code))
}

/** Baris baru dari katalog: bobot 0, target bawaan untuk indikator hitungan. */
export function newIndicatorRow(indicator) {
  const row = { code: indicator.code, weight: 0 }
  if (indicator.counted) row.target = indicator.target
  return row
}

/** "18 / 24 JP (75%)" — JP terlaksana dibanding JP terjadwal di periode. */
export function formatJp(jp) {
  if (!jp?.scheduled) return '–'
  return `${number(jp.recorded)} / ${number(jp.scheduled)} JP (${formatPercent(jp.rate)})`
}

/** Keterangan JP resmi: "JP resmi 24/pekan × 4,3 pekan = 103,2" (sumber Distribusi JP / jadwal). */
export function officialJpLabel(jp) {
  if (!jp?.weekly) return 'JP resmi belum diisi'
  const source = jp.weekly_source === 'distribusi' ? 'Distribusi JP' : 'jadwal mingguan'
  return `${number(jp.weekly)} JP/pekan (${source}) → ${number(jp.official)} JP di periode ini`
}
