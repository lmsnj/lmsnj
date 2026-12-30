// Fungsi murni status pembayaran (ada test-nya di payments.test.js).
// Pelunasan selalu dalam BULAN (0-12, bulan ke-1 = Juli); periode tagihan (pengaturan
// `pembayaran.periode`) hanya mengatur pilihan & namanya. Nama harus sama dengan
// backend/apps/payments/periods.py.

export const FULL_YEAR = 12
export const DEFAULT_PERIOD = 'triwulan'

const MONTH_NAMES = [
  'Juli',
  'Agustus',
  'September',
  'Oktober',
  'November',
  'Desember',
  'Januari',
  'Februari',
  'Maret',
  'April',
  'Mei',
  'Juni',
]

const PERIODS = {
  bulanan: { name: 'Bulan', step: 1 },
  triwulan: { name: 'Triwulan', step: 3 },
  caturwulan: { name: 'Caturwulan', step: 4 },
  semester: { name: 'Semester', step: 6 },
  tahunan: { name: 'Tahun', step: 12 },
}

const getPeriod = (period) => PERIODS[period] ?? PERIODS[DEFAULT_PERIOD]

export const periodName = (period) => getPeriod(period).name

/** 6 -> "Desember" (bulanan), "Triwulan 2", "Semester 1". Tidak pas dengan periode = nama bulan. */
export function periodLabel(months, period) {
  const { name, step } = getPeriod(period)
  if (!months) return 'Belum bayar'
  if (step === 1 || months % step) return MONTH_NAMES[months - 1]
  return step === FULL_YEAR ? 'Setahun' : `${name} ${months / step}`
}

/** Nama untuk pilihan, dengan keterangan bulannya: "Triwulan 2 (s.d. Desember)". */
function optionLabel(months, period) {
  const label = periodLabel(months, period)
  const month = MONTH_NAMES[months - 1]
  return !months || label === month ? label : `${label} (s.d. ${month})`
}

/**
 * Pilihan "lunas sampai" sesuai periode. `current` yang tidak pas dengan periode (sisa dari periode
 * lama, mis. lunas Januari di sekolah triwulan) ikut ditampilkan agar catatannya tidak berubah diam-diam.
 */
export function periodOptions(period, current = 0) {
  const { step } = getPeriod(period)
  const values = []
  for (let months = 0; months <= FULL_YEAR; months += step) values.push(months)
  if (!values.includes(current)) values.push(current)
  return values.sort((a, b) => a - b).map((value) => ({ value, label: optionLabel(value, period) }))
}

/** Bulan yang seharusnya sudah lunas hari ini: akhir periode yang sedang berjalan. */
export function dueMonths(academicYear, period, today = new Date()) {
  const startYear = Number(academicYear.slice(0, 4))
  const month = (today.getFullYear() - startYear) * 12 + today.getMonth() - 5 // Juli = 1
  const { step } = getPeriod(period)
  const running = Math.min(Math.max(month, 1), FULL_YEAR)
  return Math.ceil(running / step) * step
}
