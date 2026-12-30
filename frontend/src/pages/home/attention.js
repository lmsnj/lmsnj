// Hal yang perlu ditindaklanjuti admin (Beranda klasik & interaktif); `done` = kalimat jika sudah beres.
export const ATTENTION = [
  {
    key: 'students_without_classroom',
    label: 'siswa belum dimasukkan ke kelas',
    done: 'Semua siswa sudah punya kelas',
    to: '/admin/pengguna',
  },
  {
    key: 'teachers_without_assignment',
    label: 'guru belum mengampu mapel di tahun ajaran ini',
    done: 'Semua guru sudah mengampu mapel',
    to: '/admin/pengampu',
  },
  {
    key: 'classrooms_without_homeroom',
    label: 'kelas belum punya wali kelas',
    done: 'Semua kelas sudah punya wali kelas',
    to: '/admin/kelas',
  },
  {
    key: 'classrooms_without_students',
    label: 'kelas belum punya siswa',
    done: 'Semua kelas sudah berisi siswa',
    to: '/admin/kelas',
  },
]
