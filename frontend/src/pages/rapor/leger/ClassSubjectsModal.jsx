import { Save } from 'lucide-react'
import { useState } from 'react'
import { classSubjectsApi } from '../../../api/rapor'
import Alert from '../../../components/Alert'
import Button from '../../../components/Button'
import Modal from '../../../components/Modal'
import Spinner from '../../../components/Spinner'
import useFetch from '../../../hooks/useFetch'
import { subjectChanges } from '../../../utils/classSubjects'
import { getErrorMessage } from '../../../utils/errors'

const loadSubjects = ({ class_group, term }) => classSubjectsApi.get(class_group, term)

// Mapel yang diikuti satu rombel (RPT-A11): mapel tanpa centang hilang dari nilai, leger, dan rapor rombel ini saja.
export default function ClassSubjectsModal({ classGroup, term, onClose, onSaved }) {
  const { data, error } = useFetch(loadSubjects, { class_group: classGroup, term })
  const [chosen, setChosen] = useState(null) // id mapel yang dikeluarkan; null = belum diubah
  const [confirmed, setConfirmed] = useState(false)
  const [busy, setBusy] = useState(false)
  const [failure, setFailure] = useState('')
  const subjects = data?.subjects ?? []
  const excluded = chosen ?? subjects.filter((s) => s.excluded).map((s) => s.id)
  const { count, graded } = subjectChanges(subjects, excluded)
  const locked = Boolean(data) && data.state !== 'draft'
  const groups = [...new Set(subjects.map((s) => s.group))]

  const toggle = (id) => {
    setConfirmed(false)
    setChosen(excluded.includes(id) ? excluded.filter((e) => e !== id) : [...excluded, id])
  }

  const save = async () => {
    setBusy(true)
    setFailure('')
    try {
      await classSubjectsApi.save(classGroup, { term: Number(term), excluded, confirm: confirmed })
      onSaved()
    } catch (err) {
      setFailure(getErrorMessage(err))
      setBusy(false)
    }
  }

  return (
    <Modal
      open
      title={data ? `Atur Mapel ${data.class_group.name}` : 'Atur Mapel'}
      onClose={onClose}
      footer={
        <>
          <Button variant="secondary" onClick={onClose}>
            Batal
          </Button>
          <Button
            onClick={save}
            disabled={!count || locked || (graded.length > 0 && !confirmed)}
            loading={busy}
          >
            <Save className="size-4" aria-hidden="true" /> Simpan
          </Button>
        </>
      }
    >
      <div className="space-y-4">
        <p className="text-sm text-slate-600">
          Hapus centang mapel yang tidak diajarkan di kelas ini. Mapel itu hilang dari nilai, leger,
          dan rapor kelas ini saja; kelas lain tidak berubah. Centang lagi untuk mengembalikannya.
          Berlaku untuk semester ini dan semester lain di tahun ajaran yang sama, kecuali yang
          rapornya sudah diajukan atau final, atau yang mapelnya sudah bernilai.
        </p>
        {locked && (
          <Alert type="warning">
            Rapor kelas ini sudah diajukan atau final. Kembalikan dulu ke draf di Status &amp;
            Validasi untuk mengubah mapelnya.
          </Alert>
        )}
        <Alert type="error">{failure || error}</Alert>
        {!data && !error && (
          <div className="py-8 text-center text-brand-600">
            <Spinner className="size-6" />
          </div>
        )}
        {groups.map((group) => (
          <fieldset key={group} disabled={locked}>
            <legend className="mb-1 font-semibold text-slate-800">{group}</legend>
            <ul className="divide-y divide-slate-100 rounded-lg ring-1 ring-slate-200">
              {subjects
                .filter((s) => s.group === group)
                .map((s) => (
                  <li key={s.id}>
                    <label className="flex cursor-pointer items-start gap-3 px-3 py-2 text-sm hover:bg-slate-50">
                      <input
                        type="checkbox"
                        checked={!excluded.includes(s.id)}
                        onChange={() => toggle(s.id)}
                        className="mt-0.5 size-4 accent-brand-600"
                      />
                      <span className="min-w-0 flex-1">
                        <span
                          className={`font-medium ${
                            excluded.includes(s.id)
                              ? 'text-slate-400 line-through'
                              : 'text-slate-800'
                          }`}
                        >
                          {s.name}
                        </span>{' '}
                        <span className="text-slate-500">({s.code})</span>
                        <span className="block text-xs text-slate-500">
                          {s.graded ? `${s.graded} siswa sudah bernilai` : 'Belum ada nilai'} ·{' '}
                          {s.teachers.length
                            ? `Pengampu di LMS: ${s.teachers.join(', ')}`
                            : 'Tanpa pengampu di LMS'}
                        </span>
                      </span>
                    </label>
                  </li>
                ))}
            </ul>
          </fieldset>
        ))}
        {graded.length > 0 && (
          <label className="flex items-start gap-3 rounded-lg bg-amber-50 p-3 text-sm text-amber-900 ring-1 ring-amber-200">
            <input
              type="checkbox"
              checked={confirmed}
              onChange={(e) => setConfirmed(e.target.checked)}
              className="mt-0.5 size-4 accent-brand-600"
            />
            <span>
              {graded.map((s) => `${s.name} (${s.graded} siswa)`).join(', ')} sudah punya nilai.
              Nilainya disembunyikan, tidak dihapus, dan tidak lagi dihitung di rata-rata. Saya
              yakin mapel ini tidak diajarkan di kelas ini.
            </span>
          </label>
        )}
      </div>
    </Modal>
  )
}
