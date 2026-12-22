import { AlertTriangle, Info, Megaphone } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'
import { useLocation } from 'react-router-dom'
import { announcementsApi } from '../api/announcements'
import useFetch from '../hooks/useFetch'
import { isExamPath, levelLabel, popupQueue } from '../utils/announcements'
import { formatDate } from '../utils/media'
import Badge from './Badge'
import Button from './Button'

const REFRESH_AFTER = 5 * 60 * 1000

const STYLES = {
  info: { icon: Info, badge: 'blue', bar: 'bg-sky-600', text: 'text-sky-600' },
  important: { icon: Megaphone, badge: 'amber', bar: 'bg-amber-500', text: 'text-amber-600' },
  warning: { icon: AlertTriangle, badge: 'red', bar: 'bg-red-600', text: 'text-red-600' },
}

function PopupDialog({ item, total, onConfirm }) {
  const [saving, setSaving] = useState(false)
  const boxRef = useRef(null)
  const buttonRef = useRef(null)
  const style = STYLES[item.level] ?? STYLES.info
  const Icon = style.icon

  // Fokus ke kotaknya (bukan tombol) agar pengumuman panjang tetap terbaca dari atas.
  useEffect(() => boxRef.current?.focus(), [])

  // Satu-satunya tombol di sini: Tab tidak boleh keluar ke halaman di belakang pop-up.
  const handleKeyDown = (event) => {
    if (event.key !== 'Tab') return
    event.preventDefault()
    buttonRef.current?.focus()
  }

  const handleConfirm = async () => {
    setSaving(true)
    try {
      await announcementsApi.acknowledge(item.id)
    } catch {
      // Jaringan bermasalah: siswa tetap bisa lanjut, pop-up muncul lagi saat aplikasi dibuka nanti.
    }
    onConfirm(item.id)
  }

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4">
      <div className="absolute inset-0 bg-slate-900/60" aria-hidden="true" />
      <div
        ref={boxRef}
        role="dialog"
        aria-modal="true"
        aria-labelledby="announcement-popup-title"
        tabIndex={-1}
        onKeyDown={handleKeyDown}
        className="relative max-h-[85dvh] w-full max-w-lg overflow-y-auto rounded-xl bg-white shadow-xl outline-none"
      >
        <div className={`sticky top-0 h-1.5 ${style.bar}`} />
        <div className="p-5">
          <div className="flex items-center gap-2">
            <Icon className={`size-5 ${style.text}`} aria-hidden="true" />
            <Badge color={style.badge}>{levelLabel(item.level)}</Badge>
            {total > 1 && (
              <span className="ml-auto text-xs text-slate-500">1 dari {total} pengumuman</span>
            )}
          </div>
          <h2
            id="announcement-popup-title"
            className="mt-3 text-lg leading-snug font-bold break-words text-slate-900"
          >
            {item.title}
          </h2>
          <p className="mt-3 text-sm leading-relaxed break-words whitespace-pre-line text-slate-700">
            {item.body}
          </p>
          <p className="mt-4 text-xs text-slate-500">
            {item.author_name ?? 'Admin'} · {item.target_label} · {formatDate(item.created_at)}
          </p>
          <Button ref={buttonRef} className="mt-5 w-full" loading={saving} onClick={handleConfirm}>
            Saya mengerti
          </Button>
        </div>
      </div>
    </div>
  )
}

/**
 * Pop-up pengumuman saat siswa login / membuka aplikasi. Muncul satu per satu dan baru tertutup
 * setelah "Saya mengerti" ditekan; setelah itu tidak tampil lagi untuk siswa itu.
 */
export default function AnnouncementPopup() {
  const { pathname } = useLocation()
  const inExam = isExamPath(pathname)
  const { data, reload } = useFetch(announcementsApi.popups)
  const [dismissed, setDismissed] = useState([])

  // Siswa sering membiarkan aplikasi terbuka di HP: cek lagi saat kembali, paling cepat tiap 5 menit.
  useEffect(() => {
    let lastCheck = Date.now()
    const handleVisible = () => {
      if (document.hidden || inExam || Date.now() - lastCheck < REFRESH_AFTER) return
      lastCheck = Date.now()
      reload()
    }
    document.addEventListener('visibilitychange', handleVisible)
    return () => document.removeEventListener('visibilitychange', handleVisible)
  }, [inExam, reload])

  const queue = popupQueue(data, dismissed)
  if (inExam || queue.length === 0) return null
  return (
    <PopupDialog
      key={queue[0].id}
      item={queue[0]}
      total={queue.length}
      onConfirm={(id) => setDismissed((ids) => [...ids, id])}
    />
  )
}
