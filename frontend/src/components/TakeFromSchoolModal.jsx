import { useState } from 'react'
import { learningMediaApi } from '../api/learningMedia'
import { schoolsApi } from '../api/schools'
import useFetch from '../hooks/useFetch'
import { ALL, toOptions } from '../utils/academic'
import { getErrorMessage } from '../utils/errors'
import Alert from './Alert'
import Badge from './Badge'
import Button from './Button'
import Modal from './Modal'
import SelectField from './SelectField'
import Spinner from './Spinner'

const MAX_MEDIA = 50

const toggled = (list, id) => (list.includes(id) ? list.filter((x) => x !== id) : [...list, id])

function CheckRow({ checked, disabled, onChange, children }) {
  return (
    <label
      className={`flex items-start gap-3 px-3 py-2.5 text-sm ${disabled ? 'opacity-60' : 'cursor-pointer hover:bg-slate-50'}`}
    >
      <input
        type="checkbox"
        checked={checked}
        disabled={disabled}
        onChange={onChange}
        className="mt-0.5 size-4 shrink-0 rounded border-slate-300"
      />
      <span className="flex min-w-0 flex-1 flex-wrap items-center gap-x-2">{children}</span>
    </label>
  )
}

/** Super Admin: salin media terbit milik sekolah ke Pustaka, sekaligus bagikan ke sekolah lain. */
export default function TakeFromSchoolModal({ onClose, onTaken }) {
  const [school, setSchool] = useState('')
  const [chosen, setChosen] = useState([])
  const [targets, setTargets] = useState([])
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState('')
  const schools = useFetch(schoolsApi.list, ALL)
  const media = useFetch(async (id) => (id ? learningMediaApi.schoolMedia(id) : []), school)
  const schoolList = (schools.data?.results ?? schools.data ?? []).filter((s) => s.is_active)
  const items = media.data ?? []
  const available = items.filter((item) => !item.in_library).slice(0, MAX_MEDIA)
  const allChosen = available.length > 0 && available.every((item) => chosen.includes(item.id))

  const changeSchool = (event) => {
    const value = event.target.value
    setSchool(value)
    setChosen([])
    setTargets(targets.filter((id) => String(id) !== value))
    setError('')
  }
  const save = async () => {
    setSaving(true)
    setError('')
    try {
      await learningMediaApi.takeFromSchool({
        school: Number(school),
        media: chosen,
        schools: targets,
      })
      const shared = targets.length ? ` dan dibagikan ke ${targets.length} sekolah` : ''
      onTaken(`${chosen.length} media masuk ke Pustaka${shared}.`)
    } catch (err) {
      setError(getErrorMessage(err))
      setSaving(false)
    }
  }

  return (
    <Modal
      open
      title="Ambil Media dari Sekolah"
      onClose={onClose}
      footer={
        <>
          <Button variant="secondary" onClick={onClose}>
            Batal
          </Button>
          <Button onClick={save} loading={saving} disabled={chosen.length === 0}>
            Ambil {chosen.length || ''} Media
          </Button>
        </>
      }
    >
      <div className="space-y-5">
        {error && <Alert type="error">{error}</Alert>}
        <SelectField
          label="1. Sekolah asal"
          value={school}
          onChange={changeSchool}
          disabled={saving}
          options={toOptions(schoolList, (s) => s.name, '- Pilih sekolah -')}
          hint="Media aslinya tidak berubah. Draf yang belum diterbitkan tidak ditampilkan."
        />
        {school && (
          <fieldset disabled={saving}>
            <div className="mb-1 flex items-center justify-between gap-3">
              <legend className="text-sm font-medium text-slate-700">2. Media yang diambil</legend>
              {available.length > 1 && (
                <button
                  type="button"
                  onClick={() => setChosen(allChosen ? [] : available.map((item) => item.id))}
                  className="text-sm font-medium text-brand-700 hover:underline"
                >
                  {allChosen ? 'Kosongkan' : 'Pilih semua'}
                </button>
              )}
            </div>
            {media.loading ? (
              <Spinner />
            ) : media.error ? (
              <Alert type="error">{media.error}</Alert>
            ) : items.length === 0 ? (
              <p className="text-sm text-slate-500">
                Sekolah ini belum punya media yang diterbitkan.
              </p>
            ) : (
              <div className="max-h-64 divide-y divide-slate-100 overflow-y-auto rounded-lg ring-1 ring-slate-200">
                {items.map((item) => (
                  <CheckRow
                    key={item.id}
                    checked={chosen.includes(item.id)}
                    disabled={item.in_library}
                    onChange={() => setChosen(toggled(chosen, item.id))}
                  >
                    <span className="font-medium text-slate-900">{item.title}</span>
                    {item.in_library && <Badge color="gray">Sudah di Pustaka</Badge>}
                    <span className="w-full text-xs text-slate-500">
                      {[item.subject_name ?? 'Umum', item.created_by_name]
                        .filter(Boolean)
                        .join(' · ')}
                    </span>
                  </CheckRow>
                ))}
              </div>
            )}
          </fieldset>
        )}
        {school && schoolList.length > 1 && (
          <fieldset disabled={saving}>
            <legend className="mb-1 text-sm font-medium text-slate-700">
              3. Bagikan ke (boleh dikosongkan)
            </legend>
            <div className="max-h-48 divide-y divide-slate-100 overflow-y-auto rounded-lg ring-1 ring-slate-200">
              {schoolList
                .filter((s) => String(s.id) !== school)
                .map((s) => (
                  <CheckRow
                    key={s.id}
                    checked={targets.includes(s.id)}
                    onChange={() => setTargets(toggled(targets, s.id))}
                  >
                    {s.name}
                  </CheckRow>
                ))}
            </div>
            <p className="mt-1 text-xs text-slate-500">
              Guru di sekolah itu membuka tab Pustaka, lalu menekan Salin.
            </p>
          </fieldset>
        )}
      </div>
    </Modal>
  )
}
