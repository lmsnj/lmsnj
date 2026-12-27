import { CheckCircle2, Sparkles } from 'lucide-react'
import { useState } from 'react'
import {
  classGroupsApi,
  predicatesApi,
  programsApi,
  signatoriesApi,
  extracurricularsApi,
  subjectGroupsApi,
  termsApi,
} from '../../../api/rapor'
import Alert from '../../../components/Alert'
import Badge from '../../../components/Badge'
import Button from '../../../components/Button'
import CrudPanel from '../../../components/rapor/CrudPanel'
import useFetch from '../../../hooks/useFetch'
import { formatDay, predicateGaps, SEMESTERS } from '../../../utils/rapor'
import { getErrorMessage } from '../../../utils/errors'

// Panel pengaturan rapor yang bentuknya daftar sederhana (RPT-A02..A06, A08).

const nameOptions = (items, label, placeholder) => [
  { value: '', label: placeholder },
  ...(items ?? []).map((item) => ({ value: String(item.id), label: label(item) })),
]

// Kepala Sekolah dari LMS (Monitoring > Pimpinan) dipakai otomatis; daftar di bawahnya hanya untuk riwayat pejabat
// lama atau jabatan yang tidak ada di LMS.
function LmsSignatories() {
  const { data } = useFetch(signatoriesApi.fromLms)
  if (!data) return null
  return (
    <Alert type={data.length ? 'success' : 'info'}>
      {data.length ? (
        <>
          Otomatis dari LMS (Pengaturan Pembelajaran → Monitoring → Akses Pimpinan):{' '}
          {data.map((item) => (
            <span key={item.position} className="mr-3 inline-block">
              <b>{item.position}</b>: {item.name}
              {item.id_number && ` (${item.id_label || 'NIP'} ${item.id_number})`}
            </span>
          ))}
          . Tidak perlu diketik ulang; isi daftar di bawah hanya untuk pejabat lama (dokumen
          bertanggal masa jabatannya).
        </>
      ) : (
        <>
          Kepala Sekolah belum dicatat di LMS. Catat sekali di Pengaturan Pembelajaran → Monitoring
          → Akses Pimpinan (jabatan Kepala Sekolah), maka nama &amp; NIP akun gurunya otomatis
          dipakai di semua dokumen rapor.
        </>
      )}
    </Alert>
  )
}

export function SignatoriesPanel({ canEdit }) {
  return (
    <div className="space-y-3">
      <LmsSignatories />
      <SignatoriesList canEdit={canEdit} />
    </div>
  )
}

function SignatoriesList({ canEdit }) {
  return (
    <CrudPanel
      title="Penanda Tangan"
      description="Pejabat berperiode. Dokumen memakai pejabat yang menjabat pada tanggal dokumen; masa jabatan satu jabatan tidak boleh bertumpuk."
      api={signatoriesApi}
      canEdit={canEdit}
      emptyForm={{
        position: '',
        name: '',
        id_label: '',
        id_number: '',
        starts_on: '',
        ends_on: '',
      }}
      toForm={(row) => ({ ...row, ends_on: row.ends_on ?? '' })}
      deleteMessage={(row) => `${row.position}: ${row.name} akan dihapus.`}
      fields={[
        { name: 'position', label: 'Jabatan', required: true, hint: 'Contoh: Kepala Sekolah' },
        { name: 'name', label: 'Nama lengkap', required: true },
        { name: 'id_label', label: 'Label nomor pegawai', hint: 'Contoh: NIP atau NIUP' },
        { name: 'id_number', label: 'Nomor pegawai' },
        { name: 'starts_on', label: 'Mulai menjabat', type: 'date', required: true },
        {
          name: 'ends_on',
          label: 'Selesai menjabat',
          type: 'date',
          nullable: true,
          hint: 'Kosongkan jika masih menjabat.',
        },
      ]}
      columns={[
        { header: 'Jabatan', cell: (row) => row.position },
        { header: 'Nama', cell: (row) => <span className="font-medium">{row.name}</span> },
        { header: 'Nomor', cell: (row) => [row.id_label, row.id_number].filter(Boolean).join(' ') },
        {
          header: 'Masa jabatan',
          cell: (row) =>
            `${formatDay(row.starts_on)} – ${row.ends_on ? formatDay(row.ends_on) : 'sekarang'}`,
        },
      ]}
    />
  )
}

