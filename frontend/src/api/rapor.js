import api from './client'

// Modul Rapor & Buku Induk (apps/rapor di backend, semua di bawah /api/rapor/).
function crud(path) {
  return {
    list: (params) => api.get(`/rapor/${path}/`, { params }).then((res) => res.data),
    create: (data) => api.post(`/rapor/${path}/`, data).then((res) => res.data),
    update: (id, data) => api.patch(`/rapor/${path}/${id}/`, data).then((res) => res.data),
    remove: (id) => api.delete(`/rapor/${path}/${id}/`),
  }
}

export const raporApi = {
  // { feature, allowed, operator, curriculum, all_grades }
  access: () => api.get('/rapor/access/').then((res) => res.data),
  // Pilihan dropdown: { teachers, subjects, classrooms, grades } sekolah aktif.
  options: () => api.get('/rapor/options/').then((res) => res.data),
  profile: () => api.get('/rapor/profile/').then((res) => res.data),
  saveProfile: (formData) => api.patch('/rapor/profile/', formData).then((res) => res.data),
  logo: () => api.get('/rapor/profile/logo/', { responseType: 'blob' }).then((res) => res.data),
}

export const signatoriesApi = {
  ...crud('signatories'),
  // Pimpinan aktif di LMS (Monitoring > Pimpinan) yang otomatis dipakai bila Penanda Tangan tidak diisi.
  fromLms: () => api.get('/rapor/signatories/from-lms/').then((res) => res.data),
}
export const termsApi = {
  ...crud('terms'),
  activate: (id) => api.post(`/rapor/terms/${id}/activate/`).then((res) => res.data),
}
export const programsApi = crud('programs')
export const classGroupsApi = {
  ...crud('class-groups'),
  members: (id) => api.get(`/rapor/class-groups/${id}/members/`).then((res) => res.data),
  addMembers: (id, students) =>
    api.post(`/rapor/class-groups/${id}/add-members/`, { students }).then((res) => res.data),
  removeMembers: (id, students) =>
    api.post(`/rapor/class-groups/${id}/remove-members/`, { students }).then((res) => res.data),
  moveMember: (id, student, target) =>
    api.post(`/rapor/class-groups/${id}/move-member/`, { student, target }).then((res) => res.data),
  renumber: (id) => api.post(`/rapor/class-groups/${id}/renumber/`),
}
export const subjectGroupsApi = crud('subject-groups')
export const extracurricularsApi = crud('extracurriculars')
export const curriculaApi = {
  ...crud('curricula'),
  copySemester: (data) => api.post('/rapor/curricula/copy-semester/', data).then((res) => res.data),
  // { years: [{academic_year, curricula}], default, locked_by: [nama rombel Final] }
  years: (params) => api.get('/rapor/curricula/years/', { params }).then((res) => res.data),
  copyYear: (data) => api.post('/rapor/curricula/copy-year/', data).then((res) => res.data),
  // Guru per Mapel: { term, rows: [{ grade, subject_name, curricula, programs, teachers, lms_teachers, missing }] }
  subjectTeachers: () => api.get('/rapor/curricula/subject-teachers/').then((res) => res.data),
  assignTeacher: (data) =>
    api.post('/rapor/curricula/subject-teachers/', data).then((res) => res.data),
}
// Mapel yang diikuti satu rombel: { state, subjects: [{ id, name, code, group, excluded, graded, teachers }] }
export const classSubjectsApi = {
  get: (id, term) =>
    api.get(`/rapor/class-groups/${id}/subjects/`, { params: { term } }).then((res) => res.data),
  save: (id, data) => api.put(`/rapor/class-groups/${id}/subjects/`, data).then((res) => res.data),
}
export const predicatesApi = {
  ...crud('predicates'),
  // Isi awal predikat & kelompok mapel (hanya yang masih kosong).
  starter: () => api.post('/rapor/predicates/starter/').then((res) => res.data),
}
export const descriptionsApi = {
  ...crud('descriptions'),
  copySemester: (data) =>
    api.post('/rapor/descriptions/copy-semester/', data).then((res) => res.data),
}

