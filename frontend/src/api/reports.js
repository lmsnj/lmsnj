import api from './client'

const blob = (url) => api.get(url, { responseType: 'blob' }).then((res) => res.data)

// Laporan rekap nilai per kelas (admin & wali kelas) + rekap asesmen.
export const reportsApi = {
  classroom: (id) => api.get(`/reports/classrooms/${id}/`).then((res) => res.data),
  classroomCsv: (id) => blob(`/reports/classrooms/${id}/export/`),
  // Rekap asesmen satu kelas (siswa x asesmen) — admin & wali kelas.
  classroomAssessments: (id) =>
    api.get(`/reports/classrooms/${id}/assessments/`).then((res) => res.data),
  classroomAssessmentsXlsx: (id) => blob(`/reports/classrooms/${id}/assessments/export/`),
  // Satu asesmen di semua kelas yang memakainya (mapel + judul + tahun ajaran sama) — admin.
  assessmentGroups: () => api.get('/reports/assessments/').then((res) => res.data),
  assessmentGroup: (id) => api.get(`/reports/assessments/${id}/`).then((res) => res.data),
  assessmentGroupXlsx: (id) => blob(`/reports/assessments/${id}/export/`),
}
