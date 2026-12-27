import { completenessTone } from '../../../utils/studentProfile'

const TONES = { brand: 'stroke-brand-600', amber: 'stroke-amber-500', red: 'stroke-red-500' }

// Cincin kelengkapan biodata. Angkanya selalu ditulis, jadi tidak bergantung warna.
export default function CompletenessRing({ percent, size = 36 }) {
  const radius = 15
  const length = 2 * Math.PI * radius
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 36 36"
      role="img"
      aria-label={`Biodata ${percent}% lengkap`}
      className="shrink-0"
    >
      <circle cx="18" cy="18" r={radius} fill="none" strokeWidth="3" className="stroke-slate-200" />
      <circle
        cx="18"
        cy="18"
        r={radius}
        fill="none"
        strokeWidth="3"
        strokeLinecap="round"
        strokeDasharray={`${(length * percent) / 100} ${length}`}
        transform="rotate(-90 18 18)"
        className={`${TONES[completenessTone(percent)]} motion-safe:transition-all motion-safe:duration-500`}
      />
      <text
        x="18"
        y="18.5"
        textAnchor="middle"
        dominantBaseline="middle"
        className="fill-slate-700 text-[10px] font-semibold"
      >
        {percent}
      </text>
    </svg>
  )
}
