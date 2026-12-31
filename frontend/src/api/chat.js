import api from './client'

const base = '/chat/conversations'

export const chatApi = {
  conversations: () => api.get(`${base}/`).then((res) => res.data),
  // Mulai (atau buka kembali) percakapan dengan user lain.
  start: (userId) => api.post(`${base}/`, { user: userId }).then((res) => res.data),
  // 100 pesan terakhir; `older` = 100 pesan sebelum pesan `beforeId`.
  messages: (id) => api.get(`${base}/${id}/messages/`).then((res) => res.data),
  older: (id, beforeId) =>
    api.get(`${base}/${id}/messages/`, { params: { before: beforeId } }).then((res) => res.data),
  // Pengecekan berkala: pesan baru + centang dibaca + pesan dihapus + status lawan bicara.
  sync: (id, afterId) =>
    api.get(`${base}/${id}/sync/`, { params: { after: afterId } }).then((res) => res.data),
  typing: (id) => api.post(`${base}/${id}/typing/`),
  send: (id, body, replyTo = null) =>
    api.post(`${base}/${id}/messages/`, { body, reply_to: replyTo }).then((res) => res.data),
  // file: { file, kind, duration }; onProgress menerima 0-100.
  sendFile: (id, { file, kind, duration }, body, replyTo, onProgress) => {
    const form = new FormData()
    form.append('file', file)
    form.append('kind', kind)
    form.append('body', body)
    if (duration) form.append('duration', duration)
    if (replyTo) form.append('reply_to', replyTo)
    return api
      .post(`${base}/${id}/messages/`, form, {
        onUploadProgress: (event) =>
          event.total && onProgress(Math.round((event.loaded / event.total) * 100)),
      })
      .then((res) => res.data)
  },
  // Grup kelas: anggota, dan siswa yang sudah/belum membaca satu pesan.
  members: (id) => api.get(`${base}/${id}/members/`).then((res) => res.data),
  readers: ({ id, messageId }) =>
    api.get(`${base}/${id}/messages/${messageId}/readers/`).then((res) => res.data),
  fileUrl: (id, messageId) => `${base}/${id}/messages/${messageId}/file/`,
  remove: (id, messageId) =>
    api.delete(`${base}/${id}/messages/${messageId}/`).then((res) => res.data),
  contacts: (search) =>
    api.get(`${base}/contacts/`, { params: { search } }).then((res) => res.data),
  unreadCount: () => api.get(`${base}/unread-count/`).then((res) => res.data.unread),
}
