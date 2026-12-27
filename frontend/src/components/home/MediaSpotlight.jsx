import { Sparkles } from 'lucide-react'
import { Link } from 'react-router-dom'
import { materialsApi } from '../../api/materials'
import useFetch from '../../hooks/useFetch'
import { ALL } from '../../utils/academic'
import { mediaCards } from '../../utils/mediaCards'
import MediaCard from '../MediaCard'

const PARAMS = { ...ALL, material_type: 'media' }

// Beranda siswa: media interaktif yang bisa langsung dimainkan. Tidak tampil jika belum ada
// (atau gagal dimuat), supaya Beranda tidak berisi kotak kosong.
export default function MediaSpotlight() {
  const { data } = useFetch(materialsApi.list, PARAMS)
  const cards = mediaCards(data?.results ?? []).filter(({ state }) => state !== 'locked')
  if (!cards.length) return null
  return (
    <section aria-labelledby="media-interaktif">
      <div className="mb-3 flex items-center gap-2">
        <Sparkles className="size-5 text-violet-600" aria-hidden="true" />
        <h2 id="media-interaktif" className="flex-1 text-lg font-bold text-slate-900">
          Belajar interaktif
        </h2>
        <Link to="/siswa/media" className="text-sm font-semibold text-brand-700 hover:underline">
          Lihat semua
        </Link>
      </div>
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
        {cards.slice(0, 3).map((card) => (
          <MediaCard key={card.material.id} {...card} />
        ))}
      </div>
    </section>
  )
}
