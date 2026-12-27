import { studentsApi } from '../../../api/rapor'
import AuthImage from '../../../components/AuthImage'
import { PAPER_SIZES } from '../../../utils/rapor'
import SignatureSpace from './SignatureSpace'

// Buku Induk & Cover Buku Induk (langkah 3d), tata letak mengikuti sheet BUKU INDUK & COVER BUKU INDUK
// (huruf Verdana). Label isian & teks tetap dikirim backend dari template cetak; tidak ada nama sekolah di kode.

const FONT = 'Verdana, Geneva, sans-serif'

// Tinggi area cetak (kertas dikurangi margin), dikurangi sedikit agar tidak tumpah ke halaman berikutnya.
function contentHeight(template) {
  const [, height] = PAPER_SIZES[template.paper_size] ?? PAPER_SIZES.A4
  return height - template.margins.top - template.margins.bottom - 4
}

function Lines({ text }) {
  return (text || '').split('\n').map((line, index) => <p key={index}>{line}</p>)
}

function Row({ row }) {
  const label = row.number === '' && !row.sub
  return (
    <tr className="break-inside-avoid">
      {label ? (
        <td colSpan={2} className="py-[0.3mm] align-top">
          {row.label}
        </td>
      ) : (
        <>
          <td className="w-[8mm] py-[0.3mm] align-top">{row.number}</td>
          <td className="py-[0.3mm] align-top">{row.label}</td>
        </>
      )}
      <td className="w-[7mm] py-[0.3mm] text-center align-top">{row.value !== null && ':'}</td>
      <td className="py-[0.3mm] align-top">{row.value}</td>
    </tr>
  )
}

function PhotoBox({ data, student }) {
  return (
    <div className="flex h-[40mm] w-[30mm] shrink-0 items-center justify-center overflow-hidden border border-black">
      {student.has_photo ? (
        <AuthImage
          url={studentsApi.photoUrl(student.id, student.photo_version)}
          alt={`Pas foto ${student.full_name}`}
          className="size-full rounded-none object-cover"
        />
      ) : (
        <span className="text-center text-[0.8em] text-slate-500">{data.texts.photo_label}</span>
      )}
    </div>
  )
}

export function BukuIndukDocument({ data, student }) {
  const texts = data.texts
  return (
    <article
      className="leading-snug text-black"
      style={{ fontFamily: FONT, fontSize: `${data.template.options.font_size}pt` }}
    >
      <h2 className="mb-4 text-center font-bold underline" style={{ fontSize: '1.27em' }}>
        {texts.title}
      </h2>
      <div className="mb-3 flex flex-wrap justify-between gap-x-4 font-bold whitespace-nowrap">
        <span>No. Induk : {student.nis}</span>
        <span>NISN : {student.nisn}</span>
        <span>Tgl. Masuk : {student.accepted_date}</span>
      </div>
      {student.sections.map((section) => (
        <section key={section.title} className="mb-1.5">
          <h3 className="mb-1 font-bold">{section.title}</h3>
          <table className="ml-[6mm] w-[calc(100%-6mm)] border-collapse">
            <colgroup>
              <col className="w-[8mm]" />
              <col className="w-[52mm]" />
              <col className="w-[7mm]" />
              <col />
            </colgroup>
            <tbody>
              {section.rows.map((row, index) => (
                <Row key={index} row={row} />
              ))}
            </tbody>
          </table>
        </section>
      ))}
      <div className="mt-4 flex break-inside-avoid items-end justify-between gap-6 pl-[14mm]">
        <PhotoBox data={data} student={student} />
        <div className="w-fit min-w-[75mm]">
          {student.place_date && <p>{student.place_date}</p>}
          <p>{texts.headmaster_label}</p>
          <SignatureSpace height="18mm" person={student.headmaster} stamp={data.stamp} />
          {student.headmaster?.name ? (
            <>
              <p className="font-bold whitespace-nowrap">{student.headmaster.name}</p>
              {student.headmaster.id_text && <p>{student.headmaster.id_text}</p>}
            </>
          ) : (
            <p>______________________</p>
          )}
        </div>
      </div>
    </article>
  )
}

export function CoverDocument({ data }) {
  const texts = data.texts
  return (
    <article
      className="flex flex-col items-center justify-between text-center font-bold text-black"
      style={{
        fontFamily: FONT,
        fontSize: `${data.template.options.font_size}pt`,
        height: `${contentHeight(data.template)}mm`,
      }}
    >
      <div className="space-y-6 pt-[10mm]">
        {data.school.has_logo && (
          <AuthImage
            url="/rapor/profile/logo/"
            alt="Logo sekolah"
            className="mx-auto max-h-[45mm] max-w-[60mm] rounded-none object-contain"
          />
        )}
        <div className="space-y-1">
          <p style={{ fontSize: '1.5em' }}>{texts.title}</p>
          <div style={{ fontSize: '1.17em' }}>
            <Lines text={texts.subtitle} />
          </div>
        </div>
      </div>
      <div className="w-full space-y-8">
        <div>
          <p>{texts.school_label}</p>
          <p className="mx-auto mt-1 w-[120mm] border border-black px-3 py-2">{data.school.name}</p>
        </div>
        <div>
          <p>{texts.class_label}</p>
          <p className="mx-auto mt-1 w-[120mm] border border-black px-3 py-2">
            {data.class_group.name}
          </p>
        </div>
      </div>
      <div className="pb-[10mm]">
        <Lines text={texts.ministry} />
      </div>
    </article>
  )
}
