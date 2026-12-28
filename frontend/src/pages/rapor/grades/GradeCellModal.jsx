import { RotateCcw } from 'lucide-react'
import { useState } from 'react'
import Badge from '../../../components/Badge'
import Button from '../../../components/Button'
import FormModal from '../../../components/FormModal'
import TextAreaField from '../../../components/TextAreaField'
import TextField from '../../../components/TextField'
import useFormSubmit from '../../../hooks/useFormSubmit'
import { parseScore } from '../../../utils/rapor'

// Rincian satu sel nilai: nilai akhir, asal nilai (LMS / manual), dan deskripsi capaian (RPT-C01..C03).
export default function GradeCellModal({ student, curriculum, cell, onClose, onSave }) {
  const [score, setScore] = useState(cell.score ?? '')
  const [description, setDescription] = useState(cell.description_edited ? cell.description : '')
  const [scoreError, setScoreError] = useState('')
  const canEdit = curriculum.can_edit

  const { submit, submitting, errors, generalError } = useFormSubmit(async () => {
    const parsed = parseScore(score)
    setScoreError(parsed.ok ? '' : 'Nilai harus bilangan bulat 0-100.')
    if (!parsed.ok) return
    const record = {
      student: student.id,
      curriculum: curriculum.id,
      description: description.trim() || null,
    }
    if (parsed.score !== cell.score) record.score = parsed.score
    await onSave([record])
  })

  const reset = async () => {
    await onSave([{ student: student.id, curriculum: curriculum.id, reset: true }])
  }

  return (
    <FormModal
      title={`${curriculum.subject_name} – ${student.full_name}`}
      onClose={onClose}
      onSubmit={submit}
      submitting={submitting}
      error={generalError}
      readOnly={!canEdit}
    >
      <div className="flex flex-wrap gap-2 text-sm">
        {cell.lms_score !== null && <Badge color="blue">Nilai LMS: {cell.lms_score}</Badge>}
        {cell.source === 'form' ? (
          <Badge color="amber">Dari Form Nilai Guru</Badge>
        ) : (
          cell.is_overridden && <Badge color="amber">Diubah manual</Badge>
        )}
        {cell.source === 'import' && <Badge>Dari impor Excel</Badge>}
        {cell.predicate && <Badge color="green">{cell.predicate}</Badge>}
      </div>
      {cell.teacher_scores?.length > 1 && (
        <p className="text-sm text-slate-600">
          Rata-rata dari {cell.teacher_scores.map((t) => `${t.teacher} ${t.score}`).join(', ')}
        </p>
      )}
      <TextField
        label="Nilai akhir (0-100)"
        inputMode="numeric"
        value={score}
        error={scoreError || errors.score}
        onChange={(e) => setScore(e.target.value)}
      />
      {canEdit && cell.is_overridden && cell.lms_score !== null && (
        <Button size="sm" variant="secondary" onClick={reset}>
          <RotateCcw className="size-3.5" aria-hidden="true" /> Kembalikan ke nilai LMS (
          {cell.lms_score})
        </Button>
      )}
      <div>
        <p className="mb-1 text-sm font-medium text-slate-700">
          Deskripsi otomatis (bank deskripsi)
        </p>
        <p className="rounded-lg bg-slate-50 p-3 text-sm text-slate-600 ring-1 ring-slate-200">
          {cell.description_edited
            ? 'Diganti deskripsi guru di bawah.'
            : cell.score === null
              ? 'Belum ada nilai.'
              : cell.description || 'Belum ada di bank deskripsi untuk predikat ini.'}
        </p>
      </div>
      <TextAreaField
        label="Deskripsi khusus siswa ini"
        hint="Kosongkan untuk memakai deskripsi otomatis sesuai predikat."
        rows={4}
        value={description}
        error={errors.description}
        onChange={(e) => setDescription(e.target.value)}
      />
    </FormModal>
  )
}
