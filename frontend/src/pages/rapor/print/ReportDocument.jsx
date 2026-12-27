import { formatReportScore } from '../../../utils/rapor'
import VerificationMark from './VerificationMark'
import SignatureSpace from './SignatureSpace'

// Satu rapor semester satu siswa, tata letak mengikuti sheet "RAPOR SMT n" (garis tebal hitam, Arial).
// Teks tetap (judul, label tanda tangan) dari template cetak; tidak ada nama sekolah/jabatan yang ditulis di kode.

const cell = 'border-[1.5px] border-black px-1.5 py-0.5 align-top'
const head = `${cell} text-center font-bold align-middle`

function Identity({ label, value, bold }) {
  return (
    <tr>
      <td className="w-[34mm] pr-2 align-top whitespace-nowrap">{label}</td>
      <td className={`align-top ${bold ? 'font-bold' : ''}`}>: {value || '-'}</td>
    </tr>
  )
}

function Signature({ label, person, place, stamp }) {
  return (
    <div className="text-center">
      {place && <p>{place}</p>}
      <p>{label}</p>
      <SignatureSpace height="13mm" person={person} stamp={stamp} />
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

export default function ReportDocument({ data, student }) {
  const options = data.template.options
  return (
    <article
      className="leading-snug text-black"
      style={{ fontFamily: 'Arial, Helvetica, sans-serif', fontSize: `${options.font_size}pt` }}
    >
      <div className="grid grid-cols-[1.35fr_1fr] items-start gap-4">
        <table>
          <tbody>
            <Identity label="Nama Murid" value={student.full_name} bold />
            <Identity
              label="Nomor Induk / NISN"
              value={`${student.nis || '-'} / ${student.nisn || '-'}`}
            />
            <Identity label="Sekolah" value={data.school.name} />
            <Identity label="Alamat" value={data.school.address} />
          </tbody>
        </table>
        <table>
          <tbody>
            <Identity label="Kelas" value={data.class_group.name} />
            <Identity label="Fase" value={data.class_group.phase} />
            <Identity label="Semester" value={String(data.semester_number)} />
            <Identity label="Tahun Ajaran" value={data.term.academic_year} />
          </tbody>
        </table>
      </div>

      <h2 className="my-3 text-center font-bold" style={{ fontSize: '1.2em' }}>
        {options.title}
      </h2>

      <table className="w-full border-collapse">
        <thead>
          <tr>
            <th className={`${head} w-[10mm]`}>No</th>
            <th className={`${head} w-[45mm]`}>Mata Pelajaran</th>
            <th className={`${head} w-[22mm]`}>Nilai Akhir</th>
            <th className={head}>Capaian Kompetensi</th>
          </tr>
        </thead>
        <tbody>
          {student.groups.map((group) => [
            <tr key={`g${group.id}`} className="break-inside-avoid">
              <td colSpan={4} className={`${cell} font-bold`}>
                {group.name}
              </td>
            </tr>,
            ...group.subjects.map((subject, index) => (
              <tr key={`${group.id}-${subject.name}`} className="break-inside-avoid">
                <td className={`${cell} text-center`}>{index + 1}</td>
                <td className={cell}>{subject.name}</td>
                <td className={`${cell} text-center`}>{formatReportScore(subject.score)}</td>
                <td className={`${cell} text-justify`}>{subject.description || '-'}</td>
              </tr>
            )),
          ])}
        </tbody>
      </table>

      <table className="mt-3 w-full border-collapse break-inside-avoid">
        <tbody>
          <tr>
            <td className={`${cell} font-bold`}>Kokurikuler</td>
          </tr>
          <tr>
            <td className={`${cell} text-justify`}>{student.co_curricular || '-'}</td>
          </tr>
        </tbody>
      </table>

      <table className="mt-3 w-full border-collapse break-inside-avoid">
        <thead>
          <tr>
            <th className={`${head} w-[10mm]`}>No</th>
            <th className={`${head} w-[45mm]`}>Ekstrakurikuler</th>
            <th className={head}>Keterangan</th>
          </tr>
        </thead>
        <tbody>
          {(student.extras.length ? student.extras : [{ name: '-', description: '-' }]).map(
            (extra, index) => (
              <tr key={`${extra.name}-${index}`}>
                <td className={`${cell} text-center`}>{index + 1}</td>
                <td className={cell}>{extra.name}</td>
                <td className={`${cell} text-justify`}>{extra.description || '-'}</td>
              </tr>
            ),
          )}
        </tbody>
      </table>

      <div className="mt-3 grid grid-cols-[0.9fr_1.4fr] gap-4 break-inside-avoid">
        <table className="w-full self-start border-collapse">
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
        <table className="w-full border-collapse">
          <tbody>
            <tr>
              <td className={head}>Catatan Wali Kelas</td>
            </tr>
            <tr>
              <td className={`${cell} h-[14mm] text-justify`}>{student.homeroom_note || '-'}</td>
            </tr>
          </tbody>
        </table>
      </div>

      {/* Tanggapan orang tua + tanda tangan selalu satu halaman agar tanda tangan tidak tercetak sendirian. */}
      <div className="break-inside-avoid">
        <table className="mt-3 w-full border-collapse">
          <tbody>
            <tr>
              <td className={head}>{options.parent_response_label}</td>
            </tr>
            <tr>
              <td className={`${cell} h-[18mm]`} />
            </tr>
          </tbody>
        </table>

        <div className="mt-4">
          <div className="grid grid-cols-2 gap-8">
            <div className="pt-[1.3em]">
              <Signature label={options.parent_label} />
            </div>
            <Signature
              label={options.homeroom_label}
              person={data.homeroom}
              place={data.place_date}
            />
          </div>
          <div className="mt-1 grid grid-cols-4 items-end">
            {/* kolom QR selalu ada (kosong saat DRAF) agar tanda tangan Kepala Sekolah tetap di tengah */}
            <div>
              <VerificationMark verification={student.verification} />
            </div>
            <div className="col-span-2">
              <Signature
                label={options.headmaster_label}
                person={data.headmaster}
                stamp={data.stamp}
              />
            </div>
          </div>
        </div>
      </div>
    </article>
  )
}
