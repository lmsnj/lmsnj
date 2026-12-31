import { useCallback, useEffect, useMemo, useState } from 'react'
import { Navigate, useParams } from 'react-router-dom'
import { FullPageSpinner } from '../../components/Spinner'
import useAuth from '../../hooks/useAuth'
import BookReader from './BookReader'
import { guidePath, guidesFor } from './guides'

// Buku digital layar penuh, di luar DashboardLayout.
export default function BookReaderPage() {
  const { id } = useParams()
  const { user } = useAuth()
  const guide = guidesFor(user.role).find((item) => item.id === id)
  const [book, setBook] = useState(null)
  const [failed, setFailed] = useState(false)

  useEffect(() => {
    let ignore = false
    guide
      ?.load()
      .then((module) => !ignore && setBook({ id: guide.id, ...module.default }))
      .catch(() => !ignore && setFailed(true))
    return () => {
      ignore = true
    }
  }, [guide])

  // HTML satu buku utuh; browser yang membaginya menjadi halaman (kolom CSS). Isinya milik aplikasi sendiri.
  const html = useMemo(
    () =>
      book &&
      `<section class="chapter" data-chapter="0"><h2>Tentang buku ini</h2>${book.intro}</section>${book.chapters
        .map(
          (chapter) =>
            `<section class="chapter" data-chapter="${chapter.number}"><h2><small>Bab ${chapter.number}</small>${chapter.title}</h2>${chapter.html}</section>`,
        )
        .join('')}`,
    [book],
  )
  const reload = useCallback(() => window.location.reload(), [])

  if (!guide) return <Navigate to={guidePath(user.role)} replace />
  if (failed)
    return (
      <div className="flex min-h-screen flex-col items-center justify-center gap-4 p-6 text-center">
        <p className="text-slate-700">Buku gagal dimuat. Periksa koneksi internet Anda.</p>
        <button type="button" onClick={reload} className="font-semibold text-brand-700 underline">
          Coba lagi
        </button>
      </div>
    )
  if (!book || book.id !== guide.id) return <FullPageSpinner />
  return (
    <BookReader key={guide.id} guide={guide} shelf={guidePath(user.role)} book={book} html={html} />
  )
}
