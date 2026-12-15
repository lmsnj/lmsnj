import {
  CalendarClock,
  Eye,
  EyeOff,
  FileSpreadsheet,
  Pencil,
  Settings2,
  TriangleAlert,
} from 'lucide-react'
import { useRef, useState } from 'react'
import { Link } from 'react-router-dom'
import { assessmentsApi } from '../../api/assessments'
import Alert from '../../components/Alert'
import Badge from '../../components/Badge'
import Button from '../../components/Button'
import EmptyState from '../../components/EmptyState'
import ExamCommitteePanel from './ExamCommitteePanel'
import ExamReadinessPanel from './ExamReadinessPanel'
import ExamSettingsPanel from './ExamSettingsPanel'
import ImportExcelModal from '../../components/ImportExcelModal'
import PageHeader from '../../components/PageHeader'
import SelectField from '../../components/SelectField'
import Spinner from '../../components/Spinner'
import TextField from '../../components/TextField'
import useAuth from '../../hooks/useAuth'
import useFetch from '../../hooks/useFetch'
import useFormSubmit from '../../hooks/useFormSubmit'
import useGrades from '../../hooks/useGrades'
import useSetting from '../../hooks/useSetting'
import { ALL } from '../../utils/academic'
import {
  EMPTY_SCHEDULE_FILTERS,
  EMPTY_SCHEDULE_FORM,
  formFromAssessment,
  filterSchedule,
  hasScheduleChange,
  isOpenWithoutSchedule,
  schedulePayload,
  scheduleSummary,
  settingsSummary,
  subjectNames,
} from '../../utils/examSchedule'
import { isAdminRole } from '../../utils/constants'
import { getErrorMessage } from '../../utils/errors'
import { formatDate } from '../../utils/media'
import { fromDatetimeLocal, toDatetimeLocal } from '../../utils/tasks'

/**
 * Jadwal Ujian (admin = panitia): atur jam dibuka, tenggat, dan durasi banyak asesmen sekaligus,
 * mis. semua SAS Matematika kelas X dibuka Senin 07.30. Guru tetap bisa mengubahnya di form asesmen.
 */
