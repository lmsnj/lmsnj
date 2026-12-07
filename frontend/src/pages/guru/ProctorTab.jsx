import {
  AlarmClockPlus,
  EllipsisVertical,
  MonitorSmartphone,
  RotateCcw,
  Search,
  Timer,
  Undo2,
  Wifi,
  WifiOff,
} from 'lucide-react'
import { useCallback, useEffect, useRef, useState } from 'react'
import { assessmentsApi } from '../../api/assessments'
import Alert from '../../components/Alert'
import Badge from '../../components/Badge'
import Button from '../../components/Button'
import Dropdown, { DropdownItem } from '../../components/Dropdown'
import EmptyState from '../../components/EmptyState'
import FormModal from '../../components/FormModal'
import PageHeader from '../../components/PageHeader'
import ProgressBar from '../../components/ProgressBar'
import Spinner from '../../components/Spinner'
import TextField, { inputClass } from '../../components/TextField'
import useFormSubmit from '../../hooks/useFormSubmit'
import {
  countStates,
  filterRows,
  lastSeenText,
  proctorState,
  PROCTOR_FILTERS,
  remainingText,
} from '../../utils/proctoring'
import { formatDate } from '../../utils/media'

// Dibaca ulang tiap 10 detik (ringan untuk server 1 CPU, cukup cepat untuk pengawas).
const REFRESH_MS = 10000

const ACTIONS = {
  add_time: {
    title: 'Tambah Waktu',
    submit: 'Tambah Waktu',
    minutes: 10,
    info: 'Batas waktu siswa ditambah. Jika waktunya sudah habis, dihitung dari sekarang. Boleh melewati tenggat asesmen.',
  },
  reopen: {
    title: 'Buka Kembali',
    submit: 'Buka Kembali',
    minutes: 10,
    info: 'Pengerjaan yang sudah dikumpulkan dibuka lagi dengan jawaban terakhirnya. Nilai dihapus sampai siswa mengumpulkan lagi, hitungan keluar halaman dimulai dari nol. Siswa membuka asesmen lalu menekan Lanjutkan.',
  },
  unlock: {
    title: 'Pindah Perangkat',
    submit: 'Buka Kunci Perangkat',
    minutes: 0,
    info: 'Kunci perangkat dibuka. Perangkat berikutnya yang dipakai siswa membuka asesmen akan memegang ujian ini, dan jawaban yang sudah tersimpan ikut pindah. Pastikan siswa itu sendiri yang pindah komputer.',
  },
  reset: {
    title: 'Ulang dari Awal',
    submit: 'Hapus & Ulang',
    minutes: 0,
    info: 'Pengerjaan beserta SEMUA jawabannya dihapus permanen. Siswa mulai dari nol (soal diacak ulang). Pakai jika salah akun atau perangkat bermasalah sejak awal.',
  },
}

function ActionModal({ assessment, action, students, onClose, onDone }) {
  const config = ACTIONS[action]
  const [minutes, setMinutes] = useState(String(config.minutes || ''))
  const { submit, submitting, errors, generalError } = useFormSubmit(async () => {
    const res = await assessmentsApi.proctor(
      assessment.id,
      action,
      students.map((s) => s.id),
      config.minutes ? Number(minutes) : undefined,
    )
    onDone(res.detail)
  })
  const names = students.map((s) => s.full_name)

  return (
    <FormModal
      title={config.title}
      onClose={onClose}
      onSubmit={submit}
      submitting={submitting}
      error={generalError || errors.detail || errors.students}
      submitLabel={config.submit}
    >
      <p className="text-sm text-slate-700">
        {names.length === 1 ? (
          <span className="font-semibold">{names[0]}</span>
        ) : (
          <>
            <span className="font-semibold">{names.length} siswa</span>
            <span className="block text-xs text-slate-500">{names.join(', ')}</span>
          </>
        )}
      </p>
      <Alert type={action === 'reset' ? 'error' : 'info'}>{config.info}</Alert>
      {config.minutes > 0 && (
        <TextField
          label={action === 'reopen' ? 'Sisa waktu minimal (menit)' : 'Tambah (menit)'}
          type="number"
          min={action === 'reopen' ? 0 : 1}
          max={180}
          value={minutes}
          onChange={(e) => setMinutes(e.target.value)}
          error={errors.minutes}
          hint={
            action === 'reopen'
              ? 'Jika sisa waktunya kurang dari ini, waktu ditambah.'
              : 'Mis. 5, 10, atau 15 menit.'
          }
          required
        />
      )}
    </FormModal>
  )
}

