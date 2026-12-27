import { numberGroups, semesterPairs } from '../../../utils/rapor'
import LetterheadHeader from '../../../components/monitoring/LetterheadHeader'
import VerificationMark from './VerificationMark'
import SignatureSpace from './SignatureSpace'

// Dokumen kelulusan satu siswa, tata letak mengikuti sheet TRANSKRIP RAPOR, TRANSKRIP NILAI, dan SKL file rapor lama
// (Verdana, garis tipis hitam). Teks tetap (judul, narasi) dari Template Cetak; nilai dari server
// (`graduation_print.py`): nilai akhir 2 desimal berkoma, Rata Rata Transkrip Rapor dibulatkan.

const cell = 'border border-black px-1.5 py-0.5 align-middle'
const head = `${cell} text-center font-bold`

function Page({ data, children }) {
  const options = data.template.options
  return (
    <article
      className="leading-snug text-black"
      style={{
        fontFamily: 'Verdana, Geneva, sans-serif',
        fontSize: `${options.font_size}pt`,
      }}
    >
      {/* kop: dicetak dari Kop Surat, atau ruang kosong untuk kertas yang sudah berkop */}
      {options.letterhead_mode === 'print' && data.letterhead && (
        // diperkecil agar tinggi kop ±4,5 cm seperti kop surat cetak (komponen aslinya untuk surat satu halaman)
        <div className="mb-4" style={{ zoom: 0.75 }}>
          <LetterheadHeader head={data.letterhead} />
        </div>
      )}
      {options.letterhead_mode === 'paper' && (
        <div aria-hidden="true" style={{ height: `${options.letterhead_space ?? 40}mm` }} />
      )}
      {children}
    </article>
  )
}

function Signature({ student, label, stamp }) {
  return (
    <div className="mt-4 flex items-end justify-between gap-4 break-inside-avoid">
      <VerificationMark verification={student.verification} />
      <SignatureBlock student={student} label={label} stamp={stamp} />
    </div>
  )
}

