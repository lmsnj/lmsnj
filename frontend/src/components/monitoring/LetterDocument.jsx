import { letterBlocks, letterDate } from '../../utils/letters'
import LetterheadHeader from './LetterheadHeader'

const BODY_FONT = "font-['Arial',Helvetica,sans-serif]"

/**
 * Surat teguran resmi ber-kop (dipakai pratinjau Kepala Sekolah, halaman Surat Saya guru, dan
 * halaman cetak). `letter` = data surat dari API; kop memakai salinan saat surat terbit.
 * Surat yang belum terbit (pratinjau) memakai `letter.letterhead` dari /monitoring/letterhead/.
 * Gaya mengikuti surat dinas sekolah: kop serif abu-abu, isi Arial, Nomor/Lampiran/Perihal sejajar.
 */
export default function LetterDocument({ letter }) {
  const head = letter.letterhead ?? {}
  const city = head.city ? `${head.city}, ` : ''
  // Surat lama (sebelum ada pengaturan salam) memakai "Dengan hormat,".
  const opening = head.greeting_open
  const closing = head.greeting_close
  return (
    <article className="mx-auto w-full max-w-[210mm] bg-white p-4 text-slate-900 sm:p-8 print:max-w-none print:p-0">
      <LetterheadHeader head={head} />

      <div
        className={`${BODY_FONT} px-1 pt-4 text-[14px] leading-snug sm:px-12 sm:text-[12pt] print:px-[10mm]`}
      >
        {letter.status === 'cancelled' && (
          <p className="mb-3 rounded border-2 border-red-600 p-2 text-center text-sm font-bold text-red-700">
            SURAT INI DIBATALKAN — {letter.cancel_reason}
          </p>
        )}

        <table>
          <tbody>
            {[
              ['Nomor', letter.number],
              ['Lampiran', '-'],
              ['Perihal', <b key="perihal">{letter.subject}</b>],
            ].map(([label, value]) => (
              <tr key={label}>
                <td className="w-28 align-top">{label}</td>
                <td className="pr-1 align-top">:</td>
                <td className="align-top">{value}</td>
              </tr>
            ))}
          </tbody>
        </table>

        <div className="mt-5">
          <p>Kepada Yth. :</p>
          <p className="font-bold">Bapak/Ibu {letter.teacher_name}</p>
          {letter.teacher_nip && <p>NIP. {letter.teacher_nip}</p>}
          <p>
            di <b>Tempat</b>
          </p>
        </div>

        <div className="mt-5 space-y-4 text-justify">
          {opening ? <p className="font-bold">{opening}</p> : <p>Dengan hormat,</p>}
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
          {closing && <p className="font-bold">{closing}</p>}
        </div>

        <div className="mt-8 ml-auto w-64 text-center break-inside-avoid">
          <p>
            {city}
            {letterDate(letter.issued_on)}
          </p>
          <p>{letter.signer_title}</p>
          <div className="h-20" />
          <p className="font-bold underline">{letter.signer_name}</p>
          {letter.signer_nip && <p>NIP. {letter.signer_nip}</p>}
        </div>
      </div>
    </article>
  )
}
