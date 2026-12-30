import { dashboardApi } from '../api/dashboard'
import { clockOffset } from '../utils/sasSchedule'
import useFetch from './useFetch'
import usePolling from './usePolling'

// Selisih jam server & perangkat dihitung saat respons tiba, bukan saat render.
const loadLive = () =>
  dashboardApi.live().then((data) => ({ ...data, offset: clockOffset(data.server_time) }))

/**
 * Data Beranda Interaktif: ringkasan peran (`data`) + keadaan hari ini (`live`), dimuat bersamaan.
 * Disegarkan tiap `refreshMs` selama tab dilihat, jadi hari & presensi ikut berganti tanpa muat ulang.
 */
export default function useLiveHome(refreshMs) {
  const summary = useFetch(dashboardApi.get)
  const live = useFetch(loadLive)
  usePolling(() => {
    summary.reload()
    live.reload()
  }, refreshMs)
  const ready = Boolean(summary.data && live.data)
  return {
    data: summary.data,
    live: live.data,
    ready,
    // Gagal menyegarkan tidak menghapus isi yang sudah tampil.
    error: ready ? '' : summary.error || live.error,
  }
}
