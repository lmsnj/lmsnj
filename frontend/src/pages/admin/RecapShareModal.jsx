import { Check, Copy, FileDown, Send } from 'lucide-react'
import { useState } from 'react'
import Alert from '../../components/Alert'
import Button from '../../components/Button'
import Modal from '../../components/Modal'
import { whatsAppUrl } from '../../utils/examRecap'

// Tautan wa.me yang terlalu panjang bisa terpotong / ditolak WhatsApp; di atas batas ini sarankan Salin.
const WA_URL_LIMIT = 6000

/**
 * Bagikan rekap ke grup WhatsApp sekolah: teks siap kirim (bisa diubah dulu), tombol Salin,
 * Kirim lewat WhatsApp (pilih grup di WhatsApp), dan Unduh PDF (halaman cetak ber-kop, jika `printUrl` diisi).
 */
export default function RecapShareModal({ title, text: initialText, printUrl, onClose }) {
  const [text, setText] = useState(initialText)
  const [copied, setCopied] = useState(false)
  const url = whatsAppUrl(text)
  const tooLong = url.length > WA_URL_LIMIT

  const copy = async () => {
    try {
      await navigator.clipboard.writeText(text)
      setCopied(true)
      setTimeout(() => setCopied(false), 2000)
    } catch {
      setCopied(false) // browser menolak clipboard; teks tetap bisa disalin manual dari kotak
    }
  }

  return (
    <Modal
      open
      size="lg"
      title={title}
      onClose={onClose}
      footer={
        <>
          {printUrl && (
            <Button variant="secondary" onClick={() => window.open(printUrl, '_blank')}>
              <FileDown className="size-4" aria-hidden="true" />
              Unduh PDF
            </Button>
          )}
          <Button variant="secondary" onClick={copy}>
            {copied ? (
              <Check className="size-4 text-brand-600" aria-hidden="true" />
            ) : (
              <Copy className="size-4" aria-hidden="true" />
            )}
            {copied ? 'Tersalin' : 'Salin Teks'}
          </Button>
          <Button onClick={() => window.open(url, '_blank', 'noopener')} disabled={tooLong}>
            <Send className="size-4" aria-hidden="true" />
            Kirim ke WhatsApp
          </Button>
        </>
      }
    >
      <p className="mb-2 text-sm text-slate-600">
        <strong>Kirim ke WhatsApp</strong> membuka WhatsApp, lalu pilih grup sekolah.{' '}
        {printUrl && (
          <>
            <strong>Unduh PDF</strong> membuka lembar rekap ber-kop sekolah; pilih &ldquo;Simpan
            sebagai PDF&rdquo; lalu kirim file-nya ke grup.{' '}
          </>
        )}
        Teks di bawah boleh diubah dulu.
      </p>
      {tooLong && (
        <Alert type="warning" className="mb-2">
          Teks terlalu panjang untuk dikirim langsung. Tekan Salin Teks lalu tempel di grup, atau
          persempit penyaring (mis. per tingkat).
        </Alert>
      )}
      <textarea
        value={text}
        onChange={(event) => setText(event.target.value)}
        rows={16}
        aria-label="Teks rekap untuk WhatsApp"
        className="w-full rounded-lg border-0 font-mono text-base ring-1 ring-slate-300 focus:ring-2 focus:ring-brand-500 sm:text-sm"
      />
    </Modal>
  )
}
