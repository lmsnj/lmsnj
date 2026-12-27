import { Plus, Trash2 } from 'lucide-react'
import { useState } from 'react'
import Alert from '../../../components/Alert'
import Button from '../../../components/Button'
import FormModal from '../../../components/FormModal'
import SelectField from '../../../components/SelectField'
import TextAreaField from '../../../components/TextAreaField'
import TextField from '../../../components/TextField'
import useFormSubmit from '../../../hooks/useFormSubmit'

// Data wali kelas satu siswa (RPT-D01..D04): kokurikuler, ekstrakurikuler, ketidakhadiran, catatan.
export default function HomeroomStudentModal({ student, sheet, onClose, onSave }) {
  const canEdit = sheet.can_edit
  const [coCurricular, setCoCurricular] = useState(
    student.co_curricular_edited ? student.co_curricular : '',
  )
  const [days, setDays] = useState({
    sick: student.sick ?? '',
    permit: student.permit ?? '',
    absent: student.absent ?? '',
  })
  const [note, setNote] = useState(student.homeroom_note)
  const [extras, setExtras] = useState(
    student.extras.map((e) => ({
      extracurricular: String(e.extracurricular),
      score: e.score ?? '',
      description: e.description,
    })),
  )

  const { submit, submitting, generalError } = useFormSubmit(async () => {
    await onSave([
      {
        student: student.id,
        co_curricular: coCurricular.trim() || null,
        sick: days.sick,
        permit: days.permit,
        absent: days.absent,
        homeroom_note: note,
        extras: extras
          .filter((e) => e.extracurricular)
          .map((e) => ({
            extracurricular: Number(e.extracurricular),
            score: e.score,
            description: e.description,
          })),
      },
    ])
  })

  const setExtra = (index, key, value) =>
    setExtras((list) => list.map((e, i) => (i === index ? { ...e, [key]: value } : e)))
  const options = [
    { value: '', label: 'Pilih ekstrakurikuler' },
    ...sheet.extracurriculars.map((e) => ({ value: String(e.id), label: e.name })),
  ]

  return (
    <FormModal
      title={`Data Wali Kelas – ${student.full_name}`}
      onClose={onClose}
      onSubmit={submit}
      submitting={submitting}
      error={generalError}
      readOnly={!canEdit}
    >
      <div>
        <p className="mb-1 text-sm font-medium text-slate-700">
          Kokurikuler otomatis{' '}
          {student.co_curricular_predicate && `(${student.co_curricular_predicate})`}
        </p>
        <p className="rounded-lg bg-slate-50 p-3 text-sm text-slate-600 ring-1 ring-slate-200">
          {student.co_curricular_edited
            ? 'Diganti teks wali kelas di bawah.'
            : student.co_curricular ||
              'Belum ada: isi nilai rapor dan Bank Deskripsi bagian Kokurikuler.'}
        </p>
      </div>
      <TextAreaField
        label="Kokurikuler khusus siswa ini"
        hint="Kosongkan untuk memakai teks otomatis sesuai predikat rata-rata nilai."
        rows={3}
        value={coCurricular}
        onChange={(e) => setCoCurricular(e.target.value)}
      />
      <fieldset>
        <legend className="mb-2 text-sm font-medium text-slate-700">Ekstrakurikuler</legend>
        {sheet.extracurriculars.length === 0 && (
          <Alert type="info">
            Belum ada daftar ekstrakurikuler (Pengaturan &gt; Ekstrakurikuler).
          </Alert>
        )}
        <div className="space-y-3">
          {extras.map((extra, index) => (
            <div key={index} className="rounded-lg p-3 ring-1 ring-slate-200">
              <div className="grid gap-2 sm:grid-cols-[1fr_6rem_auto] sm:items-end">
                <SelectField
                  label="Nama"
                  value={extra.extracurricular}
                  onChange={(e) => setExtra(index, 'extracurricular', e.target.value)}
                  options={options}
                />
                <TextField
                  label="Nilai"
                  inputMode="numeric"
                  value={extra.score}
                  onChange={(e) => setExtra(index, 'score', e.target.value)}
                />
                {canEdit && (
                  <button
                    type="button"
                    onClick={() => setExtras((list) => list.filter((_, i) => i !== index))}
                    className="mb-1 rounded-lg p-2 text-slate-500 hover:bg-red-50 hover:text-red-600"
                    aria-label="Hapus ekstrakurikuler"
                  >
                    <Trash2 className="size-4" />
                  </button>
                )}
              </div>
              <TextAreaField
                label="Keterangan"
                rows={2}
                value={extra.description}
                onChange={(e) => setExtra(index, 'description', e.target.value)}
              />
            </div>
          ))}
        </div>
        {canEdit && sheet.extracurriculars.length > 0 && (
          <Button
            size="sm"
            variant="secondary"
            className="mt-2"
            onClick={() =>
              setExtras((list) => [...list, { extracurricular: '', score: '', description: '' }])
            }
          >
            <Plus className="size-3.5" aria-hidden="true" /> Tambah ekstrakurikuler
          </Button>
        )}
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
            value={days[key]}
            onChange={(e) => setDays({ ...days, [key]: e.target.value })}
          />
        ))}
      </div>
      <TextAreaField
        label="Catatan wali kelas"
        hint={`${note.length}/${sheet.note_limit} karakter (batas agar rapor muat satu halaman).`}
        rows={4}
        maxLength={sheet.note_limit}
        value={note}
        onChange={(e) => setNote(e.target.value)}
      />
    </FormModal>
  )
}