export function TermsPanel({ canEdit, onChanged }) {
  const activate = async (row, reload, notify) => {
    try {
      await termsApi.activate(row.id)
      reload()
      notify(`${row.academic_year} ${row.semester_label} menjadi semester aktif.`)
      onChanged?.()
    } catch (err) {
      notify(getErrorMessage(err))
    }
  }
  return (
    <CrudPanel
      title="Tahun Ajaran & Semester"
      description="Satu semester aktif dipakai untuk nilai & leger. Semester ke-n siswa dihitung otomatis dari tingkat rombel."
      api={termsApi}
      canEdit={canEdit}
      onChanged={onChanged}
      emptyForm={{ academic_year: '', semester: '1', report_date: '' }}
      toForm={(row) => ({
        ...row,
        semester: String(row.semester),
        report_date: row.report_date ?? '',
      })}
      deleteMessage={(row) => `${row.academic_year} ${row.semester_label} akan dihapus.`}
      fields={[
        { name: 'academic_year', label: 'Tahun ajaran', required: true, hint: 'Contoh: 2026/2027' },
        { name: 'semester', label: 'Semester', type: 'select', options: SEMESTERS },
        {
          name: 'report_date',
          label: 'Tanggal rapor',
          type: 'date',
          nullable: true,
          hint: 'Kosong = otomatis mengikuti tanggal semester yang sama tahun lalu.',
        },
      ]}
      rowActions={(row, reload, notify) =>
        canEdit && !row.is_active ? (
          <Button size="sm" variant="secondary" onClick={() => activate(row, reload, notify)}>
            Jadikan aktif
          </Button>
        ) : null
      }
      columns={[
        {
          header: 'Tahun ajaran',
          cell: (row) => <span className="font-medium">{row.academic_year}</span>,
        },
        { header: 'Semester', cell: (row) => row.semester_label },
        {
          header: 'Tanggal rapor',
          cell: (row) =>
            row.report_date ? (
              formatDay(row.report_date)
            ) : row.effective_report_date ? (
              <>
                {formatDay(row.effective_report_date)} <Badge color="amber">Otomatis</Badge>
              </>
            ) : (
              '-'
            ),
        },
        { header: 'Nilai', cell: (row) => row.grade_count },
        {
          header: 'Status',
          cell: (row) =>
            row.is_active ? <Badge color="green">Aktif</Badge> : <Badge>Tidak aktif</Badge>,
        },
      ]}
    />
  )
}

export function ProgramsPanel({ canEdit, onChanged }) {
  return (
    <CrudPanel
      title="Program Keahlian"
      description="Jurusan: program keahlian, konsentrasi, dan singkatannya."
      api={programsApi}
      canEdit={canEdit}
      onChanged={onChanged}
      emptyForm={{ program_name: '', concentration: '', code: '', order: 0 }}
      deleteMessage={(row) => `Jurusan ${row.code} akan dihapus.`}
      fields={[
        { name: 'program_name', label: 'Program keahlian', required: true },
        { name: 'concentration', label: 'Konsentrasi keahlian', required: true },
        {
          name: 'code',
          label: 'Singkatan',
          required: true,
          hint: 'Huruf besar, unik di sekolah ini.',
        },
        { name: 'order', label: 'Urutan', type: 'number', min: 0 },
      ]}
      columns={[
        { header: 'Singkatan', cell: (row) => <span className="font-semibold">{row.code}</span> },
        { header: 'Program keahlian', cell: (row) => row.program_name },
        { header: 'Konsentrasi', cell: (row) => row.concentration },
      ]}
    />
  )
}