export default function ExamSchedulePage() {
  const assessments = useFetch(assessmentsApi.list, { ...ALL, ordering: 'due_at', committee: 1 })
  const { grades } = useGrades()
  const { user } = useAuth()
  const isAdmin = isAdminRole(user.role)
  const [filters, setFilters] = useState(EMPTY_SCHEDULE_FILTERS)
  const [selected, setSelected] = useState(() => new Set())
  const [form, setForm] = useState(EMPTY_SCHEDULE_FORM)
  const mustSchedule = useSetting('ujian.wajib_jadwal')
  const sameDay = useSetting('ujian.satu_hari')
  const publisher = useSetting('ujian.penerbit')
  const formRef = useRef(null)
  const [importing, setImporting] = useState(false)
  const [importNotice, setImportNotice] = useState('')
  const [publishing, setPublishing] = useState(null) // true = menerbitkan, false = menarik
  const [publishNotice, setPublishNotice] = useState(null)
  const [message, setMessage] = useState('')

  const all = assessments.data?.results ?? []
  const shown = filterSchedule(all, filters)
  const unscheduled = all.filter(isOpenWithoutSchedule)
  const allShownSelected = shown.length > 0 && shown.every((a) => selected.has(a.id))

  const setFilter = (name) => (event) => setFilters({ ...filters, [name]: event.target.value })
  const toggle = (id) => {
    const next = new Set(selected)
    if (next.has(id)) next.delete(id)
    else next.add(id)
    setSelected(next)
  }
  const toggleShown = () => {
    const next = new Set(selected)
    shown.forEach((a) => (allShownSelected ? next.delete(a.id) : next.add(a.id)))
    setSelected(next)
  }

  const changePublished = async (publish) => {
    setPublishing(publish)
    setPublishNotice(null)
    try {
      const result = await assessmentsApi.publish([...selected], publish)
      setPublishNotice({
        type: 'success',
        text: publish
          ? `${result.updated} asesmen diterbitkan. Siswa bisa melihatnya; mulai mengerjakan sesuai jam dibuka.`
          : `${result.updated} asesmen dijadikan draf dan tidak terlihat oleh siswa.`,
      })
      assessments.reload()
    } catch (err) {
      setPublishNotice({ type: 'error', text: getErrorMessage(err) })
    } finally {
      setPublishing(null)
    }
  }

  const releaseToTeachers = async () => {
    setMessage('')
    try {
      const result = await assessmentsApi.schedule({ assessments: [...selected], release: true })
      setMessage(`Jadwal ${result.updated} asesmen diserahkan ke guru (bisa diubah di form guru).`)
      assessments.reload()
    } catch (err) {
      setPublishNotice({ type: 'error', text: getErrorMessage(err) })
    }
  }

  const { submit, submitting, errors, generalError } = useFormSubmit(async () => {
    setMessage('')
    const result = await assessmentsApi.schedule(
      schedulePayload([...selected], form, fromDatetimeLocal),
    )
    setMessage(`Jadwal ${result.updated} asesmen berhasil disimpan.`)
    // Jam & mode dipertahankan agar hari berikutnya cukup mengganti tanggal.
    setForm({
      ...form,
      date: '',
      opens_at: '',
      due_at: '',
      duration_minutes: '',
      clearOpens: false,
    })
    setSelected(new Set())
    assessments.reload()
  })
  // Tombol "Ubah" per baris: pilih asesmen itu saja, isi form dengan jadwalnya, lalu bawa ke isian.
  const editOne = (assessment) => {
    setSelected(new Set([assessment.id]))
    setForm(formFromAssessment(assessment, toDatetimeLocal))
    setMessage('')
    formRef.current?.scrollIntoView({ behavior: 'smooth', block: 'start' })
    formRef.current?.querySelector('input[name="date"], input[name="opens_at"]')?.focus({
      preventScroll: true,
    })
  }
  const handleChange = (event) => {
    const { name, value, type, checked } = event.target
    setForm({ ...form, [name]: type === 'checkbox' ? checked : value })
  }

  return (
    <>
      <PageHeader
        title="Jadwal Ujian"
        description="Atur kapan asesmen (mis. SAS) mulai bisa dikerjakan siswa, tenggat, dan durasinya untuk banyak kelas sekaligus. Siswa baru bisa menekan Mulai setelah jam dibuka."
        actions={
          <Button variant="secondary" onClick={() => setImporting(true)}>
            <FileSpreadsheet className="size-4" aria-hidden="true" />
            Impor Excel
          </Button>
        }
      />
      <Alert type="error">{assessments.error}</Alert>
      {importNotice && (
        <Alert type="success" className="mb-4">
          {importNotice}
        </Alert>
      )}
      {importing && (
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
          onClose={() => setImporting(false)}
          onImported={(count) => {
            setImporting(false)
            setImportNotice(`Jadwal ${count} asesmen berhasil diimpor dari Excel.`)
            assessments.reload()
          }}
        />
      )}
      {unscheduled.length > 0 && (
        <div className="mb-4 flex flex-wrap items-center gap-3 rounded-xl bg-amber-50 p-4 text-sm text-amber-900 ring-1 ring-amber-200">
          <TriangleAlert className="size-5 shrink-0" aria-hidden="true" />
          <p className="min-w-0 flex-1">
            <strong>{unscheduled.length} asesmen sudah terbit tanpa jam dibuka</strong>, jadi siswa
            bisa mengerjakannya sekarang juga. Pilih semuanya, lalu isi jadwal (atau tekan Jadikan
            Draf) di bawah.
          </p>
          <Button
            size="sm"
            variant="secondary"
            onClick={() => {
              setFilters({ ...EMPTY_SCHEDULE_FILTERS, status: 'unscheduled' })
              setSelected(new Set(unscheduled.map((a) => a.id)))
              // Daftar & isian jadwal ada di bawah: bawa panitia langsung ke isian tanggal.
              formRef.current?.scrollIntoView({ behavior: 'smooth', block: 'start' })
              formRef.current?.querySelector('input[name="date"], input[name="opens_at"]')?.focus({
                preventScroll: true,
              })
            }}
          >
            {unscheduled.every((a) => selected.has(a.id))
              ? `${unscheduled.length} sudah dipilih — isi jadwal di bawah`
              : 'Tampilkan & pilih semuanya'}
          </Button>
        </div>
      )}
      <p className="mb-4 flex flex-wrap items-center gap-x-2 gap-y-1 text-sm text-slate-600">
        <Settings2 className="size-4 text-slate-400" aria-hidden="true" />
        Aturan sekolah: wajib dijadwalkan sebelum terbit{' '}
        <Badge color={mustSchedule ? 'green' : 'gray'}>{mustSchedule ? 'Ya' : 'Tidak'}</Badge>·
        hanya dikerjakan di hari jadwalnya{' '}
        <Badge color={sameDay ? 'green' : 'gray'}>{sameDay ? 'Ya' : 'Tidak'}</Badge>· yang
        menerbitkan{' '}
        <Badge color={publisher === 'panitia' ? 'green' : 'gray'}>
          {publisher === 'panitia' ? 'Hanya panitia/admin' : 'Guru mapel'}
        </Badge>
        {isAdmin && (
          <Link to="/admin/pengaturan-pembelajaran" className="text-brand-700 hover:underline">
            Ubah di Pengaturan Pembelajaran (tab Jadwal Ujian)
          </Link>
        )}
      </p>

      <ExamReadinessPanel />

      <section className="mb-4 grid gap-3 rounded-xl bg-white p-4 shadow-sm ring-1 ring-slate-200 sm:grid-cols-2 lg:grid-cols-5">
        <TextField
          label="Cari judul / kelas"
          type="search"
          value={filters.search}
          onChange={setFilter('search')}
          placeholder="mis. SAS"
        />
        <SelectField
          label="Tingkat"
          value={filters.grade}
          onChange={setFilter('grade')}
          options={[
            { value: '', label: 'Semua tingkat' },
            ...grades.map((g) => ({ value: g, label: g })),
          ]}
        />
        <SelectField
          label="Mata pelajaran"
          value={filters.subject}
          onChange={setFilter('subject')}
          options={[
            { value: '', label: 'Semua mapel' },
            ...subjectNames(all).map((name) => ({ value: name, label: name })),
          ]}
        />
        <SelectField
          label="Status"
          value={filters.status}
          onChange={setFilter('status')}
          options={[
            { value: '', label: 'Draf & terbit' },
            { value: 'draft', label: 'Draf' },
            { value: 'published', label: 'Terbit' },
            { value: 'unscheduled', label: 'Terbit tanpa jadwal (terbuka)' },
          ]}
        />
        <SelectField
          label="Soal"
          value={filters.questions}
          onChange={setFilter('questions')}
          options={[
            { value: '', label: 'Semua' },
            { value: 'with', label: 'Sudah ada soal' },
            { value: 'without', label: 'Belum ada soal' },
          ]}
        />
      </section>

      <form
        ref={formRef}
        onSubmit={submit}
        className="mb-4 space-y-3 rounded-xl bg-brand-50 p-4 ring-1 ring-brand-100"
      >
        <h2 className="flex items-center gap-2 font-semibold text-brand-900">
          <CalendarClock className="size-5" aria-hidden="true" />
          Atur jadwal untuk {selected.size} asesmen terpilih
        </h2>
        <div className="flex flex-wrap gap-4 text-sm text-slate-700">
          {[
            ['day', 'Satu hari (tanggal + jam mulai & selesai)'],
            ['free', 'Bebas (jam dibuka & tenggat sendiri)'],
          ].map(([value, label]) => (
            <label key={value} className="flex items-center gap-2">
              <input
                type="radio"
                name="mode"
                value={value}
                checked={form.mode === value}
                onChange={handleChange}
                className="size-4 text-brand-600"
              />
              {label}
            </label>
          ))}
        </div>
        {form.mode === 'day' ? (
          <div className="grid gap-3 sm:grid-cols-4">
            <TextField
              label="Tanggal ujian"
              name="date"
              type="date"
              value={form.date}
              onChange={handleChange}
              error={errors.opens_at}
            />
            <TextField
              label="Jam mulai"
              name="start"
              type="time"
              value={form.start}
              onChange={handleChange}
            />
            <TextField
              label="Jam selesai (tenggat)"
              name="end"
              type="time"
              value={form.end}
              onChange={handleChange}
              error={errors.due_at}
            />
            <TextField
              label="Durasi (menit)"
              name="duration_minutes"
              type="number"
              min={5}
              max={300}
              value={form.duration_minutes}
              onChange={handleChange}
              error={errors.duration_minutes}
              hint="Kosong = tidak diubah"
            />
          </div>
        ) : (
          <>
            <div className="grid gap-3 sm:grid-cols-3">
              <TextField
                label="Dibuka mulai"
                name="opens_at"
                type="datetime-local"
                value={form.opens_at}
                onChange={handleChange}
                error={errors.opens_at}
                disabled={form.clearOpens}
              />
              <TextField
                label="Tenggat"
                name="due_at"
                type="datetime-local"
                value={form.due_at}
                onChange={handleChange}
                error={errors.due_at}
              />
              <TextField
                label="Durasi (menit)"
                name="duration_minutes"
                type="number"
                min={5}
                max={300}
                value={form.duration_minutes}
                onChange={handleChange}
                error={errors.duration_minutes}
              />
            </div>
            <label className="flex items-center gap-2 text-sm text-slate-700">
              <input
                type="checkbox"
                name="clearOpens"
                checked={form.clearOpens}
                onChange={handleChange}
                className="size-4 rounded border-slate-300"
              />
              Hapus jam dibuka (siswa langsung bisa mengerjakan begitu asesmen terbit)
            </label>
          </>
        )}
        {scheduleSummary(form) && (
          <p className="text-sm font-medium text-brand-900">{scheduleSummary(form)}</p>
        )}
        <p className="text-xs text-slate-600">
          Siswa yang mulai mendekati jam selesai hanya punya waktu sampai jam selesai; pengawas bisa
          menambah waktu. Isian yang dikosongkan tidak diubah. Mengubah durasi juga berlaku bagi
          siswa yang sedang mengerjakan.
        </p>
        <Alert type="error">{generalError || errors.detail || errors.assessments}</Alert>
        <Alert type="success">{message}</Alert>
        <Button
          type="submit"
          loading={submitting}
          disabled={!selected.size || !hasScheduleChange(form)}
        >
          Terapkan ke {selected.size} asesmen
        </Button>
        <Button
          variant="secondary"
          className="ml-2"
          onClick={releaseToTeachers}
          disabled={!selected.size || submitting}
        >
          Serahkan jadwal ke guru
        </Button>
        <p className="text-xs text-slate-600">
          Asesmen yang dijadwalkan di sini terkunci bagi guru: info asesmen (jadwal, judul, KKM,
          pengawas, dll.) hanya bisa dilihat dan tidak bisa dihapus; soal tetap bisa disiapkan.
          &ldquo;Serahkan jadwal ke guru&rdquo; membuka kuncinya tanpa mengubah jadwal.
        </p>
      </form>

      {isAdmin && <ExamCommitteePanel />}

      <ExamSettingsPanel selectedIds={[...selected]} onSaved={assessments.reload} />

      <section className="mb-4 space-y-3 rounded-xl bg-white p-4 shadow-sm ring-1 ring-slate-200">
        <h2 className="font-semibold text-slate-900">Terbitkan ke siswa</h2>
        <p className="text-sm text-slate-600">
          Asesmen terbit terlihat oleh siswa dan bisa dikerjakan mulai jam dibukanya. Asesmen tanpa
          soal atau kunci jawaban tidak bisa diterbitkan; jika ada satu yang belum siap, tidak ada
          yang diubah.
        </p>
        {publishNotice && <Alert type={publishNotice.type}>{publishNotice.text}</Alert>}
        <div className="flex flex-wrap gap-2">
          <Button
            onClick={() => changePublished(true)}
            loading={publishing === true}
            disabled={!selected.size || publishing !== null}
          >
            <Eye className="size-4" aria-hidden="true" />
            Terbitkan {selected.size} asesmen
          </Button>
          <Button
            variant="secondary"
            onClick={() => changePublished(false)}
            loading={publishing === false}
            disabled={!selected.size || publishing !== null}
          >
            <EyeOff className="size-4" aria-hidden="true" />
            Jadikan Draf
          </Button>
        </div>
      </section>

      {assessments.loading && !assessments.data ? (
        <div className="py-10 text-center text-brand-600">
          <Spinner />
        </div>
      ) : shown.length ? (
        <div className="overflow-x-auto rounded-xl bg-white shadow-sm ring-1 ring-slate-200">
          <table className="w-full text-left text-sm">
            <thead className="bg-slate-50 text-xs uppercase text-slate-500">
              <tr>
                <th className="px-3 py-2">
                  <input
                    type="checkbox"
                    checked={allShownSelected}
                    onChange={toggleShown}
                    aria-label="Pilih semua yang tampil"
                    className="size-4 rounded border-slate-300"
                  />
                </th>
                <th className="px-3 py-2">Asesmen</th>
                <th className="px-3 py-2">Kelas</th>
                <th className="px-3 py-2">Status</th>
                <th className="px-3 py-2">Dibuka mulai</th>
                <th className="px-3 py-2">Tenggat</th>
                <th className="px-3 py-2">Durasi</th>
                <th className="px-3 py-2">Pengaturan</th>
                <th className="px-3 py-2">Diatur oleh</th>
                <th className="px-3 py-2">
                  <span className="sr-only">Aksi</span>
                </th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {shown.map((a) => (
                <tr key={a.id} className={selected.has(a.id) ? 'bg-brand-50/50' : ''}>
                  <td className="px-3 py-2">
                    <input
                      type="checkbox"
                      checked={selected.has(a.id)}
                      onChange={() => toggle(a.id)}
                      aria-label={`Pilih ${a.title} ${a.classroom_name}`}
                      className="size-4 rounded border-slate-300"
                    />
                  </td>
                  <td className="min-w-64 px-3 py-2">
                    <span className="block font-medium text-slate-900">{a.title}</span>
                    <span className="text-xs text-slate-500">
                      {a.subject_name} · {a.question_count} soal
                    </span>
                  </td>
                  <td className="whitespace-nowrap px-3 py-2">{a.classroom_name}</td>
                  <td className="px-3 py-2">
                    <Badge color={a.is_published ? 'green' : 'gray'}>
                      {a.is_published ? 'Terbit' : 'Draf'}
                    </Badge>
                  </td>
                  <td className="whitespace-nowrap px-3 py-2">
                    {a.opens_at ? (
                      formatDate(a.opens_at)
                    ) : (
                      <span className="text-slate-400">Langsung</span>
                    )}
                  </td>
                  <td className="whitespace-nowrap px-3 py-2">{formatDate(a.due_at)}</td>
                  <td className="whitespace-nowrap px-3 py-2">
                    {a.duration_minutes ? `${a.duration_minutes} menit` : '-'}
                  </td>
                  <td className="min-w-48 px-3 py-2 text-xs text-slate-600">
                    {settingsSummary(a) || <span className="text-slate-400">Bawaan</span>}
                  </td>
                  <td className="whitespace-nowrap px-3 py-2">
                    {a.schedule_locked ? (
                      <Badge color="blue">Panitia</Badge>
                    ) : (
                      <span className="text-slate-500">Guru</span>
                    )}
                  </td>
                  <td className="px-3 py-2">
                    <Button size="sm" variant="secondary" onClick={() => editOne(a)}>
                      <Pencil className="size-4" aria-hidden="true" />
                      Ubah
                    </Button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : (
        <EmptyState title={all.length ? 'Tidak ada asesmen yang cocok' : 'Belum ada asesmen'}>
          <p className="mt-1 text-sm text-slate-500">
            Asesmen dibuat guru mapel di menu Sumatif Akhir Semester (SAS).
          </p>
        </EmptyState>
      )}
    </>
  )
}
