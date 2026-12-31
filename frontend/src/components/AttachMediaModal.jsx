import { useState } from 'react'
import { learningMediaApi } from '../api/learningMedia'
import useFetch from '../hooks/useFetch'
import { getErrorMessage } from '../utils/errors'
import Alert from './Alert'
import Badge from './Badge'
import Button from './Button'
import Modal from './Modal'
import Spinner from './Spinner'
import TextField from './TextField'

function SubjectClasses({ subject, rows, chosen, setChosen, disabled }) {
  const ids = rows.filter((row) => row.state !== 'published').map((row) => row.teaching_assignment)
  const allChosen = ids.length > 0 && ids.every((id) => chosen.includes(id))
  const others = chosen.filter((id) => !ids.includes(id))
  const toggle = (id) =>
    setChosen(chosen.includes(id) ? chosen.filter((x) => x !== id) : [...chosen, id])
  return (
    <fieldset disabled={disabled}>
      <div className="mb-1 flex items-center justify-between gap-3">
        <legend className="text-sm font-medium text-slate-700">{subject}</legend>
        {!disabled && ids.length > 1 && (
          <button
            type="button"
            onClick={() => setChosen(allChosen ? others : [...others, ...ids])}
            className="shrink-0 text-sm font-medium text-brand-700 hover:underline"
          >
            {allChosen ? 'Kosongkan' : 'Pilih semua'}
          </button>
        )}
      </div>
      <div className="divide-y divide-slate-100 rounded-lg ring-1 ring-slate-200">
        {rows.map((row) => {
          const published = row.state === 'published'
          return (
            <label
              key={row.teaching_assignment}
              className={`flex items-center gap-3 px-3 py-2.5 text-sm ${published ? '' : 'cursor-pointer hover:bg-slate-50'}`}
            >
              <input
                type="checkbox"
                checked={published || chosen.includes(row.teaching_assignment)}
                disabled={published}
                onChange={() => toggle(row.teaching_assignment)}
                className="size-4 shrink-0 rounded border-slate-300"
              />
              <span className="min-w-0 flex-1 font-medium text-slate-900">
                {row.classroom_name}
              </span>
              {published && <Badge color="green">Sudah dipasang</Badge>}
              {row.state === 'draft' && <Badge color="amber">Materi masih draf</Badge>}
            </label>
          )
        })}
      </div>
    </fieldset>
  )
}

/** Guru memasang media ke kelas-kelasnya: dibuatkan materi yang langsung terlihat siswa. */
export default function AttachMediaModal({ media, onClose, onAttached }) {
  const targets = useFetch(learningMediaApi.attachTargets, media.id)
  // Media hasil Salin berjudul "... (salinan)"; siswa tidak perlu melihat akhiran itu.
  const [title, setTitle] = useState(media.title.replace(/( \(salinan\))+$/, ''))
  const [chosen, setChosen] = useState([])
  const [saving, setSaving] = useState(false)
  const [saved, setSaved] = useState('')
  const [error, setError] = useState('')
  const rows = targets.data ?? []
  // Dikelompokkan per mapel: guru dua mapel tidak salah memasang ke mapel lain. Mapel media lebih dulu.
  const subjects = [...new Set(rows.map((row) => row.subject_name))].sort(
    (a, b) => (b === media.subject_name) - (a === media.subject_name) || a.localeCompare(b),
  )

  const save = async () => {
    setSaving(true)
    setError('')
    try {
      await learningMediaApi.attach(media.id, { title, teaching_assignments: chosen })
      const names = rows
        .filter((row) => chosen.includes(row.teaching_assignment))
        .map((row) =>
          subjects.length > 1 ? `${row.classroom_name} (${row.subject_name})` : row.classroom_name,
        )
      setSaved(`Berhasil dipasang di ${names.join(', ')}. Siswa sudah bisa melihatnya.`)
      setChosen([])
      targets.reload()
      onAttached()
    } catch (err) {
      setError(`Gagal dipasang. ${getErrorMessage(err)}`)
    } finally {
      setSaving(false)
    }
  }

  return (
    <Modal
      open
      title="Pasang ke Kelas"
      onClose={onClose}
      footer={
        saved ? (
          <Button onClick={onClose}>Selesai</Button>
        ) : (
          <>
            <Button variant="secondary" onClick={onClose}>
              Batal
            </Button>
            <Button onClick={save} loading={saving} disabled={!chosen.length || !title.trim()}>
              Pasang{chosen.length ? ` (${chosen.length})` : ''}
            </Button>
          </>
        )
      }
    >
      <div className="space-y-4">
        {saved && <Alert type="success">{saved}</Alert>}
        {error && <Alert type="error">{error}</Alert>}
        {!saved && (
          <TextField
            label="Judul yang dilihat siswa"
            value={title}
            maxLength={200}
            onChange={(event) => setTitle(event.target.value)}
            required
          />
        )}
        {targets.error ? (
          <Alert type="error">{targets.error}</Alert>
        ) : !targets.data ? (
          <Spinner />
        ) : rows.length === 0 ? (
          <Alert type="warning">
            Anda belum terdaftar mengajar di kelas mana pun. Minta admin sekolah menambahkan Anda di
            menu Pengampu.
          </Alert>
        ) : (
          <div className="max-h-80 space-y-4 overflow-y-auto p-px">
            {subjects.map((subject) => (
              <SubjectClasses
                key={subject}
                subject={subject}
                rows={rows.filter((row) => row.subject_name === subject)}
                chosen={chosen}
                setChosen={setChosen}
                disabled={saving || Boolean(saved)}
              />
            ))}
          </div>
        )}
        {!saved && rows.length > 0 && (
          <p className="text-xs text-slate-500">
            Media ditaruh di urutan materi terakhir. Jika ada materi sebelumnya yang belum
            dituntaskan siswa, media tampil terkunci dulu. Urutannya bisa diubah di tab Materi
            kelas.
          </p>
        )}
      </div>
    </Modal>
  )
}
