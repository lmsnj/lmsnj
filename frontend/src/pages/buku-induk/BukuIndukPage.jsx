import {
  BookUser,
  Camera,
  FileUp,
  IdCard,
  Plus,
  Printer,
  School,
  UserCheck,
  Users,
} from 'lucide-react'
import { useState } from 'react'
import { raporApi, studentsApi } from '../../api/rapor'
import Alert from '../../components/Alert'
import Button from '../../components/Button'
import DeleteDialog from '../../components/DeleteDialog'
import PageHero, { HeroButton } from '../../components/PageHero'
import Spinner from '../../components/Spinner'
import useAuth from '../../hooks/useAuth'
import useFetch from '../../hooks/useFetch'
import useQueryFlag from '../../hooks/useQueryFlag'
import useStudentBrowser from '../../hooks/useStudentBrowser'
import { completeness } from '../../utils/studentProfile'
import CompletenessRing from '../rapor/students/CompletenessRing'
import PhotoImportModal from '../rapor/students/PhotoImportModal'
import StudentBrowser from '../rapor/students/StudentBrowser'
import StudentFormModal from '../rapor/students/StudentFormModal'
import StudentImportModal from '../rapor/students/StudentImportModal'
import StudentBookProfile from './StudentBookProfile'

// Buku Induk Siswa (RPT-B01..B11), halaman tersendiri di luar Rapor: identitas, pas foto, riwayat kelas, dan cetak.
// Data pribadi hanya dikirim backend untuk admin & wali kelas; guru hanya melihat siswa perwaliannya.

// Rombel dipilih -> jumlah pas foto + tombol cetak (admin & wali kelas rombel itu).
function PrintBar({ group, canPrint }) {
  const photos = useFetch(studentsApi.photoSummary, { year: group.academic_year })
  const count = photos.data?.class_groups.find((g) => g.id === group.id)
  const open = (kind) => window.open(`/cetak/${kind}/${group.id}`)
  return (
    <div className="mt-2 space-y-2">
      <p className="text-xs text-slate-500">
        Pas foto{' '}
        {count ? (
          <b className={count.photos === count.students ? 'text-brand-700' : 'text-amber-700'}>
            {count.photos} dari {count.students}
          </b>
        ) : (
          '-'
        )}
      </p>
      {canPrint && (
        <div className="flex gap-2">
          <Button size="sm" onClick={() => open('buku-induk')}>
            <Printer className="size-4" aria-hidden="true" /> Cetak {group.name}
          </Button>
          <Button variant="secondary" size="sm" onClick={() => open('cover-buku-induk')}>
            Cover
          </Button>
        </div>
      )}
    </div>
  )
}

function BukuInduk({ access }) {
  const canEdit = access.operator
  const { user } = useAuth()
  const [editing, setEditing] = useState(null) // {} = tambah, siswa = ubah
  const [removing, setRemoving] = useState(null)
  const [importing, setImporting] = useState('') // 'biodata' | 'foto'
  const [notice, setNotice] = useState('')
  const [tab, setTab] = useState('biodata') // tetap sama saat pindah siswa
  // ?siswa=id membuka siswa itu; ?ubah=id (tautan "Perbaiki" di Status & Validasi) sekaligus membuka formulirnya.
  const openId = useQueryFlag('siswa')
  const editId = useQueryFlag('ubah')
  const browser = useStudentBrowser(editId ?? openId, (student) => {
    if (editId && canEdit) setEditing(student)
  })
  const { group, groups, shown } = browser
  const total = useFetch(studentsApi.list, { page_size: 1 })
  const active = useFetch(studentsApi.list, { page_size: 1, status: 'aktif' })
  const myGroups = new Set(groups.filter((g) => g.homeroom_teacher === user?.id).map((g) => g.id))

  const refresh = (message) => {
    setNotice(message)
    browser.list.reload()
    total.reload()
    active.reload()
  }

  return (
    <div className="space-y-5">
      <PageHero
        title="Buku Induk Siswa"
        description="Identitas, orang tua, pas foto, dan riwayat kelas setiap siswa."
        icons={[IdCard, Camera, School]}
        centerIcon={BookUser}
        stats={[
          { icon: Users, content: `${total.data?.count ?? '…'} siswa tercatat` },
          { icon: UserCheck, content: `${active.data?.count ?? '…'} aktif` },
        ]}
        actions={
          canEdit && (
            <>
              <HeroButton icon={Plus} onClick={() => setEditing({})}>
                Tambah Siswa
              </HeroButton>
              <HeroButton icon={FileUp} onClick={() => setImporting('biodata')}>
                Impor Biodata
              </HeroButton>
              <HeroButton icon={Camera} onClick={() => setImporting('foto')}>
                Impor Pas Foto
              </HeroButton>
            </>
          )
        }
      />
      <Alert type="success">{notice}</Alert>
      <StudentBrowser
        browser={browser}
        emptyText={
          canEdit
            ? 'Belum ada siswa di buku induk. Tambahkan satu per satu atau impor dari Excel.'
            : 'Buku induk hanya menampilkan siswa di rombel yang Anda walikan.'
        }
        listHeader={
          group && (
            <PrintBar
              key={group.id}
              group={group}
              canPrint={canEdit || group.homeroom_teacher === user?.id}
            />
          )
        }
        rowExtra={(row) => {
          const info = completeness(row)
          return info && <CompletenessRing percent={info.percent} />
        }}
      >
        {shown && (
          <StudentBookProfile
            // dimuat ulang juga setelah datanya diubah
            key={`${shown.id}-${shown.updated_at ?? ''}`}
            student={shown}
            browser={browser}
            canEdit={canEdit}
            onEdit={async (row) => setEditing(await studentsApi.get(row.id))}
            onRemove={setRemoving}
            tab={tab}
            onTab={setTab}
            myGroups={myGroups}
          />
        )}
      </StudentBrowser>
      {editing && (
        <StudentFormModal
          student={editing.id ? editing : null}
          onClose={() => setEditing(null)}
          onPhotoChange={browser.list.reload}
          onSaved={(_, message) => {
            setEditing(null)
            refresh(message)
          }}
        />
      )}
      {importing === 'biodata' && (
        <StudentImportModal
          defaultYear={groups[0]?.academic_year ?? ''}
          onClose={() => setImporting('')}
          onImported={(message) => refresh(`Impor selesai: ${message}`)}
        />
      )}
      {importing === 'foto' && (
        <PhotoImportModal onClose={() => setImporting('')} onImported={refresh} />
      )}
      <DeleteDialog
        item={removing}
        title="Hapus siswa dari buku induk"
        message={(row) =>
          `${row.full_name} dihapus dari buku induk. Akun LMS-nya tidak ikut terhapus.`
        }
        onDelete={(row) => studentsApi.remove(row.id)}
        onDeleted={() => {
          setRemoving(null)
          browser.close()
          refresh('Siswa dihapus dari buku induk.')
        }}
        onClose={() => setRemoving(null)}
      />
    </div>
  )
}

export default function BukuIndukPage() {
  const access = useFetch(raporApi.access)
  if (access.error) return <Alert type="error">{access.error}</Alert>
  if (!access.data)
    return (
      <div className="py-16 text-center text-brand-600">
        <Spinner className="size-8" />
      </div>
    )
  if (!access.data.allowed)
    return <Alert type="warning">Buku Induk belum diaktifkan untuk sekolah ini.</Alert>
  return <BukuInduk access={access.data} />
}