function SignatureBlock({ student, label, stamp }) {
  const person = student.headmaster
  return (
    <div className="ml-auto w-fit min-w-[75mm]">
      <p className="min-h-[1.3em]">{student.place_date}</p>
      <p>{label}</p>
      <SignatureSpace height="20mm" person={person} stamp={stamp} />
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

function Row({ label, value, bold }) {
  return (
    <tr>
      <td className="w-[60mm] pr-2 align-top">{label}</td>
      <td className={`align-top ${bold ? 'font-bold' : ''}`}>: {value || '-'}</td>
    </tr>
  )
}

/** Tabel nilai akhir per kelompok mapel (Transkrip Nilai & SKL): NO, MATA PELAJARAN, NILAI, Rata-Rata. */
// Baris rapat (leading-tight, tanpa padding atas-bawah) agar SKL/Transkrip Nilai ±20 mapel + kop muat 1 halaman.
function FinalScores({ data, student }) {
  return (
    <table className="w-full border-collapse leading-tight [&_td]:py-0 [&_th]:py-0">
      <thead>
        <tr>
          <th className={`${head} w-[12mm]`}>NO</th>
          <th className={head}>MATA PELAJARAN</th>
          <th className={`${head} w-[30mm]`}>NILAI</th>
        </tr>
      </thead>
      <tbody>
        {numberGroups(data.groups).map((group) => [
          <tr key={`g${group.id}`}>
            <td colSpan={3} className={`${cell} font-bold`}>
              {group.name}
            </td>
          </tr>,
          ...group.subjects.map((subject) => {
            return (
              <tr key={subject.id} className="break-inside-avoid">
                <td className={`${cell} text-center`}>{subject.number}</td>
                <td className={cell}>{subject.name}</td>
                <td className={`${cell} text-center`}>
                  {student.scores[subject.id]?.final_text || ''}
                </td>
              </tr>
            )
          }),
        ])}
        <tr>
          <td colSpan={2} className={`${cell} text-center font-bold`}>
            Rata-Rata
          </td>
          <td className={`${cell} text-center font-bold`}>{student.average_text}</td>
        </tr>
      </tbody>
    </table>
  )
}

export function TranscriptReportDocument({ data, student }) {
  const options = data.template.options
  const pairs = semesterPairs(data.semesters)
  return (
    <Page data={data}>
      <header className="mb-4 text-center font-bold" style={{ fontSize: '1.25em' }}>
        <h2>{student.texts.title}</h2>
        <p>Tahun Pelajaran {data.class_group.academic_year}</p>
      </header>
      <div className="mb-3 grid grid-cols-[3fr_2fr] gap-4">
        <table>
          <tbody>
            <tr>
              <td className="w-[35mm] align-top">Nama Murid</td>
              <td className="align-top font-bold">: {student.full_name}</td>
            </tr>
            <tr>
              <td className="align-top">NISN</td>
              <td className="align-top">: {student.nisn || '-'}</td>
            </tr>
            <tr>
              <td className="align-top">Nama Sekolah</td>
              <td className="align-top">: {data.school.name}</td>
            </tr>
            <tr>
              <td className="align-top">Alamat</td>
              <td className="align-top">: {data.school.address || '-'}</td>
            </tr>
          </tbody>
        </table>
        <table className="self-start">
          <tbody>
            <tr>
              <td className="w-[38mm]">Kelas</td>
              <td>: {data.class_group.name}</td>
            </tr>
            <tr>
              <td>Tahun Pelajaran</td>
              <td>: {data.class_group.academic_year}</td>
            </tr>
          </tbody>
        </table>
      </div>
      <table className="w-full border-collapse">
        <thead>
          <tr>
            <th rowSpan={2} className={`${head} w-[10mm]`}>
              NO
            </th>
            <th rowSpan={2} className={head}>
              MATA PELAJARAN
            </th>
            {pairs.map((pair, index) => (
              <th key={pair[0]} colSpan={pair.length} className={head}>
                {student.years[index]}
              </th>
            ))}
            <th rowSpan={2} className={`${head} w-[18mm]`}>
              Rata Rata
            </th>
          </tr>
          <tr>
            {pairs.flat().map((n) => (
              <th key={n} className={`${head} w-[14mm] whitespace-nowrap`}>
                Smt. {n}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {numberGroups(data.groups).map((group) => [
            <tr key={`g${group.id}`}>
              <td colSpan={data.semesters + 3} className={`${cell} font-bold`}>
                {group.name}
              </td>
            </tr>,
            ...group.subjects.map((subject) => {
              const item = student.scores[subject.id]
              return (
                <tr key={subject.id} className="break-inside-avoid">
                  <td className={`${cell} text-center`}>{subject.number}</td>
                  <td className={cell}>{subject.name}</td>
                  {pairs.flat().map((n) => (
                    <td key={n} className={`${cell} text-center`}>
                      {item?.semesters[String(n)] ?? ''}
                    </td>
                  ))}
                  <td className={`${cell} text-center`}>{item?.final_round ?? ''}</td>
                </tr>
              )
            }),
          ])}
        </tbody>
      </table>
      <Signature student={student} label={options.headmaster_label} stamp={data.stamp} />
    </Page>
  )
}

export function TranscriptGradesDocument({ data, student }) {
  const options = data.template.options
  return (
    <Page data={data}>
      <header className="mb-5 text-center">
        <h2 className="font-bold" style={{ fontSize: '1.25em' }}>
          {student.texts.title}
        </h2>
        <p>Nomor : {student.number}</p>
      </header>
      <table className="mb-4">
        <tbody>
          <Row label="Satuan Pendidikan" value={data.school.name} />
          <Row label="Nomor Pokok Sekolah Nasional" value={data.school.npsn} />
          <Row label="Nama Lengkap" value={student.full_name} bold />
          <Row label="Tempat, Tanggal Lahir" value={student.birth} />
          <Row label="Nomor Induk Siswa Nasional" value={student.nisn} />
          <Row label="Nomor Ijazah" value={student.certificate_number} />
          <Row label="Tanggal Kelulusan" value={student.graduation_date} />
        </tbody>
      </table>
      <FinalScores data={data} student={student} />
      <Signature student={student} label={options.headmaster_label} stamp={data.stamp} />
    </Page>
  )
}

export function SklDocument({ data, student }) {
  const options = data.template.options
  const passed = student.status === 'lulus'
  const failed = student.status === 'tidak_lulus'
  return (
    <Page data={data}>
      <header className="mb-5 text-center">
        <h2 className="font-bold underline" style={{ fontSize: '1.25em' }}>
          {student.texts.title}
        </h2>
        <p>Nomor : {student.number}</p>
      </header>
      <p className="mb-3 text-justify">{student.texts.opening}</p>
      <table className="mb-3 ml-[10mm]">
        <tbody>
          <Row label="Nama" value={student.full_name} bold />
          <Row label="Tempat, Tanggal Lahir" value={student.birth} />
          <Row label="Nomor Induk Siswa Nasional" value={student.nisn} />
          <Row label="Kelas" value={data.class_group.label} />
        </tbody>
      </table>
      <p className="mb-3 text-justify">{student.texts.criteria}</p>
      {/* status yang tidak berlaku dicoret otomatis */}
      <p className="mb-4 text-center font-bold" style={{ fontSize: '1.3em' }}>
        <span className={failed ? 'line-through' : ''}>LULUS</span> /{' '}
        <span className={passed ? 'line-through' : ''}>TIDAK LULUS</span>
      </p>
      <p className="mb-2">dengan nilai sebagai berikut:</p>
      <FinalScores data={data} student={student} />
      {student.texts.closing && <p className="mt-3 text-justify">{student.texts.closing}</p>}
      <Signature student={student} label={options.headmaster_label} stamp={data.stamp} />
    </Page>
  )
}

// "Naik / Tidak Naik" atau "Lulus / Tidak Lulus": yang tidak berlaku dicoret, belum diputuskan = keduanya tampil.
function Decision({ item }) {
  const [yes, no] = item.kind === 'lulus' ? ['Lulus', 'Tidak Lulus'] : ['Naik', 'Tidak Naik']
  return (
    <>
      <span className={item.status === 'no' ? 'line-through' : ''}>{yes}</span> /{' '}
      <span className={item.status === 'yes' ? 'line-through' : ''}>{no}</span>
    </>
  )
}

// Lebar kolom bersama tiga tabel Hasil Belajar agar garisnya sejajar: NO, nama, lalu satu kolom per semester.
function Columns({ semesters }) {
  return (
    <colgroup>
      <col className="w-[10mm]" />
      <col />
      {semesters.map((n) => (
        <col key={n} className="w-[17mm]" />
      ))}
    </colgroup>
  )
}

// Hasil Belajar Siswa (sheet HASIL BELAJAR file lama): nilai rapor per semester, ekstrakurikuler, ketidakhadiran,
// dan keputusan kenaikan / kelulusan tiap tahun ajaran.
export function HasilBelajarDocument({ data, student }) {
  const options = data.template.options
  const pairs = semesterPairs(data.semesters)
  const semesters = pairs.flat()
  const span = semesters.length + 2
  const label = (n) => (n % 2 ? 'Ganjil' : 'Genap')
  const absence = ['Sakit', 'Izin', 'Tanpa Keterangan']
  return (
    <Page data={data}>
      <header className="mb-4 text-center font-bold" style={{ fontSize: '1.25em' }}>
        <h2>{student.texts.title}</h2>
      </header>
      <table className="w-full table-fixed border-collapse">
        <Columns semesters={semesters} />
        <thead>
          <tr>
            <th colSpan={2} rowSpan={3} className={`${cell} text-left align-top font-normal`}>
              <p>NAMA : {student.full_name}</p>
              <p>NISN : {student.nisn || '-'}</p>
              <p>NOMOR INDUK : {student.nis || '-'}</p>
            </th>
            {pairs.map((pair, index) => (
              <th key={pair[0]} colSpan={pair.length} className={head}>
                {student.years[index]}
              </th>
            ))}
          </tr>
          <tr>
            {pairs.map((pair) => (
              <th key={pair[0]} colSpan={pair.length} className={head}>
                SEMESTER
              </th>
            ))}
          </tr>
          <tr>
            {semesters.map((n) => (
              <th key={n} className={`${head}`}>
                {label(n)}
              </th>
            ))}
          </tr>
          <tr>
            <th className={head}>NO</th>
            <th className={head}>MATA PELAJARAN</th>
            {semesters.map((n) => (
              <th key={n} className={head}>
                NILAI
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {numberGroups(data.groups).map((group) => [
            <tr key={`g${group.id}`}>
              <td colSpan={span} className={`${cell} font-bold`}>
                {group.name}
              </td>
            </tr>,
            ...group.subjects.map((subject) => {
              const item = student.scores[subject.id]
              return (
                <tr key={subject.id} className="break-inside-avoid">
                  <td className={`${cell} text-center`}>{subject.number}</td>
                  <td className={cell}>{subject.name}</td>
                  {semesters.map((n) => (
                    <td key={n} className={`${cell} text-center`}>
                      {item?.semesters[String(n)] ?? ''}
                    </td>
                  ))}
                </tr>
              )
            }),
          ])}
        </tbody>
      </table>
      <table className="mt-3 w-full table-fixed border-collapse break-inside-avoid">
        <Columns semesters={semesters} />
        <thead>
          <tr>
            <th className={head}>NO</th>
            <th className={head}>EKSTRAKURIKULER</th>
            {semesters.map((n) => (
              <th key={n} className={`${head}`}>
                NILAI
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {student.extras.length === 0 && (
            <tr>
              <td className={`${cell} text-center`}>1</td>
              <td className={cell}>-</td>
              {semesters.map((n) => (
                <td key={n} className={cell} />
              ))}
            </tr>
          )}
          {student.extras.map((extra, index) => (
            <tr key={extra.name}>
              <td className={`${cell} text-center`}>{index + 1}</td>
              <td className={cell}>{extra.name}</td>
              {semesters.map((n) => (
                <td key={n} className={`${cell} text-center`}>
                  {extra.scores[String(n)] ?? ''}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
      <table className="mt-3 w-full table-fixed border-collapse break-inside-avoid">
        <Columns semesters={semesters} />
        <thead>
          <tr>
            <th className={head}>NO</th>
            <th className={head}>KETIDAKHADIRAN</th>
            {semesters.map((n) => (
              <th key={n} className={`${head}`}>
                HARI
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {absence.map((name, index) => (
            <tr key={name}>
              <td className={`${cell} text-center`}>{index + 1}</td>
              <td className={cell}>{name}</td>
              {semesters.map((n) => (
                <td key={n} className={`${cell} text-center`}>
                  {student.absences[String(n)]?.[index] ?? ''}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
      <table className="mt-3 w-full table-fixed border-collapse break-inside-avoid">
        <Columns semesters={semesters} />
        <tbody>
          <tr>
            <td colSpan={2} className={`${cell} font-bold`}>
              KENAIKAN / KELULUSAN
            </td>
            {student.decisions.map((item, index) => (
              <td
                key={index}
                colSpan={pairs[index]?.length ?? 2}
                className={`${cell} text-center text-[0.8em] whitespace-nowrap`}
              >
                <Decision item={item} />
              </td>
            ))}
          </tr>
        </tbody>
      </table>
      <Signature student={student} label={options.headmaster_label} stamp={data.stamp} />
    </Page>
  )
}
