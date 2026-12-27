import { studentsApi } from '../../../api/rapor'
import AuthImage from '../../../components/AuthImage'
import { Avatar } from '../../../components/ClassHero'

// Pas foto siswa, atau inisial bila belum ada / tidak boleh dilihat.
export default function StudentAvatar({ student, className = 'size-10 text-sm' }) {
  if (student.has_photo && 'birth_date' in student)
    return (
      <span className={`block shrink-0 overflow-hidden rounded-full bg-slate-100 ${className}`}>
        <AuthImage
          url={studentsApi.photoUrl(student.id, student.updated_at ?? '')}
          alt=""
          className="size-full min-h-0! min-w-0! rounded-none object-cover object-top"
        />
      </span>
    )
  return <Avatar name={student.full_name} className={className} />
}
