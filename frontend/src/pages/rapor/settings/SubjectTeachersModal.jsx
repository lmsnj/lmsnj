import { Save } from 'lucide-react'
import { useState } from 'react'
import { curriculaApi } from '../../../api/rapor'
import Alert from '../../../components/Alert'
import Button from '../../../components/Button'
import Modal from '../../../components/Modal'
import SelectField from '../../../components/SelectField'
import Spinner from '../../../components/Spinner'
import useFetch from '../../../hooks/useFetch'
import { getErrorMessage } from '../../../utils/errors'
import { subjectTeacherText } from '../../../utils/rapor'

const rowKey = (row) => `${row.semester_number}-${row.subject_name}-${row.curricula[0]}`

// Guru per Mapel (RPT-A10): satu guru untuk mapel yang sama di semua jurusan, mis. koordinator mapel diniyah.
export default function SubjectTeachersModal({ teachers, onClose, onSaved }) {
  const list = useFetch(curriculaApi.subjectTeachers)
  const [chosen, setChosen] = useState([])
  const [teacher, setTeacher] = useState('')
  const [busy, setBusy] = useState(false)
  const [message, setMessage] = useState({ type: 'success', text: '' })
  const rows = list.data?.rows ?? []
  const grades = [...new Set(rows.map((row) => row.grade))]
  const toggle = (key) =>
    setChosen((keys) => (keys.includes(key) ? keys.filter((k) => k !== key) : [...keys, key]))

  const save = async () => {
    setBusy(true)
    try {
      const curricula = rows
        .filter((row) => chosen.includes(rowKey(row)))
        .flatMap((r) => r.curricula)
      await curriculaApi.assignTeacher({
        curricula,
        teacher: teacher === 'lms' ? null : Number(teacher),
      })
      setMessage({ type: 'success', text: `Guru untuk ${chosen.length} mapel tersimpan.` })
      setChosen([])
      list.reload()
      onSaved()
    } catch (err) {
      setMessage({ type: 'error', text: getErrorMessage(err) })
    } finally {
      setBusy(false)
    }
  }

  return (
    <Modal
      open
      size="lg"
      title="Guru per Mapel"
      onClose={onClose}
      footer={
        <>
          <Button variant="secondary" onClick={onClose}>
            Tutup
          </Button>
          <Button onClick={save} disabled={!chosen.length || !teacher} loading={busy}>
            <Save className="size-4" aria-hidden="true" /> Terapkan ke {chosen.length} mapel
          </Button>
        </>
      }
    >
      <div className="space-y-4">
        <p className="text-sm text-slate-600">
          Centang mapel, lalu pilih gurunya. Berlaku untuk semua jurusan di tingkat itu pada
          semester {list.data?.term ?? 'aktif'}. Guru yang dipilih mengisi nilai di kelas yang belum
          punya pengampu di LMS; kelas yang sudah punya pengampu tetap diisi pengampunya.
        </p>
        <SelectField
          label="Guru"
          value={teacher}
          onChange={(e) => setTeacher(e.target.value)}
          options={[
            { value: '', label: 'Pilih guru...' },
            { value: 'lms', label: 'Ikut guru pengampu di kelas LMS' },
            ...teachers.map((t) => ({ value: String(t.id), label: t.full_name })),
          ]}
        />
        <Alert type={message.type}>{message.text}</Alert>
        <Alert type="error">{list.error}</Alert>
        {!list.data ? (
          !list.error && (
            <div className="py-8 text-center text-brand-600">
              <Spinner className="size-6" />
            </div>
          )
        ) : !rows.length ? (
          <Alert type="info">Struktur kurikulum semester ini masih kosong.</Alert>
        ) : (
          grades.map((grade) => (
            <fieldset key={grade}>
              <legend className="mb-1 font-semibold text-slate-800">Kelas {grade}</legend>
              <ul className="divide-y divide-slate-100 rounded-lg ring-1 ring-slate-200">
                {rows
                  .filter((row) => row.grade === grade)
                  .map((row) => {
                    const info = subjectTeacherText(row)
                    return (
                      <li key={rowKey(row)}>
                        <label className="flex cursor-pointer items-start gap-3 px-3 py-2 text-sm hover:bg-slate-50">
                          <input
                            type="checkbox"
                            checked={chosen.includes(rowKey(row))}
                            onChange={() => toggle(rowKey(row))}
                            className="mt-0.5 size-4 accent-brand-600"
                          />
                          <span className="min-w-0 flex-1">
                            <span className="font-medium text-slate-800">{row.subject_name}</span>{' '}
                            <span className="text-slate-500">({row.programs.join(', ')})</span>
                            {info.text && <span className="block text-slate-600">{info.text}</span>}
                            {info.warning && (
                              <span className="block text-red-700">{info.warning}</span>
                            )}
                          </span>
                        </label>
                      </li>
                    )
                  })}
              </ul>
            </fieldset>
          ))
        )}
      </div>
    </Modal>
  )
}
