import { IdCard, Lock } from 'lucide-react'
import { useState } from 'react'
import { assessmentsApi } from '../../api/assessments'
import { examsApi } from '../../api/exams'
import AssignmentSelect from '../../components/AssignmentSelect'
import FormModal from '../../components/FormModal'
import SelectField from '../../components/SelectField'
import TextAreaField from '../../components/TextAreaField'
import TextField, { inputClass } from '../../components/TextField'
import useFetch from '../../hooks/useFetch'
import useFormSubmit from '../../hooks/useFormSubmit'
import useSetting from '../../hooks/useSetting'
import { ALL, toOptions } from '../../utils/academic'
import { defaultDueAt, fromDatetimeLocal, toDatetimeLocal } from '../../utils/tasks'

// Pilih guru pengawas (guru mana pun di sekolah ini), dengan kotak cari karena gurunya bisa banyak.
function ProctorPicker({ value, onChange, error }) {
  const teachers = useFetch(assessmentsApi.proctorOptions)
  const [search, setSearch] = useState('')
  const term = search.trim().toLowerCase()
  const list = (teachers.data ?? []).filter(
    (t) => value.includes(t.id) || !term || t.full_name.toLowerCase().includes(term),
  )
  const toggle = (id) =>
    onChange(value.includes(id) ? value.filter((v) => v !== id) : [...value, id])

  return (
    <div>
      <p className="mb-1 text-sm font-medium text-slate-700">
        Guru pengawas (opsional){value.length > 0 && ` · ${value.length} dipilih`}
      </p>
      <input
        type="search"
        value={search}
        onChange={(e) => setSearch(e.target.value)}
        placeholder="Cari nama guru"
        aria-label="Cari guru pengawas"
        className={`${inputClass} mb-1 ring-slate-300`}
      />
      <div className="max-h-40 space-y-1 overflow-y-auto rounded-lg bg-white p-2 ring-1 ring-slate-300">
        {teachers.loading ? (
          <p className="text-sm text-slate-500">Memuat daftar guru…</p>
        ) : list.length ? (
          list.map((teacher) => (
            <label key={teacher.id} className="flex items-center gap-2 text-sm text-slate-700">
              <input
                type="checkbox"
                checked={value.includes(teacher.id)}
                onChange={() => toggle(teacher.id)}
                className="size-4 rounded text-brand-600"
              />
              {teacher.full_name}
            </label>
          ))
        ) : (
          <p className="text-sm text-slate-500">Tidak ada guru yang cocok.</p>
        )}
      </div>
      {error && <p className="mt-1 text-xs text-red-600">{error}</p>}
      <p className="mt-1 text-xs text-slate-500">
        Pengawas membuka menu Pengawasan Ujian untuk memantau siswa, menambah waktu, dan membuka
        kembali pengerjaan. Pengawas tidak bisa melihat soal atau mengubah nilai. Guru mapel ini dan
        admin selalu bisa mengawasi.
      </p>
    </div>
  )
}

