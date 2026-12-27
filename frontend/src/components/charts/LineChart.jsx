import { useEffect, useRef, useState } from 'react'
import { formatScore, gridTicks, linePath, scoreDomain } from '../../utils/trend'

// Grafik garis nilai per waktu (mis. semester 1-6) tanpa pustaka. Maks. 2 seri: seri pertama hijau brand, kedua ungu
// (pasangan warna lolos uji buta warna). Garis 2px, titik 8px bercincin putih, kisi-kisi samar, nama seri ditulis di
// ujung garis (bukan warna saja), bacaan muncul saat titik/kolom disorot dengan tetikus atau Tab.
// - `labels`: teks sumbu x; `series`: [{ key, label, values: [angka | null] }]; `describe(index)`: teks tambahan
const TONES = [
  { line: 'stroke-brand-600', dot: 'fill-brand-600', swatch: 'bg-brand-600' },
  { line: 'stroke-violet-600', dot: 'fill-violet-600', swatch: 'bg-violet-600' },
]
const HEIGHT = 240
const PAD = { top: 16, right: 104, bottom: 28, left: 36 }

// Lebar asli tempat grafik (px), agar ukuran huruf sama di HP maupun layar lebar (viewBox = lebar sebenarnya).
function useWidth(ref) {
  const [width, setWidth] = useState(640)
  useEffect(() => {
    const element = ref.current
    if (!element || typeof ResizeObserver === 'undefined') return undefined
    const observer = new ResizeObserver(([entry]) =>
      setWidth(Math.max(280, entry.contentRect.width)),
    )
    observer.observe(element)
    return () => observer.disconnect()
  }, [ref])
  return width
}

export default function LineChart({ labels, series, describe, label }) {
  const [active, setActive] = useState(null)
  const box = useRef(null)
  const WIDTH = useWidth(box)
  const domain = scoreDomain(series.flatMap((s) => s.values))
  const plotW = WIDTH - PAD.left - PAD.right
  const plotH = HEIGHT - PAD.top - PAD.bottom
  const step = labels.length > 1 ? plotW / (labels.length - 1) : 0
  const x = (i) => PAD.left + (labels.length > 1 ? i * step : plotW / 2)
  const y = (v) => PAD.top + plotH - ((v - domain[0]) / (domain[1] - domain[0])) * plotH
  const hitW = labels.length > 1 ? step : plotW

  // Nama seri di ujung garis; digeser bila dua label terlalu dekat agar tidak bertumpuk.
  const ends = series.map((s, index) => {
    const last = s.values.findLastIndex((v) => v !== null && v !== undefined)
    return last < 0 ? null : { index, x: x(last), y: y(s.values[last]) }
  })
  if (ends[0] && ends[1] && Math.abs(ends[0].y - ends[1].y) < 14) {
    const up = ends[0].y <= ends[1].y ? 0 : 1
    ends[up].y -= 7
    ends[1 - up].y += 7
  }

  return (
    <div className="space-y-2">
      {series.length > 1 && (
        <ul className="flex flex-wrap gap-4 text-sm text-slate-600">
          {series.map((s, index) => (
            <li key={s.key} className="flex items-center gap-1.5">
              <span className={`h-0.5 w-4 rounded ${TONES[index].swatch}`} aria-hidden="true" />
              {s.label}
            </li>
          ))}
        </ul>
      )}
      <div ref={box} className="relative">
        <svg
          viewBox={`0 0 ${WIDTH} ${HEIGHT}`}
          width="100%"
          height={HEIGHT}
          role="img"
          aria-label={label}
        >
          {gridTicks(domain).map((tick) => (
            <g key={tick}>
              <line
                x1={PAD.left}
                x2={WIDTH - PAD.right}
                y1={y(tick)}
                y2={y(tick)}
                className="stroke-slate-200"
                strokeWidth="1"
              />
              <text
                x={PAD.left - 8}
                y={y(tick)}
                textAnchor="end"
                dominantBaseline="middle"
                className="fill-slate-500 text-[12px]"
              >
                {tick}
              </text>
            </g>
          ))}
          {labels.map((text, i) => (
            <text
              key={i}
              x={x(i)}
              y={HEIGHT - 8}
              textAnchor="middle"
              className={`text-[12px] ${active === i ? 'fill-slate-900 font-semibold' : 'fill-slate-500'}`}
            >
              {text}
            </text>
          ))}
          {active !== null && (
            <line
              x1={x(active)}
              x2={x(active)}
              y1={PAD.top}
              y2={PAD.top + plotH}
              className="stroke-slate-300"
              strokeWidth="1"
            />
          )}
          {series.map((s, index) => (
            <g key={s.key}>
              <path
                d={linePath(
                  s.values.map((v, i) => (v === null || v === undefined ? null : [x(i), y(v)])),
                )}
                className={TONES[index].line}
                fill="none"
                strokeWidth="2"
                strokeLinejoin="round"
                strokeLinecap="round"
              />
              {s.values.map((v, i) =>
                v === null || v === undefined ? null : (
                  <circle
                    key={i}
                    cx={x(i)}
                    cy={y(v)}
                    r={active === i ? 5.5 : 4}
                    className={`${TONES[index].dot} stroke-white`}
                    strokeWidth="2"
                  />
                ),
              )}
            </g>
          ))}
          {ends.map(
            (end) =>
              end && (
                <text
                  key={end.index}
                  x={end.x + 10}
                  y={end.y}
                  dominantBaseline="middle"
                  className="fill-slate-700 text-[12px] font-medium"
                >
                  {series[end.index].label.length > 14
                    ? `${series[end.index].label.slice(0, 13)}…`
                    : series[end.index].label}
                </text>
              ),
          )}
          {labels.map((text, i) => (
            <rect
              key={i}
              x={x(i) - hitW / 2}
              y={PAD.top}
              width={hitW}
              height={plotH}
              fill="transparent"
              tabIndex={0}
              aria-label={`${text}: ${series.map((s) => `${s.label} ${formatScore(s.values[i])}`).join(', ')}`}
              onMouseEnter={() => setActive(i)}
              onMouseLeave={() => setActive(null)}
              onFocus={() => setActive(i)}
              onBlur={() => setActive(null)}
              className="cursor-crosshair outline-none"
            />
          ))}
        </svg>
        {active !== null && (
          <div
            className="pointer-events-none absolute top-2 z-10 min-w-36 -translate-x-1/2 rounded-lg bg-white px-3 py-2 text-xs shadow-md ring-1 ring-slate-200"
            style={{ left: `${Math.min(80, Math.max(20, (x(active) / WIDTH) * 100))}%` }}
          >
            <p className="font-semibold text-slate-900">{labels[active]}</p>
            {describe && <p className="text-slate-500">{describe(active)}</p>}
            {series.map((s, index) => (
              <p
                key={s.key}
                className="mt-0.5 flex items-center justify-between gap-3 text-slate-700"
              >
                <span className="flex items-center gap-1.5">
                  <span
                    className={`size-2 rounded-full ${TONES[index].swatch}`}
                    aria-hidden="true"
                  />
                  {s.label}
                </span>
                <span className="font-semibold tabular-nums">{formatScore(s.values[active])}</span>
              </p>
            ))}
          </div>
        )}
      </div>
    </div>
  )
}