export const studentsApi = {
  ...crud('students'),
  get: (id) => api.get(`/rapor/students/${id}/`).then((res) => res.data),
  // Grafik perkembangan nilai (RPT-L01): { semesters, subjects, summary, version }
  trend: ({ id, versi }) =>
    api.get(`/rapor/students/${id}/trend/`, { params: { versi } }).then((res) => res.data),
  // Rapor semester siswa yang sudah bernilai (RPT-B06): [{ class_group, term, semester_number, state, can_open }]
  reports: (id) => api.get(`/rapor/students/${id}/reports/`).then((res) => res.data),
  summary: () => api.get('/rapor/students/summary/').then((res) => res.data),
  template: () =>
    api.get('/rapor/students/import-template/', { responseType: 'blob' }).then((res) => res.data),
  sheets: (file) => {
    const data = new FormData()
    data.append('file', file)
    return api.post('/rapor/students/import-sheets/', data).then((res) => res.data)
  },
  // { file, sheets: [nama], academic_year, dryRun } -> { summary, sheets, duplicates, rows }
  import: ({ file, sheets, academicYear, dryRun }) => {
    const data = new FormData()
    data.append('file', file)
    data.append('sheets', (sheets ?? []).join(','))
    data.append('academic_year', academicYear ?? '')
    data.append('dry_run', dryRun ? 'true' : 'false')
    return api.post('/rapor/students/import/', data).then((res) => res.data)
  },
  // Pas foto 3x4 (RPT-B05). Alamat gambar diberi ?v= agar cache AuthImage diperbarui setelah diganti.
  photoUrl: (id, version = '') => `/rapor/students/${id}/photo/?v=${version}`,
  uploadPhoto: (id, file, onUploadProgress) => {
    const data = new FormData()
    data.append('file', file)
    return api
      .post(`/rapor/students/${id}/photo/`, data, { onUploadProgress })
      .then((res) => res.data)
  },
  removePhoto: (id) => api.delete(`/rapor/students/${id}/photo/`).then((res) => res.data),
  // { file (ZIP, nama file = NISN), dryRun } -> { rows, matched, skipped, saved }
  photoImport: ({ file, dryRun, onUploadProgress }) => {
    const data = new FormData()
    data.append('file', file)
    data.append('dry_run', dryRun ? 'true' : 'false')
    return api
      .post('/rapor/students/photo-import/', data, { onUploadProgress })
      .then((res) => res.data)
  },
  photoSummary: (params) =>
    api.get('/rapor/students/photo-summary/', { params }).then((res) => res.data),
}

export const bukuIndukApi = {
  // { class_group, kind: buku-induk | cover, student? } -> data cetak
  print: (params) => api.get('/rapor/buku-induk/print/', { params }).then((res) => res.data),
}

export const gradesApi = {
  // { term, terms, class_groups } rombel yang boleh dibuka pengguna untuk nilai.
  classGroups: (params) =>
    api.get('/rapor/grades/class-groups/', { params }).then((res) => res.data),
  // { class_group, term, semester_number, curricula, predicates, students: [{ cells, average }] }
  sheet: (params) => api.get('/rapor/grades/', { params }).then((res) => res.data),
  // records: [{ student, curriculum, score?, description?, reset? }]
  save: (data) => api.put('/rapor/grades/', data).then((res) => res.data),
  pull: (data) => api.post('/rapor/grades/pull/', data).then((res) => res.data),
  template: (params) =>
    api.get('/rapor/grades/template/', { params, responseType: 'blob' }).then((res) => res.data),
  import: ({ classGroup, term, curriculum, file, dryRun }) => {
    const data = new FormData()
    data.append('class_group', classGroup)
    data.append('term', term)
    data.append('curriculum', curriculum)
    data.append('file', file)
    data.append('dry_run', dryRun ? 'true' : 'false')
    return api.post('/rapor/grades/import/', data).then((res) => res.data)
  },
}