// Info lembar asesmen (judul, tenggat, durasi). Soal ditambahkan di halaman editor.
export default function AssessmentFormModal({ assessment, assignmentId, onClose, onSaved }) {
  const isEdit = Boolean(assessment)
  const [form, setForm] = useState({
    teaching_assignment: assignmentId ?? '',
    title: assessment?.title ?? '',
    instructions: assessment?.instructions ?? '',
    opens_at: assessment?.opens_at ? toDatetimeLocal(assessment.opens_at) : '',
    due_at: assessment ? toDatetimeLocal(assessment.due_at) : defaultDueAt(),
    duration_minutes: assessment?.duration_minutes ?? '',
    show_answers: assessment?.show_answers ?? true,
    max_violations: assessment?.max_violations ?? 3,
    require_fullscreen: assessment?.require_fullscreen ?? false,
    shuffle_questions: assessment?.shuffle_questions ?? false,
    shuffle_choices: assessment?.shuffle_choices ?? false,
    lock_device: assessment?.lock_device ?? false,
    proctors: assessment?.proctors ?? [],
    exam_event: assessment?.exam_event ? String(assessment.exam_event) : '',
    passing_score: assessment?.passing_score ?? '',
    remedial_attempts: assessment?.remedial_attempts ?? 0,
    remedial_due_at: assessment?.remedial_due_at ? toDatetimeLocal(assessment.remedial_due_at) : '',
  })
  const events = useFetch(examsApi.list, ALL)
  const locked = Boolean(assessment?.schedule_locked)
  // Aturan sekolah (Pengaturan Pembelajaran > Jadwal Ujian); server tetap yang memeriksa.
  const mustSchedule = useSetting('ujian.wajib_jadwal')
  const sameDay = useSetting('ujian.satu_hari')
  const publisher = useSetting('ujian.penerbit')

  const { submit, submitting, errors, generalError } = useFormSubmit(async () => {
    const data = {
      ...form,
      opens_at: form.opens_at ? fromDatetimeLocal(form.opens_at) : null,
      due_at: fromDatetimeLocal(form.due_at),
      duration_minutes: form.duration_minutes === '' ? null : Number(form.duration_minutes),
      max_violations: Number(form.max_violations) || 0,
      exam_event: form.exam_event ? Number(form.exam_event) : null,
      passing_score: form.passing_score === '' ? null : Number(form.passing_score),
      remedial_attempts: Number(form.remedial_attempts) || 0,
      remedial_due_at:
        Number(form.remedial_attempts) && form.remedial_due_at
          ? fromDatetimeLocal(form.remedial_due_at)
          : null,
    }
    if (isEdit) delete data.teaching_assignment

    const saved = isEdit
      ? await assessmentsApi.update(assessment.id, data)
      : await assessmentsApi.create(data)
    onSaved(saved, isEdit)
  })

  const handleChange = (event) => {
    const { name, value, type, checked } = event.target
    setForm({ ...form, [name]: type === 'checkbox' ? checked : value })
  }

  return (
    <FormModal
      title={locked ? 'Info Asesmen' : isEdit ? 'Ubah Info Asesmen' : 'Buat Lembar Asesmen'}
      readOnly={locked}
      onClose={onClose}
      onSubmit={submit}
      submitting={submitting}
      error={generalError}
      submitLabel={isEdit ? 'Simpan' : 'Simpan & Tambah Soal'}
    >
      {!isEdit && (
        <AssignmentSelect
          label="Kelas & mapel"
          value={form.teaching_assignment}
          onChange={(value) => setForm({ ...form, teaching_assignment: value })}
          placeholder="- Pilih kelas & mapel -"
          error={errors.teaching_assignment}
          required
        />
      )}
      <TextField
        label="Judul"
        name="title"
        value={form.title}
        onChange={handleChange}
        error={errors.title}
        placeholder="contoh: Kuis 1 — Dasar HTML"
        required
      />
      <TextAreaField
        label="Petunjuk (opsional)"
        name="instructions"
        value={form.instructions}
        onChange={handleChange}
        rows={3}
      />
      {locked && (
        <p className="flex items-start gap-2 rounded-lg bg-sky-50 p-3 text-sm text-sky-900 ring-1 ring-sky-200">
          <Lock className="mt-0.5 size-4 shrink-0" aria-hidden="true" />
          <span>
            Asesmen ini diatur panitia
            {assessment.scheduled_by_name ? ` (${assessment.scheduled_by_name})` : ''} lewat Jadwal
            Ujian, jadi info asesmen hanya bisa dilihat. Soal tetap bisa Anda siapkan. Hubungi
            panitia jika info perlu diubah.
          </span>
        </p>
      )}
      <div className="grid gap-4 sm:grid-cols-2 [&>*]:min-w-0">
        <TextField
          label={mustSchedule ? 'Dibuka mulai (wajib sebelum terbit)' : 'Dibuka mulai (opsional)'}
          name="opens_at"
          type="datetime-local"
          value={form.opens_at}
          onChange={handleChange}
          error={errors.opens_at}
          hint={
            sameDay
              ? 'Tenggat harus di hari yang sama (aturan sekolah)'
              : 'Kosong = langsung bisa dikerjakan saat terbit'
          }
        />
        <TextField
          label="Tenggat"
          name="due_at"
          type="datetime-local"
          value={form.due_at}
          onChange={handleChange}
          error={errors.due_at}
          required
        />
      </div>
      <TextField
        label="Durasi (menit)"
        name="duration_minutes"
        type="number"
        min={5}
        max={300}
        value={form.duration_minutes}
        onChange={handleChange}
        error={errors.duration_minutes}
        hint="Kosongkan = tanpa batas waktu"
        className="sm:w-40"
      />
      <label className="flex items-center gap-2 text-sm text-slate-700">
        <input
          type="checkbox"
          name="show_answers"
          checked={form.show_answers}
          onChange={handleChange}
          className="size-4 rounded border-slate-300"
        />
        Tampilkan kunci jawaban ke siswa setelah tenggat lewat
      </label>

      <fieldset className="min-w-0 space-y-3 rounded-lg p-3 ring-1 ring-slate-200">
        <legend className="px-1 text-sm font-semibold text-slate-800">KKM & remedial</legend>
        <p className="text-xs text-slate-500">
          Setelah mengumpulkan, siswa langsung melihat nilai akhir (skala 100) dan statusnya:
          Tuntas, Remedial, atau Belum Tuntas. Kosongkan KKM jika tidak perlu status.
        </p>
        <div className="grid gap-4 sm:grid-cols-2">
          <TextField
            label="KKM (skala 100)"
            name="passing_score"
            type="number"
            min={0}
            max={100}
            value={form.passing_score}
            onChange={handleChange}
            error={errors.passing_score}
            placeholder="mis. 75"
          />
          <SelectField
            label="Kesempatan remedial"
            name="remedial_attempts"
            value={form.remedial_attempts}
            onChange={handleChange}
            options={[0, 1, 2, 3].map((n) => ({
              value: n,
              label: n ? `${n} kali` : 'Tanpa remedial',
            }))}
            error={errors.remedial_attempts}
          />
        </div>
        {Number(form.remedial_attempts) > 0 && (
          <TextField
            label="Tenggat remedial (opsional)"
            name="remedial_due_at"
            type="datetime-local"
            value={form.remedial_due_at}
            onChange={handleChange}
            error={errors.remedial_due_at}
            hint="Kosong = remedial harus selesai sebelum tenggat utama. Kunci jawaban baru dibuka setelah tenggat remedial."
          />
        )}
        <p className="text-xs text-slate-500">
          Remedial = mengerjakan ulang soal yang sama. Nilai remedial yang mencapai KKM dicatat
          sebesar KKM; nilai aslinya tetap terlihat di tab Hasil.
        </p>
      </fieldset>

      <fieldset className="min-w-0 space-y-2 rounded-lg bg-sky-50 p-3 ring-1 ring-sky-200">
        <legend className="flex items-center gap-1.5 px-1 text-sm font-semibold text-sky-900">
          <IdCard className="size-4" aria-hidden="true" /> Kartu peserta ujian (token)
        </legend>
        <p className="text-xs text-sky-900">
          Untuk ujian (PTS/PAS): pilih acara ujiannya. Siswa wajib memasukkan token dari kartu
          pesertanya sebelum mengerjakan, dan hanya siswa yang memenuhi syarat kartu yang bisa
          mulai. Untuk kuis harian biarkan "Tanpa kartu".
        </p>
        <SelectField
          label="Acara ujian"
          name="exam_event"
          value={form.exam_event}
          onChange={handleChange}
          options={toOptions(
            events.data?.results,
            (e) => e.name,
            '- Tanpa kartu (siswa langsung bisa mengerjakan) -',
          )}
          error={errors.exam_event}
          disabled={assessment?.locked}
        />
        {assessment?.locked && (
          <p className="text-xs text-slate-500">
            Tidak bisa diubah karena sudah ada siswa yang mengerjakan.
          </p>
        )}
      </fieldset>

      <fieldset className="min-w-0 space-y-3 rounded-lg p-3 ring-1 ring-slate-200">
        <legend className="px-1 text-sm font-semibold text-slate-800">Pengawasan ujian</legend>
        <ProctorPicker
          value={form.proctors}
          onChange={(proctors) => setForm({ ...form, proctors })}
          error={errors.proctors}
        />
        <p className="text-xs text-slate-500">
          Pindah tab, membuka aplikasi lain, dan meninggalkan halaman selalu dicatat dan terlihat di
          tab Hasil.
        </p>
        <TextField
          label="Kumpulkan otomatis setelah keluar halaman (kali)"
          name="max_violations"
          type="number"
          min={0}
          max={20}
          value={form.max_violations}
          onChange={handleChange}
          error={errors.max_violations}
          hint="0 = hanya peringatan & dicatat, tidak dikumpulkan otomatis."
          className="sm:w-72"
        />
        <label className="flex items-start gap-2 text-sm text-slate-700">
          <input
            type="checkbox"
            name="require_fullscreen"
            checked={form.require_fullscreen}
            onChange={handleChange}
            className="mt-0.5 size-4 rounded border-slate-300"
          />
          <span>
            Wajib layar penuh (laptop/PC). Keluar dari layar penuh dihitung pelanggaran. Tidak
            berlaku di iPhone yang tidak mendukung layar penuh.
          </span>
        </label>
        <label className="flex items-start gap-2 text-sm text-slate-700">
          <input
            type="checkbox"
            name="shuffle_questions"
            checked={form.shuffle_questions}
            onChange={handleChange}
            className="mt-0.5 size-4 rounded border-slate-300"
          />
          <span>
            Acak urutan soal untuk setiap siswa. Soal satu grup (stimulus bersama) tetap berurutan.
          </span>
        </label>
        <label className="flex items-start gap-2 text-sm text-slate-700">
          <input
            type="checkbox"
            name="shuffle_choices"
            checked={form.shuffle_choices}
            onChange={handleChange}
            className="mt-0.5 size-4 rounded border-slate-300"
          />
          <span>
            Acak urutan pilihan PG untuk setiap siswa. Jangan dipakai jika ada pilihan yang menyebut
            huruf lain, mis. &ldquo;A dan B benar&rdquo; atau &ldquo;semua benar&rdquo; yang harus
            di urutan terakhir.
          </span>
        </label>
        <label className="flex items-start gap-2 text-sm text-slate-700">
          <input
            type="checkbox"
            name="lock_device"
            checked={form.lock_device}
            onChange={handleChange}
            className="mt-0.5 size-4 rounded border-slate-300"
          />
          <span>
            Kunci satu perangkat. Setelah mulai, ujian hanya bisa dilanjutkan di perangkat (browser)
            yang sama, jadi akun siswa tidak bisa ikut dibuka di HP lain. Jika komputer rusak,
            pengawas menekan &ldquo;Pindah perangkat&rdquo; di tab Pengawasan.
          </span>
        </label>
      </fieldset>
      {isEdit || (
        <p className="text-xs text-slate-500">
          {publisher === 'panitia'
            ? 'Asesmen disimpan sebagai draf. Setelah soal selesai, panitia/admin yang menerbitkannya.'
            : 'Asesmen disimpan sebagai draf. Terbitkan setelah semua soal selesai dibuat.'}
        </p>
      )}
    </FormModal>
  )
}
