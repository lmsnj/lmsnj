import {
  CircleAlert,
  CircleCheck,
  History,
  House,
  IdCard,
  NotebookPen,
  Pencil,
  School,
  Trash2,
  UserRound,
  Users,
} from 'lucide-react'
import { Link } from 'react-router-dom'
import { studentsApi } from '../../api/rapor'
import Alert from '../../components/Alert'
import AuthImage from '../../components/AuthImage'
import Badge from '../../components/Badge'
import Button from '../../components/Button'
import EmptyState from '../../components/EmptyState'
import Spinner from '../../components/Spinner'
import useFetch from '../../hooks/useFetch'
import { STUDENT_SECTIONS, formatDay } from '../../utils/rapor'
import { completeness, completenessTone, fieldText } from '../../utils/studentProfile'
import BukuIndukSheet from '../rapor/students/BukuIndukSheet'
import { StudentPager } from '../rapor/students/StudentBrowser'

// Identitas satu siswa di Buku Induk (RPT-B11): kartu berfoto 3x4, biodata per bagian, riwayat kelas, dan lembar resmi.
// Tanpa nilai; nilai & rapor ada di Rapor > Rapor Siswa. Biodata hanya bila dikirim backend (admin & wali kelas).

const SECTION_ICONS = [IdCard, School, Users, House]
const BAR_TONES = { brand: 'bg-brand-600', amber: 'bg-amber-500', red: 'bg-red-500' }

function Portrait({ student }) {
  const frame =
    'h-32 w-24 shrink-0 overflow-hidden rounded-lg ring-1 ring-slate-300 sm:h-40 sm:w-30'
  if (student.has_photo && 'birth_date' in student)
    return (
      <div className={frame}>
        <AuthImage
          url={studentsApi.photoUrl(student.id, student.updated_at ?? '')}
          alt={`Pas foto ${student.full_name}`}
          className="size-full min-h-0! min-w-0! rounded-none object-cover object-top"
        />
      </div>
    )
  return (
    <div
      className={`${frame} flex flex-col items-center justify-center gap-1.5 bg-slate-50 text-slate-500`}
    >
      <UserRound className="size-10 text-slate-300 sm:size-12" aria-hidden="true" />
      <span className="text-xs">{student.has_photo ? 'Foto disimpan' : 'Belum ada foto'}</span>
    </div>
  )
}

function Fact({ label, children }) {
  return (
    <div className="min-w-0">
      <dt className="text-xs text-slate-500">{label}</dt>
      <dd
        className={`text-sm font-semibold tabular-nums ${children ? 'text-slate-900' : 'text-amber-700'}`}
      >
        {children || 'Belum diisi'}
      </dd>
    </div>
  )
}

function CompletenessPanel({ info, onEdit }) {
  const done = info.missing.length === 0
  return (
    <section
      className={`rounded-xl p-4 ring-1 ${done ? 'bg-brand-50 ring-brand-200' : 'bg-amber-50 ring-amber-200'}`}
    >
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h3
          className={`flex items-center gap-2 text-sm font-semibold ${done ? 'text-brand-900' : 'text-amber-900'}`}
        >
          {done ? (
            <CircleCheck className="size-4" aria-hidden="true" />
          ) : (
            <CircleAlert className="size-4" aria-hidden="true" />
          )}
          Biodata {info.percent}% lengkap
          {!done && ` · ${info.missing.length} belum diisi`}
        </h3>
        {!done && onEdit && (
          <Button size="sm" variant="secondary" onClick={onEdit}>
            Lengkapi
          </Button>
        )}
      </div>
      <div className="mt-2.5 h-1.5 overflow-hidden rounded-full bg-white" aria-hidden="true">
        <div
          className={`h-full rounded-full ${BAR_TONES[completenessTone(info.percent)]}`}
          style={{ width: `${info.percent}%` }}
        />
      </div>
      {!done && <p className="mt-2.5 text-sm text-amber-900">{info.missing.join(', ')}</p>}
    </section>
  )
}

function Section({ icon: Icon, title, children }) {
  return (
    <section className="overflow-hidden rounded-xl bg-white ring-1 ring-slate-200">
      <h3 className="flex items-center gap-2 border-b border-slate-100 px-4 py-3 font-semibold text-slate-900">
        <Icon className="size-5 text-brand-600" aria-hidden="true" /> {title}
      </h3>
      {children}
    </section>
  )
}

// Baris "label : isi" seperti buku induk kertas, agar mudah dicocokkan dengan berkas aslinya.
function Biodata({ student }) {
  return STUDENT_SECTIONS.map((section, index) => (
    <Section key={section.title} icon={SECTION_ICONS[index]} title={section.title}>
      <dl className="divide-y divide-slate-100 px-4">
        {section.fields.map((field) => {
          const value = fieldText(student, field)
          return (
            <div key={field[0]} className="grid gap-x-4 py-2.5 text-sm sm:grid-cols-[13rem_1fr]">
              <dt className="text-slate-500">{field[1]}</dt>
              <dd className={value ? 'font-medium text-slate-900' : 'text-slate-500 italic'}>
                {value ?? 'Belum diisi'}
              </dd>
            </div>
          )
        })}
      </dl>
    </Section>
  ))
}