// Form Nilai Guru (RPT-C07): satu Excel berisi semua kelas milik guru, diisi lalu diunggah lagi.
export const gradeFormApi = {
  // { term, rules, subjects: [{ id, name, students, graded, from_form, class_groups }] }
  overview: (params) => api.get('/rapor/grade-form/', { params }).then((res) => res.data),
  download: (params) =>
    api
      .get('/rapor/grade-form/download/', { params, responseType: 'blob' })
      .then((res) => res.data),
  // { dry_run, ready, sheets: [{ sheet, class_group, subject, ready, empty, incomplete, locked, scores }] }
  import: ({ term, file, dryRun }) => {
    const data = new FormData()
    data.append('term', term)
    data.append('file', file)
    data.append('dry_run', dryRun ? 'true' : 'false')
    return api.post('/rapor/grade-form/import/', data).then((res) => res.data)
  },
}

export const legerApi = {
  // { class_group, term, semester_number, groups: [{ name, curricula }], students: [{ cells, average, co_curricular }] }
  get: (params) => api.get('/rapor/leger/', { params }).then((res) => res.data),
  export: (params) =>
    api.get('/rapor/leger/export/', { params, responseType: 'blob' }).then((res) => res.data),
}

// Dua versi nilai (RPT-I01..I05): aturan konversi nilai murni -> nilai rapor resmi + nilai resmi manual.
export const conversionApi = {
  // { rule_sets: [{ key, scope, target_label, effective_from, steps, summary }], scopes, kinds, round_modes, grades }
  list: () => api.get('/rapor/conversion-rules/').then((res) => res.data),
  // { scope, grade?, program?, subject?, effective_from, steps, original? } -> { rule_sets, recompute }
  save: (data) => api.put('/rapor/conversion-rules/', data).then((res) => res.data),
  remove: (data) => api.post('/rapor/conversion-rules/delete/', data).then((res) => res.data),
  // { steps, samples? } -> { rows: [{ pure, official }] } (tidak menyimpan)
  preview: (data) => api.post('/rapor/conversion-rules/preview/', data).then((res) => res.data),
  recompute: () => api.post('/rapor/conversion-rules/recompute/').then((res) => res.data),
  // { class_group, term, student, curriculum, official_score, reason } atau { ..., clear: true }
  setOfficial: (data) => api.post('/rapor/official-grades/', data).then((res) => res.data),
}

// Tanda tangan & stempel digital (RPT-K01..K03): diunggah admin, dicetak di dokumen versi resmi.
export const signatureImagesApi = {
  // { items: [{ id, kind, kind_label, name, is_active, uploaded_by, updated_at }], names: [{ name, role }] }
  list: () => api.get('/rapor/signature-images/').then((res) => res.data),
  // FormData: kind, name, image, remove_background
  upload: (formData) => api.post('/rapor/signature-images/', formData).then((res) => res.data),
  update: (id, data) => api.patch(`/rapor/signature-images/${id}/`, data).then((res) => res.data),
  remove: (id) => api.delete(`/rapor/signature-images/${id}/`),
}
export const signatureImageUrl = (item) =>
  `/rapor/signature-images/${item.id}/image/?v=${encodeURIComponent(item.updated_at)}`

// Dasbor Progres Rapor (RPT-J01..J03): pimpinan & admin.
export const progressApi = {
  // { term, totals, class_groups, teachers, default_message }
  get: (params) => api.get('/rapor/progress/', { params }).then((res) => res.data),
  // { term, users: [id], message } -> { sent, skipped: [{ name, reason }] }
  remind: (data) => api.post('/rapor/progress/remind/', data).then((res) => res.data),
}

// Pengumpulan Nilai (RPT-J05): guru yang sudah / belum mengumpulkan nilai.
export const collectionApi = {
  // { term, grades, graded, teachers: [{ id, name, last_upload, items }], outside, default_message }
  get: (params) => api.get('/rapor/collection/', { params }).then((res) => res.data),
  // { term, users: [id], message, grades } -> { sent, skipped }
  remind: (data) => api.post('/rapor/collection/remind/', data).then((res) => res.data),
}

// Progres Wali Kelas (RPT-J06): isian wajib wali kelas per rombel (wali kelas: hanya rombelnya, `own: true`).
export const homeroomProgressApi = {
  // { term, own, grades, graded, class_groups: [{ homeroom_teacher, state, missing, waiting }], default_message }
  get: (params) => api.get('/rapor/homeroom-progress/', { params }).then((res) => res.data),
  remind: (data) => api.post('/rapor/homeroom-progress/remind/', data).then((res) => res.data),
}

