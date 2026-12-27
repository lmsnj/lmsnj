import { formatReportScore } from '../../../utils/rapor'
import VerificationMark from './VerificationMark'
import SignatureSpace from './SignatureSpace'

// Satu Rapor PKL satu siswa, tata letak mengikuti sheet "RAPOR PKL" (garis tebal hitam, Arial).
// Teks tetap (judul, label tanda tangan) dari template cetak `rapor_pkl`.

const cell = 'border-[1.5px] border-black px-1.5 py-0.5 align-top'
const head = `${cell} text-center font-bold align-middle`

function Identity({ label, value, bold }) {
  return (
    <tr>
      <td className="w-[45mm] pr-2 align-top whitespace-nowrap">{label}</td>
      <td className={`align-top ${bold ? 'font-bold' : ''}`}>: {value || '-'}</td>
    </tr>
  )
}

function Signature({ label, person, place, stamp }) {
  return (
    <div className="text-center">
      <p className="min-h-[1.3em]">{place}</p>
      <p>{label}</p>
      <SignatureSpace height="18mm" person={person} stamp={stamp} />
      {person?.name ? (
        <>
          <p className="font-bold whitespace-nowrap">{person.name}</p>
          {person.id_text && <p>{person.id_text}</p>}
        </>
      ) : (
        <p>______________________</p>
      )}
    </div>
  )
}

export default function PklDocument({ data, student }) {
  const options = data.template.options
  const dates = student.starts_on
    ? `${student.starts_on}${student.ends_on ? `   Selesai : ${student.ends_on}` : ''}`
    : ''
  return (
    <article
      className="leading-snug text-black"
      style={{ fontFamily: 'Arial, Helvetica, sans-serif', fontSize: `${options.font_size}pt` }}
    >
      <header className="mb-4 text-center font-bold">
        <h2 style={{ fontSize: '1.2em' }}>{options.title}</h2>
        <p>{data.school.name}</p>
        <p>Tahun Ajaran {data.term.academic_year}</p>
      </header>

      <table className="mb-4">
        <tbody>
          <Identity label="Nama Murid" value={student.full_name} bold />
          <Identity label="NISN" value={student.nisn} />
          <Identity label="Kelas" value={data.class_group.name} />
          <Identity label="Program Keahlian" value={data.program.name} />
          <Identity label="Konsentrasi Keahlian" value={data.program.concentration} />
          <Identity label="Tempat PKL" value={student.place} />
          <Identity label="Tanggal PKL" value={dates} />
          <Identity label="Nama Instruktur" value={student.instructor} />
          <Identity label="Nama Pembimbing" value={student.mentor?.name} />
        </tbody>
      </table>

      <table className="w-full border-collapse">
        <thead>
          <tr>
            <th className={`${head} w-[10mm]`}>No</th>
            <th className={`${head} w-[60mm]`}>Tujuan Pembelajaran</th>
            <th className={`${head} w-[16mm]`}>Skor</th>
            <th className={head}>Deskripsi</th>
          </tr>
        </thead>
        <tbody>
          {student.objectives.map((objective, index) => (
            <tr key={index} className="break-inside-avoid">
              <td className={`${cell} text-center`}>{index + 1}</td>
              <td className={cell}>{objective.statement}</td>
              <td className={`${cell} text-center`}>{formatReportScore(objective.score)}</td>
              <td className={`${cell} text-justify`}>{objective.description || '-'}</td>
            </tr>
          ))}
          {!student.objectives.length && (
            <tr>
              <td colSpan={4} className={`${cell} text-center`}>
                Tujuan pembelajaran PKL belum diatur.
              </td>
            </tr>
          )}
        </tbody>
      </table>

      <table className="mt-3 w-full border-collapse break-inside-avoid">
        <tbody>
          <tr>
            <td className={`${cell} font-bold`}>Catatan</td>
          </tr>
          <tr>
            <td className={`${cell} h-[14mm] text-justify`}>{student.note || '-'}</td>
          </tr>
        </tbody>
      </table>

      <div className="mt-3 break-inside-avoid">
        <table className="w-[80mm] border-collapse">
          <tbody>
            <tr>
              <td colSpan={2} className={head}>
                Ketidakhadiran
              </td>
            </tr>
            {[
              ['Sakit', student.sick],
              ['Izin', student.permit],
              ['Tanpa Keterangan', student.absent],
            ].map(([label, days]) => (
              <tr key={label}>
                <td className={cell}>{label}</td>
                <td className={`${cell} whitespace-nowrap`}>: {days} Hari</td>
              </tr>
            ))}
          </tbody>
        </table>

        <div className="mt-6 grid grid-cols-[auto_1fr_1fr] items-end gap-6">
          {/* kolom QR selalu ada (kosong saat DRAF) agar letak tanda tangan tetap */}
          <div>
            <VerificationMark verification={student.verification} />
          </div>
          <Signature label={options.mentor_label} person={student.mentor} />
          <Signature
            label={options.headmaster_label}
            person={data.headmaster}
            place={data.place_date}
            stamp={data.stamp}
          />
        </div>
      </div>
    </article>
  )
}
