import { Megaphone } from 'lucide-react'
import { Link } from 'react-router-dom'
import { announcementsApi } from '../../../api/announcements'
import useFetch from '../../../hooks/useFetch'
import Alert from '../../Alert'
import AnnouncementCard from '../../AnnouncementCard'
import Spinner from '../../Spinner'
import LiveCard, { LiveEmpty } from './LiveCard'

export default function LiveAnnouncements({ className }) {
  const { data, error } = useFetch(announcementsApi.list, { page_size: 3 })
  return (
    <LiveCard
      title="Pengumuman"
      icon={Megaphone}
      className={className}
      action={
        <Link to="/pengumuman" className="text-sm font-semibold text-brand-700 hover:underline">
          Lihat semua
        </Link>
      }
    >
      {error && <Alert type="error">{error}</Alert>}
      {!data && !error && <Spinner className="mx-auto my-8 text-brand-600" />}
      {data?.results.length === 0 && <LiveEmpty icon={Megaphone}>Belum ada pengumuman.</LiveEmpty>}
      {data?.results.length > 0 && (
        <div className="space-y-3">
          {data.results.map((item) => (
            <AnnouncementCard key={item.id} announcement={item} compact />
          ))}
        </div>
      )}
    </LiveCard>
  )
}
