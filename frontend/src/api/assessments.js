import { deviceId } from '../utils/device'
import api from './client'

const get = (url, params) => api.get(url, { params }).then((res) => res.data)
const post = (url, data) => api.post(url, data).then((res) => res.data)
const patch = (url, data) => api.patch(url, data).then((res) => res.data)

export const assessmentsApi = {
  list: (params) => get('/assessments/', params),
  get: (id) => get(`/assessments/${id}/`),
  create: (data) => post('/assessments/', data),
  update: (id, data) => patch(`/assessments/${id}/`, data),
  remove: (id) => api.delete(`/assessments/${id}/`),

  // Guru: soal lengkap dengan kunci jawaban, rekap hasil.
  questions: (id) => get(`/assessments/${id}/questions/`),
  results: (id) => get(`/assessments/${id}/results/`),
  // Unduh rekap nilai: file = 'xlsx' | 'csv'.
  exportResults: (id, file) =>
    api
      .get(`/assessments/${id}/results-export/`, { params: { file }, responseType: 'blob' })
      .then((res) => res.data),

  // Rekap panitia (admin): soal guru per kelas-mapel & siswa yang ikut/belum ikut. params = { q, year }.
  questionCollection: (params) => get('/assessments/question-collection/', params),
  participation: (params) => get('/assessments/participation/', params),
  remedialList: (params) => get('/assessments/remedial-list/', params),
  // Bank Soal (panitia): paket soal semua asesmen sekolah, rincian + analisis butir, unduh Excel.
  questionBank: (params) => get('/assessments/question-bank/', params),
  questionBankDetail: (id) => get(`/assessments/question-bank/${id}/`),
  exportQuestionBank: (id) =>
    api
      .get(`/assessments/question-bank/${id}/export/`, { responseType: 'blob' })
      .then((res) => res.data),
  // Word: showKey = false -> versi siswa tanpa kunci (untuk pembahasan).
  exportQuestionBankWord: (id, showKey = true) =>
    api
      .get(`/assessments/question-bank/${id}/word/`, {
        params: showKey ? {} : { kunci: '0' },
        responseType: 'blob',
      })
      .then((res) => res.data),
  // Kesiapan Ujian (panitia): kelas-mapel yang ujian pada params.date (YYYY-MM-DD), q, year.
  readiness: (params) => get('/assessments/readiness/', params),
  // Dokumen ujian (panitia): ruang per sesi pada params.date + siswa, kehadiran, pengawas.
  documents: (params) => get('/assessments/exam-documents/', params),
  // Menu Pengawasan Ujian: asesmen yang boleh diawasi user ini; pilihan guru pengawas di form asesmen.
  proctoring: () => get('/assessments/proctoring/'),
  proctorOptions: () => get('/assessments/proctor-options/'),
  // Jadwal Ujian (admin/panitia): { assessments: [id], opens_at?, due_at?, duration_minutes? }.
  schedule: (data) => post('/assessments/schedule/', data),
  // Panitia/admin: terbitkan (publish = true) atau jadikan draf banyak asesmen sekaligus.
  publish: (ids, publish) => post('/assessments/publish/', { assessments: ids, publish }),
  bulkSettings: (ids, settings) =>
    post('/assessments/bulk-settings/', { assessments: ids, settings }),
  // Panel pengawas: keadaan setiap siswa, dan tindakan action = 'add_time' | 'reopen' | 'reset'.
  monitor: (id) => get(`/assessments/${id}/monitor/`),
  proctor: (id, action, students, minutes) =>
    post(`/assessments/${id}/proctor/`, { action, students, ...(minutes ? { minutes } : {}) }),

  // Salin ke kelas lain (mapel sama) sebagai draf. copyTargets = [{ teaching_assignment,
  // classroom_name, academic_year, grade, teachers, exam_event }]; due_at kosong = tenggat asal.
  copyTargets: (id) => get(`/assessments/${id}/copy-targets/`),
  copy: (id, targets, dueAt) =>
    post(`/assessments/${id}/copy/`, { targets, ...(dueAt ? { due_at: dueAt } : {}) }),

  // Siswa: mulai/lanjutkan, kumpulkan, lihat hasil.
  // token: dari kartu peserta ujian, wajib jika asesmen ditautkan ke acara ujian (exam_event).
  // remedial: true = mulai percobaan remedial (hanya jika hasil berstatus remedial).
  start: (id, token, remedial = false) =>
    post(`/assessments/${id}/start/`, {
      device: deviceId(),
      ...(token ? { token } : {}),
      ...(remedial ? { remedial } : {}),
    }),
  // `device`: kode perangkat untuk asesmen "Kunci satu perangkat" (409 = perangkat lain).
  submit: (id, answers) => post(`/assessments/${id}/submit/`, { answers, device: deviceId() }),
  myAttempt: (id) => get(`/assessments/${id}/my-attempt/`, { device: deviceId() }),
  // Pengawasan: simpan jawaban sementara & catat keluar dari halaman ujian.
  // Draf tidak diulang saat server sibuk (noBusyRetry): draf berikutnya selalu dikirim lagi, dan draf lama
  // yang tiba belakangan bisa menimpa jawaban yang lebih baru.
  saveDraft: (id, answers) =>
    api
      .post(`/assessments/${id}/draft/`, { answers, device: deviceId() }, { noBusyRetry: true })
      .then((res) => res.data),
  violation: (id, kind) => post(`/assessments/${id}/violation/`, { kind, device: deviceId() }),
  // Video interaktif mode latihan: periksa satu checkpoint (benar/salah + pembahasan, lalu terkunci).
  checkpoint: (id, question, checkpoint, response) =>
    post(`/assessments/${id}/checkpoint/`, { question, checkpoint, response, device: deviceId() }),
}

