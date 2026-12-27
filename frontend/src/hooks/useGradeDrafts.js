import { useCallback, useEffect, useRef, useState } from 'react'
import { gradesApi } from '../api/rapor'
import { getErrorMessage } from '../utils/errors'
import { cellKey } from '../utils/gradeGrid'
import { parseScore } from '../utils/rapor'

const SAVE_DELAY = 500

/**
 * Isian nilai yang belum / sedang disimpan (RPT-C06). Nilai dikumpulkan sebentar lalu dikirim dalam satu permintaan.
 * Status draf: typing | invalid | pending | saving | failed | saved. Draf `saved` dipakai sampai data baru dimuat.
 * Komponen pemakai diberi `key` rombel + semester; draf yang tersisa dikirim saat komponen dilepas.
 */
export default function useGradeDrafts({ classGroup, term, data, onSaved, onError }) {
  const [drafts, setDrafts] = useState({})
  const [undoStack, setUndoStack] = useState([])
  const latest = useRef({})
  const store = useRef({ drafts: {}, timer: null, busy: false })

  useEffect(() => {
    latest.current = { classGroup, term, data, onSaved, onError }
  })

  const update = useCallback((patch) => {
    const next = { ...store.current.drafts }
    for (const [key, draft] of Object.entries(patch)) {
      if (draft === null) delete next[key]
      else next[key] = draft
    }
    store.current.drafts = next
    setDrafts(next)
  }, [])

  // Kirim satu kumpulan nilai. `false` = tidak ada lagi yang menunggu.
  const sendBatch = useCallback(async () => {
    const batch = Object.entries(store.current.drafts).filter(([, d]) => d.status === 'pending')
    if (!batch.length) return false
    update(Object.fromEntries(batch.map(([key, d]) => [key, { ...d, status: 'saving' }])))
    const { classGroup: group, term: semester } = latest.current
    // hanya sel yang belum diubah lagi selama permintaan berjalan
    const settle = (extra) =>
      update(
        Object.fromEntries(
          batch
            .filter(([key]) => store.current.drafts[key]?.status === 'saving')
            .map(([key, d]) => [key, { ...d, ...extra }]),
        ),
      )
    const records = batch.map(([, d]) => ({
      student: d.student,
      curriculum: d.curriculum,
      score: parseScore(d.text).score,
    }))
    try {
      await gradesApi.save({ class_group: group, term: semester, records })
      settle({ status: 'saved', base: latest.current.data })
      latest.current.onSaved()
    } catch (err) {
      settle({ status: 'failed' })
      const errors = err?.response?.data?.records
      latest.current.onError(Array.isArray(errors) ? errors.join(' ') : getErrorMessage(err))
    }
    return true
  }, [update])

  const flush = useCallback(async () => {
    clearTimeout(store.current.timer)
    if (store.current.busy) return
    store.current.busy = true
    while (await sendBatch()); // isian yang masuk selama menyimpan ikut dikirim
    store.current.busy = false
  }, [sendBatch])

  const schedule = useCallback(() => {
    clearTimeout(store.current.timer)
    store.current.timer = setTimeout(flush, SAVE_DELAY)
  }, [flush])

  useEffect(() => () => flush(), [flush])
  useEffect(() => {
    const warn = (event) => {
      const unsaved = Object.values(store.current.drafts).some((d) => d.status !== 'saved')
      if (unsaved) event.preventDefault()
    }
    window.addEventListener('beforeunload', warn)
    return () => window.removeEventListener('beforeunload', warn)
  }, [])

  const serverScore = (student, curriculum) =>
    latest.current.data.students.find((s) => s.id === student)?.cells[String(curriculum)]?.score ??
    null
  /** Nilai yang berlaku sekarang di layar (draf sah, atau nilai server). */
  const currentScore = (student, curriculum) => {
    const draft = store.current.drafts[cellKey(student, curriculum)]
    const usable = draft && ['pending', 'saving', 'saved', 'failed'].includes(draft.status)
    if (usable && !(draft.status === 'saved' && draft.base !== latest.current.data))
      return parseScore(draft.text).score
    return serverScore(student, curriculum)
  }

  const type = (student, curriculum, text) => {
    const key = cellKey(student, curriculum)
    const before = store.current.drafts[key]?.before ?? currentScore(student, curriculum)
    update({ [key]: { student, curriculum, text, status: 'typing', before } })
  }

  /** Terapkan isian [{student, curriculum, text}] sekaligus: yang sah disimpan, yang salah ditandai. */
  const apply = (cells, { undoable = true } = {}) => {
    const patch = {}
    const history = []
    for (const { student, curriculum, text } of cells) {
      const key = cellKey(student, curriculum)
      const draft = store.current.drafts[key]
      const before = draft?.status === 'typing' ? draft.before : currentScore(student, curriculum)
      const parsed = parseScore(text)
      if (!parsed.ok) {
        patch[key] = { student, curriculum, text, status: 'invalid' }
        history.push({ student, curriculum, text: String(before ?? '') })
      } else if (parsed.score === before) {
        // tidak berubah: buang ketikan, tetapi biarkan penyimpanan nilai yang sama selesai
        patch[key] =
          before === serverScore(student, curriculum)
            ? null
            : { student, curriculum, text: String(before ?? ''), status: 'pending' }
      } else {
        patch[key] = { student, curriculum, text: String(text).trim(), status: 'pending' }
        history.push({ student, curriculum, text: String(before ?? '') })
      }
    }
    update(patch)
    if (undoable && history.length) setUndoStack((stack) => [...stack.slice(-49), history])
    schedule()
  }

  const commit = (student, curriculum) => {
    const draft = store.current.drafts[cellKey(student, curriculum)]
    if (draft?.status === 'typing') apply([{ student, curriculum, text: draft.text }])
  }
  const undo = () => {
    const last = undoStack.at(-1)
    if (!last) return
    setUndoStack((stack) => stack.slice(0, -1))
    apply(last, { undoable: false })
  }
  const retry = () => {
    const failed = Object.entries(store.current.drafts).filter(([, d]) => d.status === 'failed')
    update(Object.fromEntries(failed.map(([key, d]) => [key, { ...d, status: 'pending' }])))
    flush()
  }

  const list = Object.values(drafts)
  const has = (...states) => list.some((d) => states.includes(d.status))
  return {
    drafts,
    type,
    commit,
    apply,
    undo,
    retry,
    canUndo: undoStack.length > 0,
    status: has('failed') ? 'failed' : has('pending', 'saving') ? 'saving' : 'idle',
    invalid: list.filter((d) => d.status === 'invalid').length,
  }
}
