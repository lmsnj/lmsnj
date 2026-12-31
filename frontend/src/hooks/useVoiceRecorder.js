import { useCallback, useEffect, useRef, useState } from 'react'
import { MAX_AUDIO_SECONDS, recordingFormat } from '../utils/chatFiles'

const supported = () =>
  typeof MediaRecorder !== 'undefined' && Boolean(navigator.mediaDevices?.getUserMedia)

/**
 * Perekam pesan suara. `state`: idle -> recording -> (batas waktu) full. `finish()` mengembalikan
 * { file, duration }; `cancel()` membuang rekaman. Mikrofon selalu dimatikan setelah selesai.
 */
export default function useVoiceRecorder() {
  const [state, setState] = useState('idle')
  const [seconds, setSeconds] = useState(0)
  const session = useRef(null)
  const starting = useRef(false)
  const mounted = useRef(true)

  const release = useCallback(() => {
    const current = session.current
    session.current = null
    if (!current) return
    clearInterval(current.timer)
    if (current.recorder.state !== 'inactive') current.recorder.stop()
    current.stream.getTracks().forEach((track) => track.stop())
  }, [])

  useEffect(() => {
    mounted.current = true
    return () => {
      mounted.current = false
      release()
    }
  }, [release])

  const start = useCallback(async () => {
    if (starting.current || session.current) return
    const format = supported() && recordingFormat((type) => MediaRecorder.isTypeSupported(type))
    if (!format) throw new Error('Browser ini belum bisa merekam suara. Gunakan Chrome terbaru.')
    starting.current = true
    let stream
    try {
      stream = await navigator.mediaDevices.getUserMedia({ audio: true })
    } catch (error) {
      throw new Error(
        error.name === 'NotFoundError'
          ? 'Mikrofon tidak ditemukan.'
          : 'Mikrofon belum diizinkan. Izinkan mikrofon untuk situs ini di pengaturan browser.',
        { cause: error },
      )
    } finally {
      starting.current = false
    }
    if (!mounted.current) {
      stream.getTracks().forEach((track) => track.stop())
      return
    }
    const recorder = new MediaRecorder(stream, {
      mimeType: format.mimeType,
      audioBitsPerSecond: 32000,
    })
    const chunks = []
    recorder.ondataavailable = (event) => event.data.size && chunks.push(event.data)
    const stopped = new Promise((resolve) => (recorder.onstop = resolve))
    const startedAt = Date.now()
    const current = { recorder, stream, chunks, stopped, format, duration: 0 }
    current.timer = setInterval(() => {
      current.duration = (Date.now() - startedAt) / 1000
      setSeconds(current.duration)
      if (current.duration >= MAX_AUDIO_SECONDS) {
        clearInterval(current.timer)
        recorder.stop()
        stream.getTracks().forEach((track) => track.stop())
        setState('full')
      }
    }, 200)
    session.current = current
    recorder.start()
    setSeconds(0)
    setState('recording')
  }, [])

  const cancel = useCallback(() => {
    release()
    setState('idle')
  }, [release])

  const finish = useCallback(async () => {
    const current = session.current
    if (!current) return null
    release()
    setState('idle')
    await current.stopped
    const { mimeType, ext } = current.format
    const file = new File(current.chunks, `pesan-suara.${ext}`, { type: mimeType.split(';')[0] })
    // Ketukan tidak sengaja (di bawah 1 detik) tidak dikirim.
    return current.duration < 1 || !file.size
      ? null
      : { file, duration: Math.round(current.duration) }
  }, [release])

  return { state, seconds, start, cancel, finish }
}