export function ClassGroupsPanel({ canEdit, options, programs, year, onManageMembers }) {
  const grades = (options?.grades ?? []).map((grade) => ({ value: grade, label: grade }))
  return (
    <CrudPanel
      title="Rombel"
      description="Rombel per tahun ajaran. Kelas LMS = kelas asal nilai asesmen yang ditarik ke rapor."
      api={classGroupsApi}
      params={year ? { academic_year: year } : null}
      canEdit={canEdit}
      emptyForm={{
        academic_year: year ?? '',
        name: '',
        grade: grades[0]?.value ?? '',
        phase: '',
        program: '',
        homeroom_teacher: '',
        classroom: '',
      }}
      toForm={(row) => ({
        ...row,
        program: String(row.program),
        homeroom_teacher: row.homeroom_teacher ? String(row.homeroom_teacher) : '',
        classroom: row.classroom ? String(row.classroom) : '',
      })}
      deleteMessage={(row) => `Rombel ${row.name} (${row.academic_year}) akan dihapus.`}
      fields={[
        { name: 'academic_year', label: 'Tahun ajaran', required: true, hint: 'Contoh: 2026/2027' },
        { name: 'name', label: 'Nama rombel', required: true },
        { name: 'grade', label: 'Tingkat', type: 'select', options: grades },
        { name: 'phase', label: 'Fase', hint: 'Contoh: E atau F' },
        {
          name: 'program',
          label: 'Program keahlian',
          type: 'select',
          options: nameOptions(
            programs,
            (p) => `${p.code} – ${p.concentration}`,
            'Pilih jurusan...',
          ),
        },
        {
          name: 'homeroom_teacher',
          label: 'Wali kelas',
          type: 'select',
          nullable: true,
          options: nameOptions(options?.teachers, (t) => t.full_name, 'Belum ditentukan'),
        },
        {
          name: 'classroom',
          label: 'Kelas LMS (sumber nilai asesmen)',
          type: 'select',
          nullable: true,
          options: nameOptions(
            options?.classrooms,
            (c) => `${c.name} (${c.academic_year})`,
            'Tidak ada',
          ),
        },
      ]}
      rowActions={(row) =>
        onManageMembers ? (
          <Button size="sm" variant="secondary" onClick={() => onManageMembers(row)}>
            Anggota ({row.member_count})
          </Button>
        ) : (
          <Badge>{row.member_count} siswa</Badge>
        )
      }
      columns={[
        { header: 'Rombel', cell: (row) => <span className="font-semibold">{row.name}</span> },
        { header: 'TA', cell: (row) => row.academic_year },
        {
          header: 'Tingkat/Fase',
          cell: (row) => [row.grade, row.phase].filter(Boolean).join(' / '),
        },
        { header: 'Jurusan', cell: (row) => row.program_code },
        { header: 'Wali kelas', cell: (row) => row.homeroom_teacher_name || '-' },
        { header: 'Kelas LMS', cell: (row) => row.classroom_name || '-' },
      ]}
    />
  )
}

export function SubjectGroupsPanel({ canEdit, onChanged }) {
  return (
    <CrudPanel
      title="Kelompok Mapel"
      description="Urutan kelompok di rapor & leger mengikuti kolom Urutan."
      api={subjectGroupsApi}
      canEdit={canEdit}
      onChanged={onChanged}
      emptyForm={{ name: '', order: 0 }}
      deleteMessage={(row) => `Kelompok ${row.name} akan dihapus.`}
      fields={[
        { name: 'name', label: 'Nama kelompok', required: true },
        { name: 'order', label: 'Urutan', type: 'number', min: 0 },
      ]}
      columns={[
        { header: 'Urutan', cell: (row) => row.order },
        { header: 'Kelompok', cell: (row) => <span className="font-medium">{row.name}</span> },
      ]}
    />
  )
}

