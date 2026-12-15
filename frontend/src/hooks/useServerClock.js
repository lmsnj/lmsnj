import { useEffect, useState } from 'react'

/**
 * Jam yang mengikuti jam SERVER: `offset` = selisih jam server dan jam perangkat (ms), dihitung
 * sekali saat respons API tiba (utils/sasSchedule.js::clockOffset). Hook ini berdetak tiap detik
 * memakai jam perangkat + selisih itu, jadi jam komputer lab yang salah tidak memengaruhi
 * hitung mundur maupun status.
 */
export default function useServerClock(offset = 0) {
  const [deviceNow, setDeviceNow] = useState(() => Date.now())

  useEffect(() => {
    const timer = setInterval(() => setDeviceNow(Date.now()), 1000)
    return () => clearInterval(timer)
  }, [])

  return deviceNow + offset
}
