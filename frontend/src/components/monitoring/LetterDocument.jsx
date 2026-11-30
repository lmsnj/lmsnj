import { apiUrl } from '../../api/client'
import { letterBlocks, letterDate, letterheadLines } from '../../utils/letters'
import { DefaultLogo } from '../brand/SchoolLogo'

/**
 * Surat teguran resmi ber-kop (dipakai pratinjau Kepala Sekolah, halaman Surat Saya guru, dan
 * halaman cetak). `letter` = data surat dari API; kop memakai salinan saat surat terbit.
 * Surat yang belum terbit (pratinjau) memakai `letter.letterhead` dari /monitoring/letterhead/.
 */
export default function LetterDocument({ letter }) {
  const head = letter.letterhead ?? {}
  const city = head.city ? `${head.city}, ` : ''
  return (
    <article className="mx-auto w-full max-w-[190mm] bg-white p-4 font-serif sm:p-8 text-[13px] leading-relaxed text-slate-900 print:max-w-none print:p-0">
      <header className="flex items-center gap-4 border-b-[3px] border-double border-slate-900 pb-3">
        {head.logo_url ? (
          <img
            src={apiUrl(head.logo_url)}
            alt=""
            className="size-14 shrink-0 object-contain sm:size-20"
          />
        ) : (
          <DefaultLogo className="size-14 shrink-0 sm:size-20" label="" />
        )}
        <div className="flex-1 text-center">
          {head.foundation && <p className="text-sm font-semibold uppercase">{head.foundation}</p>}
          <p className="text-lg font-bold uppercase sm:text-xl">{head.school_name}</p>
          {head.slogan && <p className="text-xs italic">{head.slogan}</p>}
          {letterheadLines(head).map((line) => (
            <p key={line} className="text-xs">
              {line}
            </p>
          ))}
        </div>
        <span className="hidden size-20 shrink-0 sm:block" aria-hidden="true" />
      </header>

      {letter.status === 'cancelled' && (
        <p className="mt-3 rounded border-2 border-red-600 p-2 text-center font-sans text-sm font-bold text-red-700">
          SURAT INI DIBATALKAN — {letter.cancel_reason}
        </p>
      )}

      <div className="mt-5 text-center">
        <p className="text-base font-bold uppercase underline">Surat {letter.level_label}</p>
        <p>Nomor: {letter.number}</p>
      </div>

      <table className="mt-5">
        <tbody>
          <tr>
            <td className="pr-3 align-top">Perihal</td>
            <td className="pr-2 align-top">:</td>
            <td className="font-semibold">{letter.subject}</td>
          </tr>
        </tbody>
      </table>

      <div className="mt-4">
        <p>Kepada Yth.</p>
        <p className="font-semibold">Bapak/Ibu {letter.teacher_name}</p>
        {letter.teacher_nip && <p>NIP. {letter.teacher_nip}</p>}
        <p>di tempat</p>
      </div>

      <div className="mt-4 space-y-3 text-justify">
        <p>Dengan hormat,</p>
        {letterBlocks(letter.body).map((block, index) =>
          block.type === 'list' ? (
            <ol key={index} className="list-decimal space-y-1 pl-6">
              {block.items.map((item) => (
                <li key={item}>{item}</li>
              ))}
            </ol>
          ) : (
            <p key={index}>{block.text}</p>
          ),
        )}
      </div>

      <div className="mt-8 ml-auto w-64 text-center break-inside-avoid">
        <p>
          {city}
          {letterDate(letter.issued_on)}
        </p>
        <p>{letter.signer_title}</p>
        <div className="h-20" />
        <p className="font-semibold underline">{letter.signer_name}</p>
        {letter.signer_nip && <p>NIP. {letter.signer_nip}</p>}
      </div>
    </article>
  )
}
