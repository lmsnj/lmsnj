import { ROLES } from '../../../utils/constants'

// Isi dibuat dari docs/panduan/*.md lewat docs/panduan/buat-pdf.mjs. Naikkan VERSION setiap kali PDF
// dibuat ulang agar browser tidak menampilkan salinan lama.
const VERSION = '2026-12-31'

export const GUIDES = [
  {
    id: 'super-admin',
    title: 'Panduan Super Admin',
    description:
      'Menambah sekolah, menyalakan fitur, mengatur tampilan, menyerahkan LMS ke sekolah, dan membantu pengguna.',
    pdf: `/panduan/panduan-super-admin.pdf?v=${VERSION}`,
    roles: [ROLES.FOUNDATION],
    load: () => import('./content/panduan-super-admin.json'),
  },
  {
    id: 'admin-sekolah',
    title: 'Panduan Admin Sekolah',
    description:
      'Dari masuk pertama kali, mengisi guru, kelas, siswa, dan jadwal, sampai ujian, rapor, dan tahun ajaran baru.',
    pdf: `/panduan/panduan-admin-sekolah.pdf?v=${VERSION}`,
    roles: [ROLES.FOUNDATION, ROLES.ADMIN],
    load: () => import('./content/panduan-admin-sekolah.json'),
  },
]

export const guidesFor = (role) => GUIDES.filter((guide) => guide.roles.includes(role))
