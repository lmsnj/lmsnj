import { useState } from 'react'
import { assessmentsApi } from '../../api/assessments'
import Alert from '../../components/Alert'
import FormModal from '../../components/FormModal'
import Spinner from '../../components/Spinner'
import TextField from '../../components/TextField'
import useFetch from '../../hooks/useFetch'
import useFormSubmit from '../../hooks/useFormSubmit'
import { fromDatetimeLocal, toDatetimeLocal } from '../../utils/tasks'

/**
 * Salin satu asesmen (pengaturan + soal + gambar/video) ke banyak kelas lain dengan mapel yang sama,
 * mis. soal Bahasa Indonesia untuk semua jurusan. Setiap kelas mendapat salinan sendiri berstatus draf.
 */
export default function CopyAssessmentModal({ assessment, onClose, onCopied }) {
  const targets = useFetch(assessmentsApi.copyTargets, assessment.id)
  const [selected, setSelected] = useState(() => new Set())
  // Tenggat asal yang sudah lewat tidak bisa dipakai, jadi kotaknya dikosongkan agar guru mengisi.
  const [dueAt, setDueAt] = useState(
    assessment.is_past_due ? '' : toDatetimeLocal(assessment.due_at),
  )
  const [problem, setProblem] = useState('')

  const list = targets.data ?? []
  const grades = [...new Set(list.map((t) => t.grade))]
  const toggle = (ids, on) =>
    setSelected((current) => {
      const next = new Set(current)
      ids.forEach((id) => (on ? next.add(id) : next.delete(id)))
      return next
    })
  const idsOf = (rows) => rows.map((t) => t.teaching_assignment)
  const allSelected = list.length > 0 && selected.size === list.length

  const { submit, submitting, errors, generalError } = useFormSubmit(async () => {
    setProblem('')
    if (!selected.size) return setProblem('Pilih minimal satu kelas tujuan.')
    if (!dueAt) return setProblem('Isi tenggat untuk salinan.')
    const sameDue = !assessment.is_past_due && dueAt === toDatetimeLocal(assessment.due_at)
    const result = await assessmentsApi.copy(
      assessment.id,
      [...selected],
      sameDue ? null : fromDatetimeLocal(dueAt),
    )
    onCopied(result.detail)
  })

  return (
    <FormModal
      title="Salin Asesmen ke Kelas Lain"
      onClose={onClose}
      onSubmit={submit}
      submitting={submitting}
      error={problem || generalError || errors.targets}
      submitLabel={selected.size ? `Salin ke ${selected.size} Kelas` : 'Salin'}
      size="lg"
    >
      <p className="text-sm text-slate-600">
        Cocok untuk mapel yang dipakai banyak jurusan, mis. Bahasa Indonesia. Setiap kelas mendapat
        salinan <strong>sendiri</strong>: pengaturan, semua soal beserta kunci, dan gambar/video
        ikut disalin. Salinan berstatus <strong>Draf</strong>, jadi periksa lalu terbitkan di kelas
        tujuan. Pengerjaan & nilai siswa tidak ikut.
      </p>
      <Alert type="error">{targets.error}</Alert>
      {targets.loading && !targets.data ? (
        <div className="py-4 text-center text-brand-600">
          <Spinner />
        </div>
      ) : list.length === 0 ? (
        <Alert type="info">
          Belum ada kelas lain dengan mapel ini. Minta admin menambahkan pengampunya dulu.
        </Alert>
      ) : (
        <fieldset>
          <div className="mb-2 flex flex-wrap items-center justify-between gap-2">
            <legend className="text-sm font-medium text-slate-700">Kelas tujuan</legend>
            <div className="flex flex-wrap gap-3 text-sm font-medium text-brand-700">
              {grades.length > 1 &&
                grades.map((grade) => (
                  <button
                    key={grade}
                    type="button"
                    className="hover:underline"
                    onClick={() => toggle(idsOf(list.filter((t) => t.grade === grade)), true)}
                  >
                    + Semua kelas {grade}
                  </button>
                ))}
              <button
                type="button"
                className="hover:underline"
                onClick={() => toggle(idsOf(list), !allSelected)}
              >
                {allSelected ? 'Kosongkan pilihan' : 'Pilih semua'}
              </button>
            </div>
          </div>
          <ul className="max-h-72 space-y-1 overflow-y-auto rounded-lg p-1 ring-1 ring-slate-200">
            {list.map((target) => (
              <li key={target.teaching_assignment}>
                <label className="flex cursor-pointer items-start gap-2 rounded-lg px-2 py-1.5 text-sm hover:bg-slate-50">
                  <input
                    type="checkbox"
                    checked={selected.has(target.teaching_assignment)}
                    onChange={(event) => toggle([target.teaching_assignment], event.target.checked)}
                    className="mt-0.5 size-4 rounded text-brand-600"
                  />
                  <span>
                    <span className="font-medium text-slate-800">{target.classroom_name}</span>
                    <span className="text-slate-500">
                      {' '}
                      · {target.academic_year} · {target.teachers.join(', ')}
                    </span>
                    {assessment.exam_event && (
                      <span className="block text-xs text-slate-500">
                        {target.exam_event
                          ? `Syarat kartu ujian "${assessment.exam_event_name}" ikut`
                          : `Tidak ikut acara "${assessment.exam_event_name}" — salinan tanpa syarat kartu ujian`}
                      </span>
                    )}
                  </span>
                </label>
              </li>
            ))}
          </ul>
        </fieldset>
      )}
      <TextField
        label="Tenggat salinan"
        type="datetime-local"
        value={dueAt}
        onChange={(event) => setDueAt(event.target.value)}
        error={errors.due_at}
        hint={
          assessment.is_past_due
            ? 'Tenggat asesmen asal sudah lewat, isi tenggat baru.'
            : 'Tenggat remedial (jika ada) ikut bergeser sama jauhnya. Kelas yang sudah dijadwalkan panitia (Jadwal Ujian) otomatis memakai jadwal panitia.'
        }
        required
      />
    </FormModal>
  )
}
