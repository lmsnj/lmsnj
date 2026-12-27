import {
  BookOpen,
  CalendarDays,
  ClipboardCheck,
  GraduationCap,
  Lightbulb,
  MessagesSquare,
  School,
  Star,
  Trophy,
  Users,
} from 'lucide-react'
import useAuth from '../../hooks/useAuth'
import useBranding from '../../hooks/useBranding'
import { ROLES } from '../../utils/constants'
import { firstName, longDate, timeGreeting } from '../../utils/greeting'
import PageHero from '../PageHero'
import ActionCard from './ActionCard'
import HomePanel from './HomePanel'
import MenuExplorer from './MenuExplorer'

const ADMIN_ICONS = [Users, School, BookOpen, CalendarDays, GraduationCap, Star, ClipboardCheck]
const HERO_ICONS = {
  [ROLES.FOUNDATION]: ADMIN_ICONS,
  [ROLES.ADMIN]: ADMIN_ICONS,
  [ROLES.TEACHER]: [BookOpen, ClipboardCheck, Lightbulb, Users, MessagesSquare, Star, Trophy],
  [ROLES.STUDENT]: [
    BookOpen,
    Trophy,
    Lightbulb,
    ClipboardCheck,
    MessagesSquare,
    Star,
    GraduationCap,
  ],
}

/**
 * Bagian atas Beranda yang sama untuk semua peran: banner sapaan, "Mau ke mana?" (kelompok menu),
 * grid 2x2 kartu aksi, panel tab. `children` (opsional) tampil tepat di bawah "Mau ke mana?".
 * `cards` kosong (siswa) = tanpa "Aksi cepat", karena isinya sama dengan menu.
 * `stats` (opsional): tambahan baris info di banner, mis. [{ icon, content }] dari data dashboard.
 * `cardContent` (opsional): isi data per kartu, { [card.key]: elemen }.
 */
export default function HomeTop({ cards = [], stats = [], cardContent = {}, children }) {
  const { user } = useAuth()
  const { branding } = useBranding()
  return (
    <div className="space-y-6">
      <PageHero
        title={`Halo, ${firstName(user.full_name)}! 👋`}
        description={`${timeGreeting()}, ${user.full_name}. Apa langkah pertama Anda hari ini?`}
        icons={HERO_ICONS[user.role]}
        centerIcon={GraduationCap}
        stats={[
          { icon: CalendarDays, content: longDate() },
          {
            icon: School,
            content: <strong className="text-white">{branding.school_name}</strong>,
          },
          ...stats,
        ]}
      />
      <MenuExplorer />
      {children}
      {cards.length > 0 && (
        <section aria-labelledby="aksi-cepat">
          <h2 id="aksi-cepat" className="mb-3 text-lg font-bold text-slate-900">
            Aksi cepat
          </h2>
          <div className="grid gap-4 md:grid-cols-2 lg:gap-6">
            {cards.map((card) => (
              <ActionCard key={card.title} card={card}>
                {cardContent[card.key]}
              </ActionCard>
            ))}
          </div>
        </section>
      )}
      <HomePanel />
    </div>
  )
}
