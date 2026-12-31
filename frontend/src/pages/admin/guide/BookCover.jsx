import { BookOpen } from 'lucide-react'
import SchoolLogo from '../../../components/brand/SchoolLogo'
import useBranding from '../../../hooks/useBranding'

/** Sampul buku panduan, memakai warna, logo, dan nama sekolah aktif. Ukuran huruf mengikuti lebar sampul. */
export default function BookCover({ title, back = false }) {
  const { branding } = useBranding()
  return (
    <div className="@container relative size-full overflow-hidden bg-gradient-to-br from-brand-700 to-brand-900 text-white">
      <span
        className={`absolute inset-y-0 w-[5%] bg-black/20 ${back ? 'right-0' : 'left-0'}`}
        aria-hidden="true"
      />
      <span
        className="absolute -top-[18%] -right-[22%] aspect-square w-[70%] rounded-full bg-accent/90"
        aria-hidden="true"
      />
      <span
        className="absolute -bottom-[14%] -left-[18%] aspect-square w-[60%] rounded-full bg-white/10"
        aria-hidden="true"
      />
      {back ? (
        <div className="relative flex size-full flex-col items-center justify-center gap-[4cqw] px-[12%] text-center">
          <SchoolLogo className="size-[22cqw] rounded-[4cqw] bg-white p-[2cqw]" />
          <p className="text-[5cqw] font-bold">{branding.school_name}</p>
          <p className="text-[3.6cqw] text-white/85">
            Selesai. Buka lagi kapan saja lewat menu Panduan.
          </p>
        </div>
      ) : (
        <div className="relative flex size-full flex-col justify-between py-[9%] pr-[9%] pl-[14%]">
          <SchoolLogo className="size-[18cqw] rounded-[3.5cqw] bg-white p-[1.5cqw]" />
          <div>
            <p className="flex items-center gap-[2cqw] text-[3.6cqw] font-semibold text-white/85">
              <BookOpen className="size-[4.5cqw]" aria-hidden="true" /> Buku Panduan
            </p>
            <p className="mt-[2cqw] text-[11cqw] leading-[1.08] font-extrabold">
              {title.replace(/^Panduan /, '')}
            </p>
            <span className="mt-[5cqw] block h-[1.2cqw] w-[22cqw] rounded-full bg-accent" />
          </div>
          <p className="text-[4.2cqw] font-semibold">{branding.school_name}</p>
        </div>
      )}
    </div>
  )
}
