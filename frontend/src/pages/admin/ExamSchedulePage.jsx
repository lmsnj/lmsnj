import {
  AlarmClock,
  BookOpenCheck,
  CalendarCheck2,
  CalendarClock,
  ClipboardCheck,
  FileSpreadsheet,
  Search,
  Settings2,
  Undo2,
  X,
} from 'lucide-react'
import { useEffect, useMemo, useRef, useState } from 'react'
import { Link } from 'react-router-dom'
import { assessmentsApi } from '../../api/assessments'
import Alert from '../../components/Alert'
import Badge from '../../components/Badge'
import EmptyState from '../../components/EmptyState'
import CalendarView from '../../components/examSchedule/CalendarView'
import ExamDetailModal from '../../components/examSchedule/ExamDetailModal'
import ListView from '../../components/examSchedule/ListView'
import NextSteps from '../../components/examSchedule/NextSteps'
import ScheduleModal from '../../components/examSchedule/ScheduleModal'
import ImportExcelModal from '../../components/ImportExcelModal'
import Modal from '../../components/Modal'
import PageHero, { HeroButton } from '../../components/PageHero'
import SelectField from '../../components/SelectField'
import Spinner from '../../components/Spinner'
import useAuth from '../../hooks/useAuth'
import useFetch from '../../hooks/useFetch'
import useGrades from '../../hooks/useGrades'
import useSetting from '../../hooks/useSetting'
import { useTabs } from '../../hooks/useTabs'
import { ALL } from '../../utils/academic'
import { isAdminRole } from '../../utils/constants'
import { getErrorMessage } from '../../utils/errors'
import { titlePrefixes, undoRequests } from '../../utils/examCalendar'
import { EMPTY_SCHEDULE_FILTERS, filterSchedule, subjectNames } from '../../utils/examSchedule'
import { relativeLabel, sortBySchedule } from '../../utils/sasSchedule'
import ExamCommitteePanel from './ExamCommitteePanel'
import ExamReadinessPanel from './ExamReadinessPanel'
import ExamSettingsPanel from './ExamSettingsPanel'

const TABS = [
  { id: 'kalender', label: 'Kalender' },
  { id: 'daftar', label: 'Daftar' },
  { id: 'kesiapan', label: 'Kesiapan' },
  { id: 'aturan', label: 'Aturan & Panitia' },
]

const pill = (active) =>
  `shrink-0 rounded-full px-3.5 py-1.5 text-sm font-semibold transition focus-visible:outline-2 focus-visible:outline-offset-1 focus-visible:outline-brand-600 ${
    active
      ? 'bg-brand-600 text-white'
      : 'bg-white text-slate-700 ring-1 ring-slate-300 hover:bg-brand-50'
  }`

/** Jam sekarang, disegarkan tiap 30 detik agar status "Berlangsung" ikut berubah. */
function useNow() {
  const [now, setNow] = useState(() => Date.now())
  useEffect(() => {
    const timer = setInterval(() => setNow(Date.now()), 30_000)
    return () => clearInterval(timer)
  }, [])
  return now
}

/** Hasil tindakan terakhir, melayang di bawah; jadwal bisa dikembalikan lewat "Urungkan". */
function Toast({ toast, busy, onUndo, onClose }) {
  return (
    <div
      role={toast.type === 'success' ? 'status' : 'alert'}
      className={`fixed inset-x-4 bottom-4 z-40 mx-auto flex max-w-xl items-center gap-3 rounded-2xl p-4 text-sm font-semibold text-white shadow-2xl motion-safe:animate-menu-in ${
        { success: 'bg-ok-700', warning: 'bg-amber-800', error: 'bg-red-700' }[toast.type]
      }`}
    >
      <p className="max-h-40 flex-1 overflow-y-auto">{toast.text}</p>
      {toast.undo?.length > 0 && (
        <button
          type="button"
          onClick={onUndo}
          disabled={busy}
          className="inline-flex shrink-0 items-center gap-1.5 rounded-lg bg-white/20 px-3 py-1.5 hover:bg-white/30 focus-visible:outline-2 focus-visible:outline-white disabled:opacity-60"
        >
          <Undo2 className="size-4" aria-hidden="true" /> Urungkan
        </button>
      )}
      <button
        type="button"
        onClick={onClose}
        aria-label="Tutup pemberitahuan"
        className="shrink-0 rounded p-1 hover:bg-white/20 focus-visible:outline-2 focus-visible:outline-white"
      >
        <X className="size-5" aria-hidden="true" />
      </button>
    </div>
  )
}

/**
 * Jadwal Ujian (admin & guru panitia). Tab Kalender untuk memahami & memindahkan jadwal, tab Daftar untuk
 * mengubah banyak asesmen sekaligus. Semua perubahan jadwal lewat satu dialog (ScheduleModal).
 */