function ClassHistory({ history }) {
  return (
    <Section icon={History} title="Riwayat Kelas">
      {history.length ? (
        <ol className="divide-y divide-slate-100 px-4">
          {history.map((h) => (
            <li
              key={h.class_group}
              className="grid gap-x-4 py-2.5 text-sm sm:grid-cols-[13rem_1fr]"
            >
              <span className="text-slate-500">{h.academic_year}</span>
              <span className="font-medium text-slate-900">
                {h.name}
                {h.number ? (
                  <span className="font-normal text-slate-500"> · No. absen {h.number}</span>
                ) : null}
              </span>
            </li>
          ))}
        </ol>
      ) : (
        <p className="px-4 py-4 text-sm text-slate-500">Belum tercatat di rombel mana pun.</p>
      )}
    </Section>
  )
}

export default function StudentBookProfile({
  student,
  browser,
  canEdit,
  onEdit,
  onRemove,
  tab,
  onTab,
  myGroups,
}) {
  const detail = useFetch(studentsApi.get, student.id)
  const personal = 'birth_date' in student
  const info = completeness(student)
  const history = detail.data?.history
  // Rombel terbaru yang lembar buku induknya boleh dibuka pengguna ini
  const sheetGroup = history?.find((h) => canEdit || myGroups.has(h.class_group))
  const tabs = [
    { id: 'biodata', label: personal ? 'Biodata' : 'Riwayat Kelas' },
    ...(personal ? [{ id: 'lembar', label: 'Lembar Buku Induk' }] : []),
  ]
  const active = tabs.some((t) => t.id === tab) ? tab : 'biodata'

  let body
  if (!history)
    body = !detail.error && (
      <div className="py-12 text-center text-brand-600">
        <Spinner className="size-8" />
      </div>
    )
  else if (active === 'lembar')
    body = sheetGroup ? (
      <BukuIndukSheet classGroup={sheetGroup.class_group} studentId={student.id} />
    ) : (
      <EmptyState title="Lembar belum tersedia">
        Siswa ini belum tercatat di rombel yang boleh Anda buka.
      </EmptyState>
    )
  else
    body = (
      <div className="space-y-4">
        {info ? (
          <CompletenessPanel info={info} onEdit={canEdit ? () => onEdit(student) : null} />
        ) : (
          <Alert type="info">
            Biodata lengkap hanya dapat dilihat admin dan wali kelas siswa ini.
          </Alert>
        )}
        {personal && <Biodata student={student} />}
        <ClassHistory history={history} />
      </div>
    )

  return (
    <article className="overflow-hidden rounded-2xl bg-surface shadow-sm ring-1 ring-slate-200">
      <header className="border-t-4 border-brand-600 bg-white px-4 pt-3 sm:px-6">
        <StudentPager browser={browser}>
          {student.can_view_grades && (
            <Link
              to={`/rapor?tab=siswa&siswa=${student.id}`}
              className="inline-flex items-center gap-1.5 rounded-lg px-2.5 py-2 text-sm font-medium text-slate-700 hover:bg-slate-100"
            >
              <NotebookPen className="size-4" aria-hidden="true" /> Lihat Rapor
            </Link>
          )}
          {canEdit && (
            <>
              <button
                type="button"
                onClick={() => onEdit(student)}
                className="inline-flex items-center gap-1.5 rounded-lg px-2.5 py-2 text-sm font-medium text-slate-700 hover:bg-slate-100"
              >
                <Pencil className="size-4" aria-hidden="true" /> Ubah
              </button>
              <button
                type="button"
                onClick={() => onRemove(student)}
                aria-label={`Hapus ${student.full_name}`}
                title="Hapus dari buku induk"
                className="rounded-lg p-2 text-slate-600 hover:bg-red-50 hover:text-red-700"
              >
                <Trash2 className="size-4" aria-hidden="true" />
              </button>
            </>
          )}
        </StudentPager>
        <div className="mt-2 flex gap-4 sm:gap-6">
          <Portrait student={student} />
          <div className="min-w-0 flex-1">
            <h2 className="text-xl font-bold text-balance text-slate-900 sm:text-2xl">
              {student.full_name}
            </h2>
            <div className="mt-1.5 flex flex-wrap items-center gap-2">
              <Badge color={student.status === 'aktif' ? 'green' : 'gray'}>
                {student.status_label}
              </Badge>
              {student.left_date && (
                <span className="text-xs text-slate-500">sejak {formatDay(student.left_date)}</span>
              )}
              {personal && !student.user && <Badge color="amber">Belum punya akun LMS</Badge>}
            </div>
            <dl className="mt-4 grid grid-cols-2 gap-x-4 gap-y-3 md:grid-cols-3">
              <Fact label="Rombel">{student.class_group_name || 'Belum di rombel'}</Fact>
              <Fact label="Nomor induk">{student.nis}</Fact>
              <Fact label="NISN">{student.nisn}</Fact>
            </dl>
          </div>
        </div>
        <div role="tablist" className="mt-4 flex gap-4 overflow-x-auto [scrollbar-width:none]">
          {tabs.map((t) => (
            <button
              key={t.id}
              type="button"
              role="tab"
              aria-selected={active === t.id}
              onClick={() => onTab(t.id)}
              className={`border-b-[3px] px-1 py-2.5 text-sm font-semibold whitespace-nowrap transition ${
                active === t.id
                  ? 'border-brand-600 text-slate-900'
                  : 'border-transparent text-slate-500 hover:text-slate-800'
              }`}
            >
              {t.label}
            </button>
          ))}
        </div>
      </header>
      <div className="border-t border-slate-200 p-4 sm:p-6">
        <Alert type="error">{detail.error}</Alert>
        {body}
      </div>
    </article>
  )
}
