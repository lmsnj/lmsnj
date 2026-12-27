import { DatabaseZap, FileClock } from 'lucide-react'
import { useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import { programsApi, raporApi, subjectGroupsApi } from '../../../api/rapor'
import Button from '../../../components/Button'
import useFetch from '../../../hooks/useFetch'
import MembersModal from '../students/MembersModal'
import { semesterNumbers } from '../../../utils/rapor'
import {
  ClassGroupsPanel,
  ExtracurricularsPanel,
  PredicatesPanel,
  ProgramsPanel,
  SignatoriesPanel,
  SubjectGroupsPanel,
  TermsPanel,
} from './BasicPanels'
import ConversionRulesPanel from './ConversionRulesPanel'
import CurriculumPanel from './CurriculumPanel'
import DescriptionBankPanel from './DescriptionBankPanel'
import HistoryImportModal from './HistoryImportModal'
import LmsSyncModal from './LmsSyncModal'
import PklObjectivesPanel from './PklObjectivesPanel'
import PrintTemplatePanel from './PrintTemplatePanel'
import ProfilePanel from './ProfilePanel'
import SignaturesPanel from './SignaturesPanel'

// Pengaturan Rapor (RPT-A01..A08 + bank deskripsi C04). Bagian dipilih di kolom kiri (?bagian=).
const SECTIONS = [
  { id: 'sekolah', label: 'Data Sekolah', who: 'operator' },
  { id: 'penanda-tangan', label: 'Penanda Tangan', who: 'operator' },
  { id: 'tanda-tangan', label: 'Tanda Tangan & Stempel', who: 'operator' },
  { id: 'semester', label: 'Tahun Ajaran & Semester', who: 'operator' },
  { id: 'jurusan', label: 'Program Keahlian', who: 'operator' },
  { id: 'rombel', label: 'Rombel', who: 'operator' },
  { id: 'kelompok', label: 'Kelompok Mapel', who: 'curriculum' },
  { id: 'kurikulum', label: 'Struktur Kurikulum', who: 'curriculum' },
  { id: 'predikat', label: 'Predikat', who: 'curriculum' },
  { id: 'deskripsi', label: 'Bank Deskripsi', who: 'curriculum' },
  { id: 'pkl', label: 'TP PKL', who: 'curriculum' },
  { id: 'konversi', label: 'Aturan Konversi Nilai', who: 'curriculum' },
  { id: 'ekskul', label: 'Ekstrakurikuler', who: 'operator' },
  { id: 'cetak', label: 'Template Cetak', who: 'operator' },
  { id: 'impor-lama', label: 'Impor Rapor Lama', who: 'operator' },
]

export default function SettingsTab({ access }) {
  const [membersOf, setMembersOf] = useState(null)
  const [groupsVersion, setGroupsVersion] = useState(0)
  const [syncing, setSyncing] = useState(false)
  const [importingHistory, setImportingHistory] = useState(false)
  const [searchParams, setSearchParams] = useSearchParams()
  const requested = searchParams.get('bagian')
  const active = SECTIONS.some((s) => s.id === requested) ? requested : SECTIONS[0].id
  const select = (id) => {
    const next = new URLSearchParams(searchParams)
    next.set('bagian', id)
    setSearchParams(next, { replace: true })
  }

  const options = useFetch(raporApi.options)
  const programs = useFetch(programsApi.list)
  const subjectGroups = useFetch(subjectGroupsApi.list)
  const semesters = semesterNumbers(options.data?.grades)
  const section = SECTIONS.find((s) => s.id === active)
  const canEdit = Boolean(access?.[section.who])

  const panels = {
    sekolah: <ProfilePanel canEdit={canEdit} />,
    'penanda-tangan': <SignatoriesPanel canEdit={canEdit} />,
    'tanda-tangan': <SignaturesPanel canEdit={canEdit} />,
    semester: <TermsPanel canEdit={canEdit} />,
    jurusan: <ProgramsPanel canEdit={canEdit} onChanged={programs.reload} />,
    rombel: (
      <div className="space-y-4">
        {access?.operator && (
          <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl bg-white p-4 shadow-sm ring-1 ring-slate-200">
            <div className="min-w-0">
              <p className="font-semibold text-slate-800">Ambil dari LMS</p>
              <p className="text-sm text-slate-500">
                Buat program, rombel, wali kelas, dan anggota rombel dari kelas & siswa yang sudah
                ada di LMS.
              </p>
            </div>
            <Button onClick={() => setSyncing(true)}>
              <DatabaseZap className="size-4" aria-hidden="true" /> Ambil dari LMS
            </Button>
          </div>
        )}
        <ClassGroupsPanel
          key={groupsVersion}
          canEdit={canEdit}
          options={options.data}
          programs={programs.data}
          onManageMembers={setMembersOf}
        />
      </div>
    ),
    kelompok: <SubjectGroupsPanel canEdit={canEdit} onChanged={subjectGroups.reload} />,
    kurikulum: (
      <CurriculumPanel
        canEdit={canEdit}
        options={options.data}
        programs={programs.data}
        subjectGroups={subjectGroups.data}
        semesters={semesters}
      />
    ),
    predikat: <PredicatesPanel canEdit={canEdit} onChanged={subjectGroups.reload} />,
    ekskul: <ExtracurricularsPanel canEdit={canEdit} />,
    pkl: <PklObjectivesPanel canEdit={canEdit} programs={programs.data} />,
    konversi: (
      <ConversionRulesPanel
        canEdit={canEdit}
        programs={programs.data}
        subjects={options.data?.subjects}
      />
    ),
    cetak: <PrintTemplatePanel canEdit={canEdit} />,
    'impor-lama': (
      <div className="rounded-xl bg-white p-4 shadow-sm ring-1 ring-slate-200">
        <p className="font-semibold text-slate-800">Impor Rapor Lama (nilai historis)</p>
        <p className="mt-1 text-sm text-slate-500">
          Pindahkan nilai semester yang sudah lewat dari file rapor Excel lama (sheet LEGER SMT n
          &amp; CAPAIAN SMT n), satu file per jurusan &times; angkatan. Urutan: impor Buku Induk /
          Ambil dari LMS dulu, lalu file rapor. Setelah disimpan, rata-rata nilai dibandingkan
          dengan leger lama.
        </p>
        {canEdit ? (
          <Button className="mt-3" onClick={() => setImportingHistory(true)}>
            <FileClock className="size-4" aria-hidden="true" /> Impor File Rapor
          </Button>
        ) : (
          <p className="mt-3 text-sm text-slate-500">
            Hanya admin yang dapat mengimpor rapor lama.
          </p>
        )}
      </div>
    ),
    deskripsi: (
      <DescriptionBankPanel canEdit={canEdit} programs={programs.data} semesters={semesters} />
    ),
  }

  return (
    <div className="grid gap-4 lg:grid-cols-[14rem_1fr]">
      <nav aria-label="Bagian pengaturan" className="lg:sticky lg:top-4 lg:self-start">
        <ul className="flex gap-1 overflow-x-auto rounded-xl bg-white p-2 shadow-sm ring-1 ring-slate-200 lg:flex-col">
          {SECTIONS.map((s) => (
            <li key={s.id} className="shrink-0">
              <button
                type="button"
                onClick={() => select(s.id)}
                aria-current={active === s.id ? 'page' : undefined}
                className={`w-full rounded-lg px-3 py-2 text-left text-sm font-medium transition ${
                  active === s.id ? 'bg-brand-600 text-white' : 'text-slate-600 hover:bg-slate-100'
                }`}
              >
                {s.label}
              </button>
            </li>
          ))}
        </ul>
      </nav>
      <div className="min-w-0">{panels[active]}</div>
      {syncing && (
        <LmsSyncModal
          onClose={() => setSyncing(false)}
          onSaved={() => {
            programs.reload()
            subjectGroups.reload()
            setGroupsVersion((v) => v + 1)
          }}
        />
      )}
      {importingHistory && (
        <HistoryImportModal
          programs={programs.data}
          onClose={() => setImportingHistory(false)}
          onSaved={() => {
            subjectGroups.reload()
            setGroupsVersion((v) => v + 1)
          }}
        />
      )}
      {membersOf && (
        <MembersModal
          group={membersOf}
          canEdit={Boolean(access?.operator)}
          onClose={() => {
            setMembersOf(null)
            setGroupsVersion((v) => v + 1)
          }}
        />
      )}
    </div>
  )
}