export const analysisApi = {
  // { subjects: [{ average, highest, lowest, predicates, top_students }], ranking, class_average, ... }
  get: (params) => api.get('/rapor/analysis/', { params }).then((res) => res.data),
  export: (params) =>
    api.get('/rapor/analysis/export/', { params, responseType: 'blob' }).then((res) => res.data),
  // { lowest_predicate, remedial_cap, subjects: [{ id, code, can_edit, students: [{ assessments, history }] }] }
  remedial: (params) => api.get('/rapor/remedial/', { params }).then((res) => res.data),
}

export const homeroomApi = {
  // { class_group, term, state, can_edit, note_limit, extracurriculars, students }
  sheet: (params) => api.get('/rapor/homeroom/', { params }).then((res) => res.data),
  // records: [{ student, co_curricular?, sick?, permit?, absent?, homeroom_note?, extras? }]
  save: (data) => api.put('/rapor/homeroom/', data).then((res) => res.data),
  // { class_group, term, reset?: [id siswa] } -> { updated, kept_manual, without_account }
  pullAttendance: (data) => api.post('/rapor/homeroom/attendance/', data).then((res) => res.data),
}

export const reportStatusApi = {
  // { state, summary, issues, can, roles, history, ... } satu rombel
  get: (params) => api.get('/rapor/report-status/', { params }).then((res) => res.data),
  // { class_group, term, action: submit|return|validate|unlock, note?, confirmed? }
  act: (data) => api.post('/rapor/report-status/', data).then((res) => res.data),
  // { term, class_groups: [{ id, name, state, result, blockers, warnings }] }
  all: (params) => api.get('/rapor/report-status/all/', { params }).then((res) => res.data),
}

export const lmsSyncApi = {
  // { academic_years, academic_year, majors: [{ major, code, program, classrooms }] }
  options: (params) => api.get('/rapor/lms-sync/', { params }).then((res) => res.data),
  // { academic_year, codes, curricula, remove_missing, dry_run } -> { counts, notes }
  run: (data) => api.post('/rapor/lms-sync/', data).then((res) => res.data),
}

export const historyImportApi = {
  // { file, program?, semesters?, confirmUpdate, dryRun } -> { saved, counts, sheets, errors, warnings }
  run: ({ file, program, semesters, confirmUpdate, dryRun }) => {
    const data = new FormData()
    data.append('file', file)
    data.append('program', program ?? '')
    data.append('semesters', (semesters ?? []).join(','))
    data.append('confirm_update', confirmUpdate ? 'true' : 'false')
    data.append('dry_run', dryRun ? 'true' : 'false')
    return api.post('/rapor/history-import/', data).then((res) => res.data)
  },
}

export const reportPrintApi = {
  // data cetak Rapor Semester: { template, final, school, class_group, students, ... }
  get: (params) => api.get('/rapor/report-print/', { params }).then((res) => res.data),
}

export const printTemplateApi = {
  get: (params) => api.get('/rapor/print-template/', { params }).then((res) => res.data),
  save: (data, params) =>
    api.put('/rapor/print-template/', data, { params }).then((res) => res.data),
}

export const pklApi = {
  // { term, terms, class_groups } : rombel yang boleh dibuka untuk PKL
  classGroups: (params) => api.get('/rapor/pkl/class-groups/', { params }).then((res) => res.data),
  // { class_group, term, can_edit, full_edit, mentor_only, objectives, teachers, curricula, students }
  sheet: (params) => api.get('/rapor/pkl/', { params }).then((res) => res.data),
  save: (data) => api.put('/rapor/pkl/', data).then((res) => res.data),
  // { copied, unchanged, kept, empty }
  copy: (data) => api.post('/rapor/pkl/copy/', data).then((res) => res.data),
  export: (params) =>
    api.get('/rapor/pkl/export/', { params, responseType: 'blob' }).then((res) => res.data),
  import: ({ classGroup, term, file, dryRun }) => {
    const data = new FormData()
    data.append('class_group', classGroup)
    if (term) data.append('term', term)
    data.append('file', file)
    data.append('dry_run', dryRun ? 'true' : 'false')
    return api.post('/rapor/pkl/import/', data).then((res) => res.data)
  },
  print: (params) => api.get('/rapor/pkl/print/', { params }).then((res) => res.data),
  // Tujuan pembelajaran PKL per program keahlian
  objectives: (params) => api.get('/rapor/pkl-objectives/', { params }).then((res) => res.data),
  addObjective: (data) => api.post('/rapor/pkl-objectives/', data).then((res) => res.data),
  updateObjective: (id, data) =>
    api.put('/rapor/pkl-objectives/', data, { params: { id } }).then((res) => res.data),
  deleteObjective: (id) => api.delete('/rapor/pkl-objectives/', { params: { id } }),
}

