import { useState } from 'react'
import FormModal from '../../../components/FormModal'
import SelectField from '../../../components/SelectField'
import TextAreaField from '../../../components/TextAreaField'
import TextField from '../../../components/TextField'
import useFormSubmit from '../../../hooks/useFormSubmit'
import { bulkRecords } from '../../../utils/homeroom'

// Isi ekskul atau catatan yang sama untuk banyak siswa (RPT-D05). `kind` = extra | note.
export default function BulkFillModal({ kind, students, sheet, onClose, onSave }) {
  const [extra, setExtra] = useState({ extracurricular: '', score: '', description: '' })
  const [note, setNote] = useState('')
  const [overwrite, setOverwrite] = useState(false)
  const value =
    kind === 'extra'
      ? { ...extra, extracurricular: Number(extra.extracurricular) }
      : { text: note.trim(), overwrite }
  const { records, skipped } = bulkRecords(kind, students, value)
  const empty = kind === 'extra' ? !extra.extracurricular : !note.trim()

  const { submit, submitting, generalError } = useFormSubmit(async () => {
    if (!empty && records.length) await onSave(records)
  })

  return (
    <FormModal
      title={kind === 'extra' ? 'Isi Ekstrakurikuler' : 'Isi Catatan Wali Kelas'}
      onClose={onClose}
      onSubmit={submit}
      submitting={submitting}
      error={generalError}
    >
      {kind === 'extra' ? (
        <>
          <SelectField
            label="Ekstrakurikuler"
            required
            value={extra.extracurricular}
            onChange={(e) => setExtra({ ...extra, extracurricular: e.target.value })}
            options={[
              { value: '', label: 'Pilih ekstrakurikuler' },
              ...sheet.extracurriculars.map((e) => ({ value: String(e.id), label: e.name })),
            ]}
          />
          <TextField
            label="Nilai (boleh kosong)"
            inputMode="numeric"
            value={extra.score}
            onChange={(e) => setExtra({ ...extra, score: e.target.value })}
          />
          <TextAreaField
            label="Keterangan"
            rows={2}
            value={extra.description}
            onChange={(e) => setExtra({ ...extra, description: e.target.value })}
          />
        </>
      ) : (
        <>
          <TextAreaField
            label="Catatan"
            hint={`${note.length}/${sheet.note_limit} karakter`}
            rows={4}
            maxLength={sheet.note_limit}
            value={note}
            onChange={(e) => setNote(e.target.value)}
          />
          <label className="flex items-start gap-2 text-sm text-slate-700">
            <input
              type="checkbox"
              className="mt-0.5"
              checked={overwrite}
              onChange={(e) => setOverwrite(e.target.checked)}
            />
            Ganti juga catatan yang sudah ada
          </label>
        </>
      )}
      <p className="rounded-lg bg-slate-50 p-3 text-sm text-slate-600">
        Akan disimpan untuk <b>{records.length} siswa</b>
        {skipped > 0 && `, ${skipped} dilewati karena sudah punya catatan`}.
        {kind === 'extra' &&
          ' Ekskul lain milik siswa tidak hilang; ekskul yang sama diganti dengan isian ini.'}
      </p>
    </FormModal>
  )
}
