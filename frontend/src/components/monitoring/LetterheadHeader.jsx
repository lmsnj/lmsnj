import { apiUrl } from '../../api/client'
import { letterheadContact } from '../../utils/letters'
import { DefaultLogo } from '../brand/SchoolLogo'

/**
 * Kop surat resmi gaya surat dinas sekolah: logo di kiri, teks tengah berhuruf serif tebal
 * abu-abu (yayasan, nama lengkap sekolah, “keterangan”, wilayah), lalu satu baris alamat huruf
 * ramping di antara dua garis. `head` = isi kop (letters.letterhead_data di backend).
 * Dipakai surat teguran & cetak laporan Monitoring.
 */
export default function LetterheadHeader({ head }) {
  const contact = letterheadContact(head)
  return (
    <header className="text-neutral-500">
      <div className="flex items-center gap-3 pb-3 sm:gap-6">
        {head.logo_url ? (
          <img
            src={apiUrl(head.logo_url)}
            alt=""
            className="size-16 shrink-0 object-contain sm:size-28"
          />
        ) : (
          <DefaultLogo className="size-16 shrink-0 sm:size-28" label="" name={head.school_name} />
        )}
        <div className="flex-1 text-center font-['Times_New_Roman',Times,serif] leading-tight font-bold uppercase">
          {head.foundation && <p className="text-lg sm:text-[26px]">{head.foundation}</p>}
          <p className="text-sm sm:text-[21px]">{head.official_name || head.school_name}</p>
          {head.tagline && <p className="text-sm normal-case sm:text-[21px]">“{head.tagline}”</p>}
          {head.region && <p className="text-sm sm:text-[21px]">{head.region}</p>}
        </div>
      </div>
      {contact && (
        <p className="border-y border-neutral-500 py-1.5 text-center whitespace-pre-wrap font-['Arial_Narrow',Arial,sans-serif] text-[10px] tracking-tight sm:text-[12px]">
          {contact}
        </p>
      )}
      {!contact && <hr className="border-neutral-500" />}
    </header>
  )
}