export const graduationApi = {
  // { year, years, class_groups: [{ id, name, grade, program, final_grade }] }
  classGroups: (params) =>
    api.get('/rapor/graduation/class-groups/', { params }).then((res) => res.data),
  // { class_group, final_grade, can_edit_status, can_edit_all, statuses, semesters, subjects, students }
  sheet: (params) => api.get('/rapor/graduation/', { params }).then((res) => res.data),
  save: (data) => api.put('/rapor/graduation/', data).then((res) => res.data),
  // { changed } : nomor transkrip / SKL berurutan dari format Template Cetak
  numbers: (data) => api.post('/rapor/graduation/numbers/', data).then((res) => res.data),
  export: (params) =>
    api.get('/rapor/graduation/export/', { params, responseType: 'blob' }).then((res) => res.data),
  import: ({ classGroup, file, dryRun }) => {
    const data = new FormData()
    data.append('class_group', classGroup)
    data.append('file', file)
    data.append('dry_run', dryRun ? 'true' : 'false')
    return api.post('/rapor/graduation/import/', data).then((res) => res.data)
  },
  // kind: transkrip-rapor | transkrip-nilai | skl | hasil-belajar
  print: (params) => api.get('/rapor/graduation/print/', { params }).then((res) => res.data),
  // { changed, passed } : siswa Lulus menjadi alumni (status buku induk)
  alumni: (data) => api.post('/rapor/graduation/alumni/', data).then((res) => res.data),
}

// Kenaikan kelas (Tahap 3 langkah 3c). Akun & kelas LMS tidak diubah dari sini.
export const promotionApi = {
  // { class_group, final_grade, can_edit, can_process, criteria, lowest_predicate, next_year, targets, students }
  sheet: (params) => api.get('/rapor/promotion/', { params }).then((res) => res.data),
  save: (data) => api.put('/rapor/promotion/', data).then((res) => res.data),
  suggest: (data) => api.post('/rapor/promotion/suggest/', data).then((res) => res.data),
  // { dry_run, added, next_year, rows: [{ id, full_name, status, result, added }] }
  process: (data) => api.post('/rapor/promotion/process/', data).then((res) => res.data),
  // { user_ids, names, unlinked } : untuk menu Tahun Ajaran Baru LMS
  holdBack: (params) => api.get('/rapor/promotion/hold-back/', { params }).then((res) => res.data),
}

// Dokumen terbit & verifikasi keaslian (Tahap 4 langkah 4b).
export const documentsApi = {
  // daftar (paginasi DRF): ?class_group=&kind=&valid=1|0&q=&page=
  list: (params) => api.get('/rapor/documents/', { params }).then((res) => res.data),
  revoke: (id, reason) =>
    api.post(`/rapor/documents/${id}/revoke/`, { reason }).then((res) => res.data),
  // publik, tanpa login
  verify: (code) => api.get(`/rapor/verify/${encodeURIComponent(code)}/`).then((res) => res.data),
}

// Rapor di akun siswa (Tahap 4 langkah 4c): hanya rapor Final yang sudah dirilis sekolah.
export const myReportsApi = {
  // { linked, reports: [{ class_group, class_group_name, term, academic_year, semester_label, semester_number }] }
  list: () => api.get('/rapor/my-reports/').then((res) => res.data),
  // data cetak rapor milik siswa sendiri (bentuk sama dengan reportPrintApi.get)
  print: (params) => api.get('/rapor/my-reports/print/', { params }).then((res) => res.data),
  // grafik perkembangan nilai dari rapor yang sudah dirilis, selalu versi resmi (RPT-L03)
  trend: () => api.get('/rapor/my-reports/trend/').then((res) => res.data),
}