// Alamat lengkap video soal (alamat bertanda tangan dari API, diputar langsung oleh <video>).
// Alamat yang sudah lengkap (blob: file pilihan guru di pratinjau, atau http) dipakai apa adanya.
export const videoSource = (url) => {
  if (!url) return null
  if (/^(blob:|https?:)/.test(url)) return url
  return `${api.defaults.baseURL.replace(/\/$/, '')}${url}`
}

export const questionsApi = {
  create: (data) => post('/assessment-questions/', data),
  update: (id, data) => patch(`/assessment-questions/${id}/`, data),
  remove: (id) => api.delete(`/assessment-questions/${id}/`),
  // slot: 'stimulus' | 'question' | 'choice' (index = nomor pilihan, 0 = A) | 'video'
  // onProgress (opsional): menerima persen 0-100, untuk file besar seperti video.
  uploadImage: (id, slot, index, file, onProgress) => {
    const form = new FormData()
    form.append('slot', slot)
    form.append('index', index)
    form.append('file', file)
    return api
      .post(`/assessment-questions/${id}/images/`, form, {
        onUploadProgress: (event) =>
          onProgress?.(event.total ? Math.round((event.loaded / event.total) * 100) : 0),
      })
      .then((res) => res.data)
  },
  removeImage: (id, slot, index) =>
    api.delete(`/assessment-questions/${id}/images/`, { params: { slot, index } }),
}

export const questionImportApi = {
  template: () =>
    api.get('/assessments/question-template/', { responseType: 'blob' }).then((res) => res.data),
  // `jenis = 'arab'` = template ringkas khusus soal Bahasa Arab.
  wordTemplate: (jenis) =>
    api
      .get('/assessments/question-template-word/', {
        params: jenis ? { jenis } : undefined,
        responseType: 'blob',
      })
      .then((res) => res.data),
  // mode 'word' (file .docx: rumus & gambar ikut), 'text' (teks tempel), atau 'excel' (file .xlsx);
  // `images` = ZIP gambar (opsional).
  run: (assessmentId, { mode, text, file, images }, dryRun) => {
    const form = new FormData()
    form.append('mode', mode)
    form.append('dry_run', dryRun ? 'true' : 'false')
    if (mode === 'text') form.append('text', text)
    else if (file) form.append('file', file)
    if (images) form.append('images', images)
    return post(`/assessments/${assessmentId}/import-questions/`, form)
  },
}

export const attemptsApi = {
  get: (id) => get(`/assessment-attempts/${id}/`),
  grade: (id, grades) => patch(`/assessment-attempts/${id}/grade/`, { grades }),
}
