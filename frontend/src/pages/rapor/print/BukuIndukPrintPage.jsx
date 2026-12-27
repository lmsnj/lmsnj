import { useParams } from 'react-router-dom'
import { bukuIndukApi } from '../../../api/rapor'
import useFetch from '../../../hooks/useFetch'
import { BukuIndukDocument, CoverDocument } from './BukuIndukDocuments'
import PrintShell from './PrintShell'

// Cetak Buku Induk (satu siswa satu halaman) atau Cover Buku Induk (satu halaman per rombel), di luar menu.
// `kind` = buku-induk | cover (alamat /cetak/buku-induk/:id dan /cetak/cover-buku-induk/:id).
export default function BukuIndukPrintPage({ kind }) {
  const { id } = useParams()
  const { data, error } = useFetch(bukuIndukApi.print, { class_group: id, kind })
  const cover = kind === 'cover'
  return (
    <PrintShell
      title={`Cetak ${cover ? 'Cover Buku Induk' : 'Buku Induk'} ${data ? data.class_group.name : ''}`}
      data={data}
      error={error}
      hideSelector={cover}
      renderDocument={(student) =>
        cover ? <CoverDocument data={data} /> : <BukuIndukDocument data={data} student={student} />
      }
    />
  )
}
