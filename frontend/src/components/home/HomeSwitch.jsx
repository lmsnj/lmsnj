import { useContext, useEffect } from 'react'
import { SettingsContext } from '../../context/settings-context'
import useAuth from '../../hooks/useAuth'
import Spinner from '../Spinner'

const storageKey = (school) => `lms_home_${school?.id ?? 'none'}`

function remembered(school) {
  try {
    return localStorage.getItem(storageKey(school))
  } catch {
    return null
  }
}

/**
 * Memilih gaya Beranda sekolah aktif (pengaturan `tampilan.beranda`). Pilihan terakhir diingat di
 * perangkat supaya Beranda langsung tampil tanpa menunggu pengaturan, dan tidak berkedip berganti gaya.
 */
export default function HomeSwitch({ classic, interactive }) {
  const { school } = useAuth()
  const settings = useContext(SettingsContext)
  const loaded = settings?.values?.['tampilan.beranda']
  useEffect(() => {
    if (!loaded) return
    try {
      localStorage.setItem(storageKey(school), loaded)
    } catch {
      // Penyimpanan browser penuh/dimatikan: cukup menunggu pengaturan setiap kali.
    }
  }, [loaded, school])

  const style = loaded ?? remembered(school) ?? (settings?.ready ? 'klasik' : null)
  if (!style) {
    return (
      <div className="py-16 text-center text-brand-600">
        <Spinner className="size-8" />
      </div>
    )
  }
  return style === 'interaktif' ? interactive : classic
}
