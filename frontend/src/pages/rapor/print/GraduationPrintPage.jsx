import { useParams, useSearchParams } from 'react-router-dom'
import { graduationApi } from '../../../api/rapor'
import useFetch from '../../../hooks/useFetch'
import {
  HasilBelajarDocument,
  SklDocument,
  TranscriptGradesDocument,
  TranscriptReportDocument,
} from './GraduationDocuments'
import PrintShell from './PrintShell'
import { LETTERHEAD_MODES, printVersion } from '../../../utils/rapor'

// Pratinjau & cetak dokumen kelulusan per siswa atau satu rombel, di luar tata letak menu.
// `kind` = transkrip-rapor | transkrip-nilai | skl | hasil-belajar (sama dengan alamat /cetak/<kind>/:id).
const DOCUMENTS = {
  'transkrip-rapor': ['Transkrip Rapor', TranscriptReportDocument],
  'transkrip-nilai': ['Transkrip Nilai', TranscriptGradesDocument],
  skl: ['Surat Keterangan Lulus', SklDocument],
  'hasil-belajar': ['Hasil Belajar', HasilBelajarDocument],
}

export default function GraduationPrintPage({ kind }) {
  const { id } = useParams()
  const [searchParams, setSearchParams] = useSearchParams()
  const versi = printVersion(searchParams.get('versi'))
  const { data, error } = useFetch(graduationApi.print, { class_group: id, kind, versi })
  const [title, Document] = DOCUMENTS[kind]
  // Kop surat: bawaan dari Template Cetak, bisa diganti untuk sekali cetak (?kop=print|paper|none),
  // mis. kertas berkop untuk cetak di sekolah dan kop dicetak untuk PDF yang dikirim.
  const options = data?.template.options
  const mode = LETTERHEAD_MODES[searchParams.get('kop')]
    ? searchParams.get('kop')
    : options?.letterhead_mode
  const shown = data && {
    ...data,
    template: { ...data.template, options: { ...options, letterhead_mode: mode } },
  }
  const chooseMode = (value) => {
    const next = new URLSearchParams(searchParams)
    next.set('kop', value)
    setSearchParams(next, { replace: true })
  }
  return (
    <PrintShell
      title={`Cetak ${title} ${data ? data.class_group.name : ''}`}
      data={shown}
      error={error}
      draftNote="Siswa yang status kelulusannya belum ditetapkan (tab Kelulusan) dicetak bertanda DRAF."
      onePage={kind !== 'transkrip-rapor'}
      versionable
      toolbar={
        mode && (
          <select
            aria-label="Kop surat"
            className="rounded-lg border border-slate-300 px-2 py-1.5 text-base sm:text-sm"
            value={mode}
            onChange={(e) => chooseMode(e.target.value)}
          >
            {Object.entries(LETTERHEAD_MODES).map(([value, label]) => (
              <option key={value} value={value}>
                {label}
              </option>
            ))}
          </select>
        )
      }
      renderDocument={(student) => <Document data={shown} student={student} />}
    />
  )
}
