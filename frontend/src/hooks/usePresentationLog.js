import { useEffect } from 'react'
import { monitoringApi } from '../api/monitoring'

/**
 * Catat "mode presentasi dibuka" sekali per materi untuk Monitoring (Tahap 8). Hanya jika fitur
 * monitoring menyala; gagal mencatat diabaikan (presentasi tetap berjalan).
 */
export default function usePresentationLog(materialId, enabled) {
  useEffect(() => {
    if (enabled && materialId) monitoringApi.log({ action: 'presentasi', material: materialId })
  }, [materialId, enabled])
}
