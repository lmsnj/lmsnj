import { apiUrl } from '../../api/client'
import useBranding from '../../hooks/useBranding'
import { schoolInitials } from '../../utils/schools'
import { themeOf } from '../../utils/theme'

// Logo sekolah. Jika admin sudah mengunggah logo (menu "Identitas Sekolah"), logo itu yang tampil.
// Jika belum, tampil logo PLACEHOLDER buatan sendiri (perisai + buku + inisial nama sekolah).
// `src` (opsional) = pratinjau logo yang belum disimpan; `null` = pratinjau logo bawaan.
export default function SchoolLogo({ className = 'size-10', src }) {
  const { branding } = useBranding()
  const logo = src !== undefined ? src : branding.logo_url ? apiUrl(branding.logo_url) : null
  const label = `Logo ${branding.school_name}`
  if (logo) {
    return <img src={logo} alt={label} className={`object-contain ${className}`} />
  }
  return <DefaultLogo className={className} label={label} name={branding.school_name} />
}

// Logo satu sekolah tertentu (bukan sekolah aktif) dalam kotak putih, mis. di daftar sekolah.
export function SchoolLogoBox({ school, className = 'size-12' }) {
  return (
    <span
      data-theme={themeOf(school.theme_color)}
      className={`flex shrink-0 items-center justify-center rounded-xl bg-white p-1 ring-1 ring-slate-200 ${className}`}
    >
      {school.logo_url ? (
        <img
          src={apiUrl(school.logo_url)}
          alt={`Logo ${school.name}`}
          className="size-full object-contain"
        />
      ) : (
        <DefaultLogo className="size-full" label={`Logo ${school.name}`} name={school.name} />
      )}
    </span>
  )
}

export function DefaultLogo({ className = 'size-10', label = 'Logo sekolah', name }) {
  return (
    <svg viewBox="0 0 48 48" className={className} role="img" aria-label={label}>
      <path
        d="M24 3 42 9v13c0 11.5-7.6 19.6-18 23C13.6 41.6 6 33.5 6 22V9l18-6Z"
        className="fill-brand-600"
      />
      <path
        d="M24 6.2 39 11.2V22c0 9.8-6.3 16.8-15 19.9C15.3 38.8 9 31.8 9 22V11.2l15-5Z"
        fill="none"
        stroke="#fbbf24"
        strokeWidth="1.5"
      />
      {/* Buku terbuka */}
      <path
        d="M13 30c3.5-1.6 7-1.6 11 .4 4-2 7.5-2 11-.4v3c-3.5-1.4-7-1.4-11 .6-4-2-7.5-2-11-.6v-3Z"
        fill="#fff"
      />
      <text
        x="24"
        y="25"
        textAnchor="middle"
        fontFamily="inherit"
        fontSize="13"
        fontWeight="800"
        fill="#fff"
      >
        {schoolInitials(name)}
      </text>
    </svg>
  )
}
