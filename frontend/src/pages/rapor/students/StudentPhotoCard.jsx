import { Camera, Trash2, UserRound } from 'lucide-react'
import { useRef, useState } from 'react'
import { studentsApi } from '../../../api/rapor'
import Alert from '../../../components/Alert'
import AuthImage from '../../../components/AuthImage'
import Button from '../../../components/Button'
import { getErrorMessage } from '../../../utils/errors'

// Pas foto 3x4 satu siswa (RPT-B05). Langsung tersimpan saat dipilih (terpisah dari tombol Simpan form);
// server memotong ke rasio 3:4 dan mengompresnya, jadi foto HP biasa bisa langsung dipakai.
export default function StudentPhotoCard({ student, onChange }) {
  const input = useRef(null)
  const [hasPhoto, setHasPhoto] = useState(Boolean(student.has_photo))
  const [version, setVersion] = useState(student.updated_at ?? '')
  const [progress, setProgress] = useState(null)
  const [error, setError] = useState('')

  const run = async (action) => {
    setError('')
    try {
      const data = await action()
      setHasPhoto(data.has_photo)
      setVersion(String(Date.now()))
      onChange?.(data.has_photo)
    } catch (err) {
      setError(getErrorMessage(err))
    } finally {
      setProgress(null)
    }
  }
  const upload = (file) =>
    run(() =>
      studentsApi.uploadPhoto(student.id, file, (event) =>
        setProgress(event.total ? Math.round((event.loaded / event.total) * 100) : 0),
      ),
    )

  return (
    <div className="flex flex-wrap items-center gap-4 rounded-lg bg-slate-50 p-3 ring-1 ring-slate-200">
      <div className="flex aspect-[3/4] w-20 items-center justify-center overflow-hidden rounded-md bg-white ring-1 ring-slate-300">
        {hasPhoto ? (
          <AuthImage
            url={studentsApi.photoUrl(student.id, version)}
            alt={`Pas foto ${student.full_name}`}
            className="size-full rounded-none object-cover"
          />
        ) : (
          <UserRound className="size-10 text-slate-300" aria-hidden="true" />
        )}
      </div>
      <div className="min-w-0 flex-1 space-y-2">
        <p className="text-sm font-semibold text-slate-800">Pas foto 3×4</p>
        <p className="text-xs text-slate-500">
          JPG/PNG/WEBP maks. 10 MB, otomatis dipotong 3:4. Tanpa foto, kotak foto di Buku Induk
          dicetak kosong untuk ditempel manual.
        </p>
        <input
          ref={input}
          type="file"
          accept="image/png,image/jpeg,image/webp"
          className="hidden"
          onChange={(event) => {
            const file = event.target.files[0]
            if (file) upload(file)
            event.target.value = ''
          }}
        />
        <div className="flex flex-wrap gap-2">
          <Button
            variant="secondary"
            size="sm"
            onClick={() => input.current?.click()}
            disabled={progress !== null}
          >
            <Camera className="size-4" aria-hidden="true" />
            {progress !== null
              ? `Mengunggah ${progress}%`
              : hasPhoto
                ? 'Ganti foto'
                : 'Unggah foto'}
          </Button>
          {hasPhoto && (
            <Button
              variant="ghost"
              size="sm"
              onClick={() => run(() => studentsApi.removePhoto(student.id))}
              disabled={progress !== null}
            >
              <Trash2 className="size-4" aria-hidden="true" /> Hapus foto
            </Button>
          )}
        </div>
        <Alert type="error">{error}</Alert>
      </div>
    </div>
  )
}