export function ExtracurricularsPanel({ canEdit }) {
  return (
    <CrudPanel
      title="Ekstrakurikuler"
      description="Daftar ekstrakurikuler yang bisa dipilih wali kelas. Yang sudah dipakai siswa tidak bisa dihapus, nonaktifkan saja."
      api={extracurricularsApi}
      canEdit={canEdit}
      emptyForm={{ name: '', order: 0, is_active: 'true' }}
      deleteMessage={(row) => `Ekstrakurikuler ${row.name} akan dihapus.`}
      fields={[
        { name: 'name', label: 'Nama ekstrakurikuler', required: true },
        { name: 'order', label: 'Urutan', type: 'number', min: 0 },
        {
          name: 'is_active',
          label: 'Status',
          type: 'select',
          options: [
            { value: 'true', label: 'Aktif' },
            { value: 'false', label: 'Nonaktif' },
          ],
        },
      ]}
      columns={[
        { header: 'Urutan', cell: (row) => row.order },
        {
          header: 'Ekstrakurikuler',
          cell: (row) => <span className="font-medium">{row.name}</span>,
        },
        { header: 'Status', cell: (row) => (row.is_active ? 'Aktif' : 'Nonaktif') },
      ]}
    />
  )
}

function PredicateGaps() {
  const list = useFetch(predicatesApi.list)
  const gaps = predicateGaps(list.data)
  if (!list.data?.length || !gaps.length) return null
  return (
    <Alert type="warning" className="mb-3">
      Rentang nilai belum punya predikat: {gaps.map(([a, b]) => `${a}–${b}`).join(', ')}.
    </Alert>
  )
}

export function PredicatesPanel({ canEdit, onChanged }) {
  const [version, setVersion] = useState(0)
  const changed = () => {
    setVersion((v) => v + 1)
    onChanged?.()
  }
  const starter = async (reload, notify) => {
    try {
      const { created } = await predicatesApi.starter()
      reload()
      changed()
      notify(created ? `${created} isian awal dibuat.` : 'Predikat & kelompok mapel sudah terisi.')
    } catch (err) {
      notify(getErrorMessage(err))
    }
  }
  return (
    <div className="space-y-3">
      <PredicateGaps key={version} />
      <CrudPanel
        title="Predikat"
        description="Rentang nilai tiap predikat (inklusif). Deskripsi capaian otomatis mengikuti rentang ini."
        api={predicatesApi}
        canEdit={canEdit}
        onChanged={changed}
        emptyForm={{ name: '', min_score: '', max_score: '' }}
        deleteMessage={(row) => `Predikat ${row.name} beserta bank deskripsinya akan dihapus.`}
        fields={[
          { name: 'name', label: 'Nama predikat', required: true },
          {
            name: 'min_score',
            label: 'Nilai minimal',
            type: 'number',
            min: 0,
            max: 100,
            required: true,
          },
          {
            name: 'max_score',
            label: 'Nilai maksimal',
            type: 'number',
            min: 0,
            max: 100,
            required: true,
          },
        ]}
        headerActions={(reload, notify) =>
          canEdit ? (
            <Button size="sm" variant="secondary" onClick={() => starter(reload, notify)}>
              <Sparkles className="size-3.5" aria-hidden="true" /> Buat isian awal
            </Button>
          ) : null
        }
        columns={[
          {
            header: 'Predikat',
            cell: (row) => (
              <span className="inline-flex items-center gap-2 font-medium">
                <CheckCircle2 className="size-4 text-brand-600" aria-hidden="true" />
                {row.name}
              </span>
            ),
          },
          { header: 'Rentang', cell: (row) => `${row.min_score} – ${row.max_score}` },
        ]}
      />
    </div>
  )
}
