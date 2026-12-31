import { Users } from 'lucide-react'

export default function ChatAvatar({ name, group = false, className = 'size-11' }) {
  const initials = name
    .split(/\s+/)
    .slice(0, 2)
    .map((part) => part[0]?.toUpperCase())
    .join('')
  return (
    <span
      aria-hidden="true"
      className={`flex shrink-0 items-center justify-center rounded-full font-bold ${group ? 'bg-brand-600 text-white' : 'bg-brand-100 text-brand-800'} ${className}`}
    >
      {group ? <Users className="size-1/2" /> : initials}
    </span>
  )
}