export default function ExamSchedulePage() {
  const assessments = useFetch(assessmentsApi.list, { ...ALL, ordering: 'due_at', committee: 1 })
  const { grades } = useGrades()
  const { user } = useAuth()
  const isAdmin = isAdminRole(user.role)
  const mustSchedule = useSetting('ujian.wajib_jadwal')
  const sameDay = useSetting('ujian.satu_hari')
  const publisher = useSetting('ujian.penerbit')
  const now = useNow()

  const [tab, tabBar, selectTab] = useTabs(TABS)
  const [filters, setFilters] = useState(EMPTY_SCHEDULE_FILTERS)
  const [selected, setSelected] = useState(() => new Set())
  const [dialog, setDialog] = useState(null) // { type: schedule | detail | settings | import, ... }
  const [readinessDate, setReadinessDate] = useState()
  const [toast, setToast] = useState(null)
  const [busy, setBusy] = useState(false)
  const content = useRef(null)

  const all = useMemo(() => assessments.data?.results ?? [], [assessments.data])
  // Status hanya menyaring tab Daftar; kalender selalu memperlihatkan keadaan utuh.
  const scoped = useMemo(() => filterSchedule(all, { ...filters, status: '' }), [all, filters])
  const shown = filterSchedule(scoped, { ...EMPTY_SCHEDULE_FILTERS, status: filters.status })
  const selectedItems = all.filter((a) => selected.has(a.id))
  const prefixes = titlePrefixes(all)
  const upcoming = sortBySchedule(
    scoped.filter((a) => a.is_published && a.opens_at && new Date(a.opens_at) > now),
  )[0]

  const setFilter = (changes) => setFilters((prev) => ({ ...prev, ...changes }))
  const toggle = (ids) =>
    setSelected((prev) => {
      const next = new Set(prev)
      for (const id of ids) if (!next.delete(id)) next.add(id)
      return next
    })

  // Pesan berhasil hilang sendiri; kesalahan tetap sampai ditutup agar sempat dibaca.
  useEffect(() => {
    if (toast?.type !== 'success') return
    const timer = setTimeout(() => setToast(null), 12_000)
    return () => clearTimeout(timer)
  }, [toast])

  const run = async (task) => {
    setBusy(true)
    try {
      setToast({ type: 'success', ...(await task()) })
      setDialog(null)
      setSelected(new Set())
    } catch (error) {
      setDialog(null)
      setToast({ type: 'error', text: getErrorMessage(error) })
    } finally {
      setBusy(false)
      assessments.reload()
    }
  }
  const publish = (items, value) =>
    run(async () => {
      const { updated } = await assessmentsApi.publish(
        items.map((a) => a.id),
        value,
      )
      return {
        text: value
          ? `${updated} asesmen diterbitkan. Siswa bisa mengerjakan sesuai jam dibuka.`
          : `${updated} asesmen dijadikan draf dan tidak terlihat oleh siswa.`,
      }
    })
  const release = (items) =>
    run(async () => {
      const { updated } = await assessmentsApi.schedule({
        assessments: items.map((a) => a.id),
        release: true,
      })
      return { text: `${updated} asesmen diserahkan ke guru. Jadwalnya tidak berubah.` }
    })
  const undo = () =>
    run(async () => {
      // Tarik dulu yang baru diterbitkan: tanpa jam dibuka, siswa bisa langsung mengerjakannya.
      if (toast.published?.length) await assessmentsApi.publish(toast.published, false)
      for (const { schedule, release: giveBack } of toast.undo) {
        await assessmentsApi.schedule(schedule)
        if (giveBack)
          await assessmentsApi.schedule({ assessments: schedule.assessments, release: true })
      }
      return { text: 'Jadwal dikembalikan seperti semula.' }
    })
  const saved = (items, text, { type = 'success', published } = {}) => {
    setDialog(null)
    setSelected(new Set())
    setToast({ type, text, published, undo: undoRequests(items, Date.now()) })
    assessments.reload()
  }

  const openSchedule = (items, date) => setDialog({ type: 'schedule', items, date })
  const openSettings = (items) => setDialog({ type: 'settings', ids: items.map((a) => a.id) })

  return (
    <div className="space-y-5">
      <PageHero
        title="Jadwal Ujian"
        description="Seret ujian ke harinya, pilih jam, lalu terbitkan. Siswa baru bisa menekan Mulai setelah jam dibuka."
        icons={[CalendarCheck2, AlarmClock, BookOpenCheck, ClipboardCheck, FileSpreadsheet]}
        centerIcon={CalendarClock}
        actions={
          <HeroButton icon={FileSpreadsheet} onClick={() => setDialog({ type: 'import' })}>
            Impor Excel
          </HeroButton>
        }
        stats={
          upcoming
            ? [
                {
                  icon: AlarmClock,
                  content: (
                    <>
                      Ujian berikutnya: <strong>{upcoming.subject_name}</strong>{' '}
                      {upcoming.classroom_name}, {relativeLabel(upcoming, now).toLowerCase()}
                    </>
                  ),
                },
              ]
            : []
        }
      />
      <Alert type="error">{assessments.error}</Alert>

      {assessments.loading && !assessments.data ? (
        <div className="py-10 text-center text-brand-600">
          <Spinner />
        </div>
      ) : all.length === 0 && !assessments.error ? (
        <EmptyState title="Belum ada ujian yang bisa dijadwalkan">
          <p className="mt-1 text-sm text-slate-500">
            Ujian muncul di sini setelah guru mapel membuat asesmen di kelasnya.
          </p>
        </EmptyState>
      ) : (
        <NextSteps
          list={scoped}
          active={tab === 'daftar' ? filters.status : ''}
          onPick={(status) => {
            setFilter({ status: tab === 'daftar' && filters.status === status ? '' : status })
            selectTab('daftar')
            content.current?.scrollIntoView({ behavior: 'smooth', block: 'start' })
          }}
        />
      )}
      <div ref={content} className="scroll-mt-20">
        {tabBar}
        {(tab === 'kalender' || tab === 'daftar') && all.length > 0 && (
          <section aria-label="Penyaring" className="mb-4 space-y-3">
            <div className="flex flex-wrap items-center gap-2">
              <label className="flex min-w-0 flex-1 basis-56 items-center gap-2 rounded-lg bg-white px-3 ring-1 ring-slate-300 focus-within:ring-2 focus-within:ring-brand-600">
                <Search className="size-4 shrink-0 text-slate-500" aria-hidden="true" />
                <input
                  type="search"
                  value={filters.search}
                  onChange={(event) => setFilter({ search: event.target.value })}
                  placeholder="Cari judul atau kelas"
                  aria-label="Cari judul atau kelas"
                  className="min-w-0 flex-1 border-0 bg-transparent py-2 text-base text-slate-900 placeholder:text-slate-500 focus:ring-0 focus:outline-none sm:text-sm"
                />
              </label>
              <SelectField
                aria-label="Mata pelajaran"
                className="basis-52"
                value={filters.subject}
                onChange={(event) => setFilter({ subject: event.target.value })}
                options={[
                  { value: '', label: 'Semua mapel' },
                  ...subjectNames(all).map((name) => ({ value: name, label: name })),
                ]}
              />
              {tab === 'daftar' && (
                <SelectField
                  aria-label="Status"
                  className="basis-48"
                  value={filters.status}
                  onChange={(event) => setFilter({ status: event.target.value })}
                  options={[
                    { value: '', label: 'Semua status' },
                    { value: 'draft', label: 'Draf' },
                    { value: 'published', label: 'Terbit' },
                    { value: 'unscheduled', label: 'Terbuka tanpa jadwal' },
                    { value: 'noSchedule', label: 'Belum dijadwalkan' },
                    { value: 'noQuestions', label: 'Belum ada soal' },
                    { value: 'toPublish', label: 'Siap diterbitkan' },
                  ]}
                />
              )}
            </div>
            <div className="flex gap-2 overflow-x-auto p-0.5">
              {prefixes.map((word) => (
                <button
                  key={word}
                  type="button"
                  aria-pressed={filters.search === word}
                  onClick={() => setFilter({ search: filters.search === word ? '' : word })}
                  className={pill(filters.search === word)}
                >
                  {word}
                </button>
              ))}
              {prefixes.length > 0 && (
                <span className="my-1 w-px shrink-0 bg-slate-300" aria-hidden="true" />
              )}
              {grades.map((grade) => (
                <button
                  key={grade}
                  type="button"
                  aria-pressed={filters.grade === grade}
                  onClick={() => setFilter({ grade: filters.grade === grade ? '' : grade })}
                  className={pill(filters.grade === grade)}
                >
                  Kelas {grade}
                </button>
              ))}
              {Object.values(filters).some(Boolean) && (
                <button
                  type="button"
                  onClick={() => setFilters(EMPTY_SCHEDULE_FILTERS)}
                  className="shrink-0 px-2 text-sm font-semibold text-brand-700 hover:underline focus-visible:outline-2 focus-visible:outline-brand-600"
                >
                  Hapus penyaring
                </button>
              )}
            </div>
          </section>
        )}

        {tab === 'kalender' && all.length > 0 && (
          <CalendarView
            list={scoped}
            all={all}
            now={now}
            onOpen={(group) => setDialog({ type: 'detail', group })}
            onSchedule={openSchedule}
            onReadiness={(date) => {
              setReadinessDate(date)
              selectTab('kesiapan')
            }}
          />
        )}
        {tab === 'daftar' && all.length > 0 && (
          <ListView
            list={shown}
            selectedItems={selectedItems}
            onToggle={toggle}
            onClear={() => setSelected(new Set())}
            now={now}
            busy={busy}
            onSchedule={openSchedule}
            onSettings={openSettings}
            onPublish={publish}
            onRelease={release}
          />
        )}
        {tab === 'kesiapan' && <ExamReadinessPanel initialDate={readinessDate} />}
        {tab === 'aturan' && (
          <div className="space-y-4">
            <section className="rounded-2xl bg-white p-5 shadow-sm ring-1 ring-slate-200">
              <h2 className="mb-3 flex items-center gap-2 font-bold text-slate-900">
                <Settings2 className="size-5 text-brand-600" aria-hidden="true" /> Aturan sekolah
              </h2>
              <dl className="divide-y divide-slate-100 text-sm">
                {[
                  ['Wajib dijadwalkan sebelum terbit', mustSchedule ? 'Ya' : 'Tidak', mustSchedule],
                  ['Hanya dikerjakan di hari jadwalnya', sameDay ? 'Ya' : 'Tidak', sameDay],
                  [
                    'Yang menerbitkan ujian',
                    publisher === 'panitia' ? 'Hanya panitia/admin' : 'Guru mapel',
                    publisher === 'panitia',
                  ],
                  ['Info ujian yang dijadwalkan di sini', 'Terkunci bagi guru', true],
                ].map(([label, value, on]) => (
                  <div key={label} className="flex items-center justify-between gap-3 py-2.5">
                    <dt className="text-slate-700">{label}</dt>
                    <dd>
                      <Badge color={on ? 'green' : 'gray'}>{value}</Badge>
                    </dd>
                  </div>
                ))}
              </dl>
              {isAdmin && (
                <Link
                  to="/admin/pengaturan-pembelajaran"
                  className="mt-3 inline-block text-sm font-semibold text-brand-700 hover:underline"
                >
                  Ubah di Pengaturan Pembelajaran (tab Jadwal Ujian)
                </Link>
              )}
            </section>
            {isAdmin && <ExamCommitteePanel />}
          </div>
        )}
      </div>

      {dialog?.type === 'schedule' && (
        <ScheduleModal
          items={dialog.items}
          date={dialog.date}
          all={all}
          now={now}
          onClose={() => setDialog(null)}
          onSaved={saved}
        />
      )}
      {dialog?.type === 'detail' && (
        <ExamDetailModal
          group={dialog.group}
          now={now}
          base={isAdmin ? '/admin' : '/guru'}
          busy={busy}
          onClose={() => setDialog(null)}
          onSchedule={openSchedule}
          onSettings={openSettings}
          onPublish={publish}
        />
      )}
      {dialog?.type === 'settings' && (
        <Modal open title="Pengaturan ujian" size="lg" onClose={() => setDialog(null)}>
          <ExamSettingsPanel selectedIds={dialog.ids} onSaved={assessments.reload} />
        </Modal>
      )}
      {dialog?.type === 'import' && (
        <ImportExcelModal
          kind="assessments/schedule"
          title="Impor Jadwal Ujian dari Excel"
          description="1) Unduh template: berisi semua asesmen sekolah ini lengkap dengan jadwal dan seluruh pengaturan Info Asesmen (KKM, remedial, kumpul otomatis, acak soal, kunci perangkat, kartu ujian, pengawas, dll.). 2) Di Excel, ubah yang perlu; kolom bertanda ▼ dipilih dari daftar (klik sel lalu tanda panah). Sel kosong = tidak diubah. 3) Simpan, lalu pilih file di bawah: langsung diperiksa dengan aturan yang sama dengan form. 4) Jika semua Siap, tekan Impor. Asesmen yang diubah lewat file ini terkunci bagi guru."
          templateName="Template Jadwal Ujian.xlsx"
          columns={[
            { key: 'classroom', header: 'Kelas' },
            { key: 'title', header: 'Asesmen' },
            { key: 'changes', header: 'Perubahan' },
          ]}
          onClose={() => setDialog(null)}
          onImported={(count) => {
            setDialog(null)
            setToast({ type: 'success', text: `Jadwal ${count} asesmen diimpor dari Excel.` })
            assessments.reload()
          }}
        />
      )}
      {toast && <Toast toast={toast} busy={busy} onUndo={undo} onClose={() => setToast(null)} />}
    </div>
  )
}