function StudentTile({ row, now, lockDevice, onAction }) {
  const { student, attempt } = row
  const state = proctorState(attempt, now)
  const remaining = attempt?.status === 'in_progress' ? remainingText(attempt.deadline, now) : null
  return (
    <div className="flex flex-col gap-2 rounded-xl bg-white p-3 shadow-sm ring-1 ring-slate-200">
      <div className="flex items-start gap-2">
        <div className="min-w-0 flex-1">
          <p className="truncate font-semibold text-slate-900" title={student.full_name}>
            {student.full_name}
          </p>
          <p className="text-xs text-slate-500">{student.nis || student.username}</p>
        </div>
        {attempt && (
          <Dropdown
            label={`Tindakan untuk ${student.full_name}`}
            buttonClassName="rounded-lg p-1 text-slate-500 hover:bg-slate-100"
            button={() => <EllipsisVertical className="size-5" aria-hidden="true" />}
          >
            {(close) => (
              <>
                {attempt.status === 'in_progress' && (
                  <DropdownItem
                    icon={AlarmClockPlus}
                    onClick={() => (close(), onAction('add_time', [student]))}
                  >
                    Tambah waktu
                  </DropdownItem>
                )}
                {lockDevice && attempt.status === 'in_progress' && (
                  <DropdownItem
                    icon={MonitorSmartphone}
                    onClick={() => (close(), onAction('unlock', [student]))}
                  >
                    Pindah perangkat
                  </DropdownItem>
                )}
                {attempt.status === 'submitted' && (
                  <DropdownItem
                    icon={Undo2}
                    onClick={() => (close(), onAction('reopen', [student]))}
                  >
                    Buka kembali
                  </DropdownItem>
                )}
                <DropdownItem
                  icon={RotateCcw}
                  className="text-red-700"
                  onClick={() => (close(), onAction('reset', [student]))}
                >
                  Ulang dari awal
                </DropdownItem>
              </>
            )}
          </Dropdown>
        )}
      </div>
      <div className="flex flex-wrap items-center gap-1">
        <Badge color={state.color}>{state.label}</Badge>
        {attempt?.number > 1 && <Badge color="gray">Remedial {attempt.number - 1}</Badge>}
        {attempt?.violation_count > 0 && (
          <Badge color="red">Keluar {attempt.violation_count}×</Badge>
        )}
        {attempt?.extra_minutes > 0 && <Badge color="gray">+{attempt.extra_minutes} mnt</Badge>}
        {lockDevice && attempt?.status === 'in_progress' && attempt.other_device_at && (
          <Badge color="red">
            Perangkat lain mencoba{' '}
            {new Date(attempt.other_device_at).toLocaleTimeString('id-ID', {
              hour: '2-digit',
              minute: '2-digit',
            })}
          </Badge>
        )}
      </div>
      {attempt && (
        <>
          <ProgressBar
            value={attempt.answered}
            max={attempt.question_count}
            label={`${attempt.answered}/${attempt.question_count} dijawab${
              attempt.flagged ? ` · ${attempt.flagged} ragu-ragu` : ''
            }`}
          />
          {attempt.status === 'in_progress' && (
            <div className="flex items-center justify-between text-xs text-slate-500">
              <span className="flex items-center gap-1">
                {attempt.online ? (
                  <Wifi className="size-3.5 text-brand-600" aria-hidden="true" />
                ) : (
                  <WifiOff className="size-3.5 text-amber-600" aria-hidden="true" />
                )}
                {lastSeenText(attempt.last_seen_at, now)}
              </span>
              <span
                className={`flex items-center gap-1 font-semibold tabular-nums ${
                  remaining ? 'text-slate-700' : 'text-red-600'
                }`}
              >
                <Timer className="size-3.5" aria-hidden="true" />
                {remaining ?? 'habis'}
              </span>
            </div>
          )}
        </>
      )}
    </div>
  )
}

// Judul asesmen untuk halaman Pengawasan Ujian (di halaman editor judul sudah ada di atas tab).
function ProctorHeader({ info }) {
  return (
    <PageHeader
      title={info.title}
      description={`${info.subject_name} · ${info.classroom_name} · tenggat ${formatDate(info.due_at)}${
        info.duration_minutes ? ` · ${info.duration_minutes} menit` : ''
      }${info.lock_device ? ' · kunci satu perangkat' : ''}`}
    />
  )
}

/**
 * Panel pengawas ujian: keadaan setiap siswa (dibaca ulang berkala) + tambah waktu, buka kembali,
 * ulang dari awal. Aturan di backend apps/assessments/proctoring.py.
 */
