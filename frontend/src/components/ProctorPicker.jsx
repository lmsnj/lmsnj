import { useState } from 'react'
import { assessmentsApi } from '../api/assessments'
import useFetch from '../hooks/useFetch'
import { inputClass } from './TextField'

// Pilih guru pengawas (guru mana pun di sekolah ini), dengan kotak cari karena gurunya bisa banyak.
export default function ProctorPicker({ value, onChange, error }) {
  const teachers = useFetch(assessmentsApi.proctorOptions)
  const [search, setSearch] = useState('')
  const term = search.trim().toLowerCase()
  const list = (teachers.data ?? []).filter(
    (t) => value.includes(t.id) || !term || t.full_name.toLowerCase().includes(term),
  )
  const toggle = (id) =>
    onChange(value.includes(id) ? value.filter((v) => v !== id) : [...value, id])

  return (
    <div>
      <p className="mb-1 text-sm font-medium text-slate-700">
        Guru pengawas (opsional){value.length > 0 && ` · ${value.length} dipilih`}
      </p>
      <input
        type="search"
        value={search}
        onChange={(e) => setSearch(e.target.value)}
        placeholder="Cari nama guru"
        aria-label="Cari guru pengawas"
        className={`${inputClass} mb-1 ring-slate-300`}
      />
      <div className="max-h-40 space-y-1 overflow-y-auto rounded-lg bg-white p-2 ring-1 ring-slate-300">
        {teachers.loading ? (
          <p className="text-sm text-slate-500">Memuat daftar guru…</p>
        ) : list.length ? (
          list.map((teacher) => (
            <label key={teacher.id} className="flex items-center gap-2 text-sm text-slate-700">
              <input
                type="checkbox"
                checked={value.includes(teacher.id)}
                onChange={() => toggle(teacher.id)}
                className="size-4 rounded text-brand-600"
              />
              {teacher.full_name}
            </label>
          ))
        ) : (
          <p className="text-sm text-slate-500">Tidak ada guru yang cocok.</p>
        )}
      </div>
      {error && <p className="mt-1 text-xs text-red-600">{error}</p>}
      <p className="mt-1 text-xs text-slate-500">
        Pengawas membuka menu Pengawasan Ujian untuk memantau siswa, menambah waktu, dan membuka
        kembali pengerjaan. Pengawas tidak bisa melihat soal atau mengubah nilai. Guru mapel ini dan
        admin selalu bisa mengawasi.
      </p>
    </div>
  )
}
