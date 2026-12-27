import { Save } from 'lucide-react'
import Button from '../Button'

// Bilah simpan yang menempel di bawah layar selama ada perubahan yang belum disimpan.
export default function SaveBar({ count, busy, onSave, onReset }) {
  if (!count) return null
  return (
    <div className="sticky bottom-3 z-20 flex flex-wrap items-center justify-between gap-3 rounded-xl bg-slate-900 px-4 py-3 text-white shadow-lg">
      <p className="text-sm" role="status">
        <b className="tabular-nums">{count}</b> siswa berubah, belum disimpan
      </p>
      <div className="flex gap-2">
        <button
          type="button"
          onClick={onReset}
          disabled={busy}
          className="rounded-lg px-3 py-2 text-sm font-semibold hover:bg-white/10"
        >
          Batalkan
        </button>
        <Button onClick={onSave} loading={busy}>
          <Save className="size-4" aria-hidden="true" /> Simpan
        </Button>
      </div>
    </div>
  )
}