export default function ProctorTab({ assessment, withHeader = false }) {
  const [data, setData] = useState(null)
  const [error, setError] = useState('')
  const [updatedAt, setUpdatedAt] = useState(null)
  const [now, setNow] = useState(() => Date.now())
  const [filter, setFilter] = useState('all')
  const [search, setSearch] = useState('')
  const [dialog, setDialog] = useState(null) // { action, students }
  const [notice, setNotice] = useState('')
  const offsetRef = useRef(0) // selisih jam server - jam komputer ini

  const load = useCallback(async () => {
    try {
      const res = await assessmentsApi.monitor(assessment.id)
      offsetRef.current = new Date(res.server_time).getTime() - Date.now()
      setData(res)
      setError('')
      setUpdatedAt(new Date())
    } catch {
      setError('Gagal memuat keadaan siswa. Dicoba lagi otomatis.')
    }
  }, [assessment.id])

  useEffect(() => {
    const first = setTimeout(load, 0)
    const refresh = setInterval(() => {
      if (!document.hidden) load()
    }, REFRESH_MS)
    const tick = setInterval(() => setNow(Date.now() + offsetRef.current), 1000)
    return () => {
      clearTimeout(first)
      clearInterval(refresh)
      clearInterval(tick)
    }
  }, [load])

  if (!data) {
    return error ? (
      <Alert type="error">{error}</Alert>
    ) : (
      <div className="py-10 text-center text-brand-600">
        <Spinner />
      </div>
    )
  }

  const rows = data.rows
  const counts = countStates(rows, now)
  const shown = filterRows(rows, filter, search, now)
  const working = rows
    .filter((row) => row.attempt?.status === 'in_progress')
    .map((row) => row.student)

  return (
    <>
      {withHeader && <ProctorHeader info={data.assessment} />}
      {!data.assessment.is_published && (
        <Alert type="info" className="mb-3">
          Asesmen masih draf: siswa belum bisa mengerjakan.
        </Alert>
      )}
      <Alert type="error" className="mb-3">
        {error}
      </Alert>
      <Alert type="success" className="mb-3">
        {notice}
      </Alert>
      <div className="mb-3 flex flex-wrap items-center gap-2">
        {PROCTOR_FILTERS.map((item) => (
          <button
            key={item.id}
            type="button"
            onClick={() => setFilter(item.id)}
            aria-pressed={filter === item.id}
            className={`rounded-full px-3 py-1 text-sm font-medium ring-1 ${
              filter === item.id
                ? 'bg-brand-600 text-white ring-brand-600'
                : 'bg-white text-slate-700 ring-slate-300 hover:bg-slate-50'
            }`}
          >
            {item.label} <span className="tabular-nums opacity-80">{counts[item.id]}</span>
          </button>
        ))}
      </div>
      <div className="mb-4 flex flex-wrap items-center gap-2">
        <label className="relative min-w-48 flex-1">
          <span className="sr-only">Cari siswa</span>
          <Search
            className="pointer-events-none absolute top-1/2 left-3 size-4 -translate-y-1/2 text-slate-400"
            aria-hidden="true"
          />
          <input
            type="search"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Cari nama / NIS"
            className={`${inputClass} pl-9 ring-slate-300`}
          />
        </label>
        <Button
          variant="secondary"
          disabled={!working.length}
          onClick={() => setDialog({ action: 'add_time', students: working })}
        >
          <AlarmClockPlus className="size-4" aria-hidden="true" />
          Tambah Waktu Semua ({working.length})
        </Button>
        <span className="text-xs text-slate-500">
          Diperbarui otomatis tiap 10 detik
          {updatedAt && ` · ${updatedAt.toLocaleTimeString('id-ID')}`}
        </span>
      </div>
      {shown.length ? (
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4">
          {shown.map((row) => (
            <StudentTile
              key={row.student.id}
              row={row}
              now={now}
              lockDevice={data.assessment.lock_device}
              onAction={(action, students) => setDialog({ action, students })}
            />
          ))}
        </div>
      ) : (
        <EmptyState
          title={rows.length ? 'Tidak ada siswa di penyaring ini' : 'Belum ada siswa di kelas ini'}
        />
      )}
      <p className="mt-4 text-xs text-slate-500">
        "Tidak terhubung" = perangkat siswa tidak menghubungi server lebih dari 1 menit (internet
        putus, layar terkunci, atau browser ditutup). Jawaban yang sudah tersimpan tetap aman.
      </p>
      {dialog && (
        <ActionModal
          assessment={assessment}
          action={dialog.action}
          students={dialog.students}
          onClose={() => setDialog(null)}
          onDone={(detail) => {
            setDialog(null)
            setNotice(detail)
            load()
          }}
        />
      )}
    </>
  )
}
