import { useState } from 'react'
import FormModal from '../../../components/FormModal'
import SelectField from '../../../components/SelectField'
import TextAreaField from '../../../components/TextAreaField'
import TextField from '../../../components/TextField'
import useFormSubmit from '../../../hooks/useFormSubmit'

// Data PKL satu siswa (RPT-E01..E03): penempatan, nilai per TP (+ deskripsi khusus), S/I/A, catatan.
// Guru pembimbing (mentor_only) hanya mengisi nilai, ketidakhadiran, dan catatan.
export default function PklStudentModal({ student, sheet, onClose, onSave }) {
  const canEdit = sheet.can_edit
  const full = sheet.full_edit
  const [form, setForm] = useState({
    place: student.place,
    starts_on: student.starts_on ?? '',
    ends_on: student.ends_on ?? '',
    instructor: student.instructor,
    mentor: student.mentor ? String(student.mentor) : '',
    mentor_name: student.mentor ? '' : student.mentor_name,
    sick: student.sick ?? '',
    permit: student.permit ?? '',
    absent: student.absent ?? '',
    note: student.note,
  })
  const [scores, setScores] = useState(
    Object.fromEntries(sheet.objectives.map((o) => [o.id, student.cells[o.id]?.score ?? ''])),
  )
  const [descriptions, setDescriptions] = useState(
    Object.fromEntries(
      sheet.objectives.map((o) => {
        const cell = student.cells[o.id]
        return [o.id, cell?.description_edited ? cell.description : '']
      }),
    ),
  )
  const set = (key) => (e) => setForm({ ...form, [key]: e.target.value })

  const { submit, submitting, generalError } = useFormSubmit(async () => {
    const record = {
      student: student.id,
      sick: form.sick,
      permit: form.permit,
      absent: form.absent,
      note: form.note,
      scores,
      descriptions,
    }
    if (full) {
      Object.assign(record, {
        place: form.place,
        starts_on: form.starts_on || null,
        ends_on: form.ends_on || null,
        instructor: form.instructor,
        mentor: form.mentor ? Number(form.mentor) : null,
        mentor_name: form.mentor ? '' : form.mentor_name,
      })
    }
    await onSave([record])
  })

  return (
    <FormModal
      title={`Data PKL – ${student.full_name}`}
      onClose={onClose}
      onSubmit={submit}
      submitting={submitting}
      error={generalError}
      readOnly={!canEdit}
    >
      <fieldset disabled={!full} className="space-y-3">
        <TextField label="Tempat PKL" value={form.place} onChange={set('place')} maxLength={150} />
        <div className="grid gap-3 sm:grid-cols-2">
          <TextField
            label="Tanggal mulai"
            type="date"
            value={form.starts_on}
            onChange={set('starts_on')}
          />
          <TextField
            label="Tanggal selesai"
            type="date"
            value={form.ends_on}
            onChange={set('ends_on')}
          />
        </div>
        <TextField
          label="Nama instruktur (DUDI)"
          value={form.instructor}
          onChange={set('instructor')}
          maxLength={150}
        />
        <div className="grid gap-3 sm:grid-cols-2">
          <SelectField
            label="Guru pembimbing"
            hint="Guru yang dipilih bisa menilai siswa bimbingannya sendiri."
            value={form.mentor}
            onChange={set('mentor')}
            options={[
              { value: '', label: 'Tanpa akun (tulis nama)' },
              ...(full
                ? sheet.teachers.map((t) => ({ value: String(t.id), label: t.full_name }))
                : student.mentor
                  ? [{ value: String(student.mentor), label: student.mentor_name }]
                  : []),
            ]}
          />
          {!form.mentor && (
            <TextField
              label="Nama guru pembimbing"
              value={form.mentor_name}
              onChange={set('mentor_name')}
              maxLength={150}
            />
          )}
        </div>
      </fieldset>
      <fieldset className="space-y-3">
        <legend className="mb-1 text-sm font-medium text-slate-700">
          Nilai tujuan pembelajaran
        </legend>
        {sheet.objectives.map((objective, index) => {
          const cell = student.cells[objective.id]
          return (
            <div key={objective.id} className="space-y-2 rounded-lg p-3 ring-1 ring-slate-200">
              <div className="grid gap-2 sm:grid-cols-[1fr_6rem] sm:items-end">
                <p className="text-sm text-slate-700">
                  <b>TP{index + 1}.</b> {objective.statement}
                </p>
                <TextField
                  label="Nilai"
                  inputMode="numeric"
                  value={scores[objective.id]}
                  onChange={(e) => setScores({ ...scores, [objective.id]: e.target.value })}
                />
              </div>
              {!cell?.description_edited && cell?.description && (
                <p className="rounded bg-slate-50 p-2 text-xs text-slate-600">
                  Otomatis ({cell.predicate}): {cell.description}
                </p>
              )}
              <TextAreaField
                label="Deskripsi khusus siswa ini"
                hint="Kosongkan untuk memakai deskripsi otomatis sesuai predikat nilai."
                rows={2}
                value={descriptions[objective.id]}
                onChange={(e) =>
                  setDescriptions({ ...descriptions, [objective.id]: e.target.value })
                }
              />
            </div>
          )
        })}
      </fieldset>
      <div className="grid grid-cols-3 gap-2">
        {[
          ['sick', 'Sakit (hari)'],
          ['permit', 'Izin (hari)'],
          ['absent', 'Tanpa ket. (hari)'],
        ].map(([key, label]) => (
          <TextField
            key={key}
            label={label}
            inputMode="numeric"
            value={form[key]}
            onChange={set(key)}
          />
        ))}
      </div>
      <TextAreaField
        label="Catatan"
        rows={3}
        maxLength={1000}
        value={form.note}
        onChange={set('note')}
      />
    </FormModal>
  )
}
