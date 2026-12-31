import { Download, FileText, FileX, ImageOff, Mic, Pause, Play, X } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'
import { loadAuthImage } from '../../api/images'
import { clock, fileSize } from '../../utils/chatFiles'
import AuthImage from '../AuthImage'
import Spinner from '../Spinner'

function saveAs(url, name) {
  const link = document.createElement('a')
  link.href = url
  link.download = name
  link.click()
}

function PhotoViewer({ src, name, onClose }) {
  useEffect(() => {
    const handleKey = (event) => event.key === 'Escape' && onClose()
    document.addEventListener('keydown', handleKey)
    return () => document.removeEventListener('keydown', handleKey)
  }, [onClose])
  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-label={name}
      className="fixed inset-0 z-50 flex flex-col bg-black/90"
    >
      <div className="flex items-center justify-end gap-2 p-3 text-white">
        <button
          type="button"
          onClick={() => saveAs(src, name)}
          aria-label="Unduh foto"
          className="rounded-full p-2.5 hover:bg-white/15"
        >
          <Download className="size-6" aria-hidden="true" />
        </button>
        <button
          type="button"
          onClick={onClose}
          aria-label="Tutup foto"
          autoFocus
          className="rounded-full p-2.5 hover:bg-white/15"
        >
          <X className="size-6" aria-hidden="true" />
        </button>
      </div>
      <div className="flex min-h-0 flex-1 items-center justify-center p-2" onClick={onClose}>
        <img
          src={src}
          alt={name}
          onClick={(event) => event.stopPropagation()}
          className="max-h-full max-w-full object-contain"
        />
      </div>
    </div>
  )
}

function Photo({ attachment, url, localUrl }) {
  const [viewing, setViewing] = useState(null)
  const { width, height, name } = attachment
  // Tempat foto dipesan sesuai ukurannya, agar obrolan tidak melompat saat foto selesai dimuat.
  const style = { aspectRatio: width && height ? `${width} / ${height}` : '4 / 3' }
  const imageClass = 'size-full object-cover'
  const open = async () => setViewing(localUrl ?? (await loadAuthImage(url).catch(() => null)))
  return (
    <>
      <button
        type="button"
        onClick={open}
        aria-label={`Perbesar foto ${name}`}
        style={style}
        className="block max-h-80 w-64 max-w-full overflow-hidden rounded-lg bg-slate-200"
      >
        {localUrl ? (
          <img src={localUrl} alt={name} className={imageClass} />
        ) : (
          <AuthImage url={url} alt={name} className={imageClass} />
        )}
      </button>
      {viewing && <PhotoViewer src={viewing} name={name} onClose={() => setViewing(null)} />}
    </>
  )
}

function Voice({ attachment, url, localUrl }) {
  const audioRef = useRef(null)
  const [ready, setReady] = useState(false)
  const [state, setState] = useState('paused')
  const [time, setTime] = useState(0)
  const total = attachment.duration || 1

  const toggle = async () => {
    const audio = audioRef.current
    if (state === 'playing') {
      audio.pause()
      return
    }
    try {
      if (!ready) {
        setState('loading')
        // Dipasang langsung, bukan lewat atribut React: sumber yang terpasang dua kali membatalkan play().
        audio.src = localUrl ?? (await loadAuthImage(url))
        setReady(true)
      }
      await audio.play()
    } catch (error) {
      // iPhone bisa menolak memutar setelah menunggu unduhan: suara sudah siap, ketuk sekali lagi.
      setState(error.name === 'NotAllowedError' ? 'paused' : 'failed')
    }
  }

  return (
    <div className="flex w-60 max-w-full items-center gap-2 py-1 pr-5">
      <audio
        ref={audioRef}
        preload="none"
        onPlay={() => {
          // Hanya satu pesan suara yang berbunyi pada satu waktu.
          document.querySelectorAll('audio[data-chat]').forEach((other) => {
            if (other !== audioRef.current) other.pause()
          })
          setState('playing')
        }}
        onPause={() => setState('paused')}
        onEnded={() => {
          setState('paused')
          setTime(0)
        }}
        onTimeUpdate={(event) => setTime(event.currentTarget.currentTime)}
        data-chat
      />
      <button
        type="button"
        onClick={toggle}
        disabled={state === 'loading'}
        aria-label={state === 'playing' ? 'Jeda pesan suara' : 'Putar pesan suara'}
        className="flex size-10 shrink-0 items-center justify-center rounded-full bg-brand-600 text-white"
      >
        {state === 'loading' ? (
          <Spinner className="size-5" />
        ) : state === 'playing' ? (
          <Pause className="size-5" aria-hidden="true" />
        ) : (
          <Play className="ml-0.5 size-5" aria-hidden="true" />
        )}
      </button>
      <span className="min-w-0 flex-1">
        <input
          type="range"
          min={0}
          max={total}
          step={0.1}
          value={Math.min(time, total)}
          disabled={!ready}
          onChange={(event) => {
            audioRef.current.currentTime = Number(event.target.value)
            setTime(Number(event.target.value))
          }}
          aria-label="Posisi pesan suara"
          className="block h-4 w-full accent-brand-600"
        />
        <span className="flex items-center gap-1 text-[11px] text-slate-500">
          <Mic className="size-3" aria-hidden="true" />
          {state === 'failed' ? 'Tidak bisa diputar di HP ini' : clock(time || total)}
        </span>
      </span>
    </div>
  )
}

function DocumentFile({ attachment, url, localUrl }) {
  const [state, setState] = useState('idle')
  const download = async () => {
    setState('loading')
    try {
      saveAs(localUrl ?? (await loadAuthImage(url)), attachment.name)
      setState('idle')
    } catch {
      setState('failed')
    }
  }
  const ext = attachment.name.split('.').pop().toUpperCase()
  return (
    <button
      type="button"
      onClick={download}
      disabled={state === 'loading'}
      aria-label={`Unduh ${attachment.name}`}
      className="flex w-64 max-w-full items-center gap-2.5 rounded-lg bg-black/5 p-2.5 text-left hover:bg-black/10"
    >
      <FileText className="size-8 shrink-0 text-brand-700" aria-hidden="true" />
      <span className="min-w-0 flex-1">
        <span className="line-clamp-2 text-sm font-medium [overflow-wrap:anywhere]">
          {attachment.name}
        </span>
        <span className="text-xs text-slate-500">
          {state === 'failed'
            ? 'Gagal diunduh. Coba lagi'
            : `${ext} · ${fileSize(attachment.size)}`}
        </span>
      </span>
      {state === 'loading' ? (
        <Spinner className="size-5" />
      ) : (
        <Download className="size-5 shrink-0 text-slate-500" aria-hidden="true" />
      )}
    </button>
  )
}

const VIEWS = { image: Photo, audio: Voice, document: DocumentFile }

/** Lampiran di gelembung pesan. `localUrl` = file yang masih dikirim (belum ada di server). */
export default function Attachment({ attachment, url, localUrl }) {
  if (attachment.expired) {
    const Icon = attachment.kind === 'image' ? ImageOff : FileX
    return (
      <p className="flex items-center gap-1.5 py-1 pr-5 text-slate-500 italic">
        <Icon className="size-4 shrink-0" aria-hidden="true" /> File lama sudah dihapus dari server
      </p>
    )
  }
  const View = VIEWS[attachment.kind]
  return <View attachment={attachment} url={url} localUrl={localUrl} />
}
