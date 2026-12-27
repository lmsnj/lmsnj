import { Gamepad2, Lightbulb, Map, Puzzle, Rocket, Sparkles, Star, Trophy } from 'lucide-react'
import { useState } from 'react'
import { materialsApi } from '../../api/materials'
import Alert from '../../components/Alert'
import EmptyState from '../../components/EmptyState'
import MediaCard from '../../components/MediaCard'
import PageHero from '../../components/PageHero'
import Spinner from '../../components/Spinner'
import useFetch from '../../hooks/useFetch'
import { ALL } from '../../utils/academic'
import { mediaCards } from '../../utils/mediaCards'

const PARAMS = { ...ALL, material_type: 'media' }
const HERO_ICONS = [Rocket, Puzzle, Star, Map, Trophy, Gamepad2, Lightbulb]

// "Media Interaktif" siswa: semua media (MPI) yang dipasang guru di kelasnya, dari semua mapel.
export default function StudentMediaPage() {
  const [search, setSearch] = useState('')
  const { data, error } = useFetch(materialsApi.list, PARAMS)
  const cards = mediaCards(data?.results ?? [])
  const word = search.trim().toLowerCase()
  const shown = cards.filter(({ material }) =>
    `${material.title} ${material.subject_name}`.toLowerCase().includes(word),
  )
  const done = cards.filter((card) => card.state === 'done').length

  let body
  if (error) body = <Alert type="error">{error}</Alert>
  else if (!data)
    body = (
      <div className="py-16 text-center text-brand-600">
        <Spinner className="size-8" />
      </div>
    )
  else if (!cards.length)
    body = (
      <EmptyState title="Belum ada media interaktif">
        Media dari gurumu akan muncul di sini. Sementara itu, buka Materi Pembelajaran.
      </EmptyState>
    )
  else if (!shown.length)
    body = <EmptyState title="Tidak ada media yang cocok">Coba kata kunci lain.</EmptyState>
  else
    body = (
      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
        {shown.map((card) => (
          <MediaCard key={card.material.id} {...card} />
        ))}
      </div>
    )

  return (
    <div className="space-y-6">
      <PageHero
        title="Media Interaktif"
        description="Belajar selangkah demi selangkah, jawab tantangannya, dan kumpulkan bintang."
        icons={HERO_ICONS}
        centerIcon={Sparkles}
        search={{ value: search, onChange: setSearch, placeholder: 'Cari judul atau mapel...' }}
        stats={
          cards.length
            ? [
                { icon: Sparkles, content: `${cards.length} media` },
                { icon: Trophy, content: `${done} selesai` },
              ]
            : []
        }
      />
      {body}
    </div>
  )
}
