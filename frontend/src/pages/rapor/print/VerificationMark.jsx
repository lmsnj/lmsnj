import QRCode from 'qrcode'
import { useEffect, useState } from 'react'
import { verificationUrl } from '../../../utils/rapor'

// QR + kode verifikasi keaslian di dokumen resmi (RPT-G04, H10). Hanya tampil bila backend memberi
// `verification` (dokumen Final / status kelulusan ditetapkan); pratinjau DRAF tidak punya kode.
export default function VerificationMark({ verification }) {
  const [svg, setSvg] = useState('')
  const code = verification?.code
  const url = code ? verificationUrl(code, window.location.origin) : ''

  useEffect(() => {
    if (!url) return undefined
    let alive = true
    QRCode.toString(url, { type: 'svg', errorCorrectionLevel: 'M', margin: 0 }).then((text) => {
      if (alive) setSvg(text)
    })
    return () => {
      alive = false
    }
  }, [url])

  if (!code) return null
  return (
    <div className="flex w-[28mm] flex-col items-center text-center text-black break-inside-avoid">
      <div
        className="size-[20mm] [&>svg]:size-full"
        role="img"
        aria-label={`QR verifikasi ${code}`}
        dangerouslySetInnerHTML={{ __html: svg }}
      />
      <p className="mt-0.5 font-mono text-[6.5pt] leading-tight tracking-tight">{code}</p>
      <p className="text-[5.5pt] leading-tight whitespace-nowrap">Pindai untuk cek keaslian</p>
    </div>
  )
}
