import { useEffect, useRef, useState } from 'react'
import { PAPER_SIZES } from '../../../utils/rapor'

const PX_PER_MM = 96 / 25.4

// Lembar dokumen cetak ditampilkan di layar seperti kertas, diperkecil otomatis selebar tempatnya (RPT-B10).
export default function PaperView({ template, label, children }) {
  const box = useRef(null)
  const [scale, setScale] = useState(1)
  const [width, height] = PAPER_SIZES[template.paper_size] ?? PAPER_SIZES.A4
  const { top, right, bottom, left } = template.margins
  useEffect(() => {
    const observer = new ResizeObserver(([entry]) =>
      setScale(Math.min(1, entry.contentRect.width / (width * PX_PER_MM))),
    )
    observer.observe(box.current)
    return () => observer.disconnect()
  }, [width])
  return (
    <div ref={box} role="group" aria-label={label} className="overflow-hidden">
      <div
        className="mx-auto bg-white shadow-lg ring-1 ring-slate-300"
        style={{
          zoom: scale,
          width: `${width}mm`,
          minHeight: `${height}mm`,
          padding: `${top}mm ${right}mm ${bottom}mm ${left}mm`,
        }}
      >
        {children}
      </div>
    </div>
  )
}
