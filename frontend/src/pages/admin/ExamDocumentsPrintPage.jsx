import { ArrowLeft, Plus, Printer, RotateCcw, Save, Trash2 } from 'lucide-react'
import { useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { assessmentsApi } from '../../api/assessments'
import { apiUrl } from '../../api/client'
import { letterheadApi } from '../../api/monitoring'
import Alert from '../../components/Alert'
import { DefaultLogo } from '../../components/brand/SchoolLogo'
import Button from '../../components/Button'
import LetterheadHeader from '../../components/monitoring/LetterheadHeader'
import Spinner from '../../components/Spinner'
import { inputClass } from '../../components/TextField'
import useAuth from '../../hooks/useAuth'
import useDebounce from '../../hooks/useDebounce'
import useFetch from '../../hooks/useFetch'
import { isAdminRole } from '../../utils/constants'
import { getErrorMessage } from '../../utils/errors'
import {
  DOCUMENT_KINDS,
  EXAM_TYPES,
  MANUAL,
  addMinutes,
  attendance,
  classSheets,
  closedRooms,
  dateParts,
  dayClasses,
  filterSessions,
  followupRecap,
  followupRows,
  allocateLabs,
  labGroups,
  labSuggestions,
  longestDuration,
  makeupSession,
  parseLabs,
  placeKey,
  proctorSlots,
  proctorsChanged,
  roomTime,
  sessionLabel,
  sessionTime,
  splitColumns,
  withoutExcluded,
} from '../../utils/examDocuments'
import { todayKey } from '../../utils/examReadiness'
import FollowupPicker from './FollowupPicker'

const load = async (params) => {
  const [docs, letterhead] = await Promise.all([
    assessmentsApi.documents(params),
    letterheadApi.get(),
  ])
  return { docs, head: letterhead.preview }
}

/** State yang diingat di browser ini (ruang/lab per kelas, pengawas pengganti, ketua panitia). */
function useStored(key, initial) {
  const [value, setValue] = useState(() => {
    try {
      return JSON.parse(localStorage.getItem(key)) ?? initial
    } catch {
      return initial
    }
  })
  const save = (next) => {
    setValue(next)
    localStorage.setItem(key, JSON.stringify(next))
  }
  return [value, save]
}

/** Daftar lab sebuah tempat (kunci tanpa beda huruf besar/kecil; isian lama dengan nama asli tetap terbaca). */
function labsText(placeLabs, place) {
  const key = placeKey(place)
  if (placeLabs[key] !== undefined) return placeLabs[key]
  return Object.entries(placeLabs).find(([name]) => placeKey(name) === key)?.[1] ?? ''
}

/**
 * Lembar Daftar Siswa per Sesi untuk satu sesi: per tempat (isian kelas). Tempat yang punya daftar lab &
 * kapasitas (mis. Lab Putra = Lab RPL 15, Lab DKV 20, Lab TKJ 15) dibagi otomatis per lab (`allocateLabs`).
 */
function labSheets(session, rooms, placeLabs) {
  return labGroups(session, rooms).flatMap((group) => {
    const labs = group.key ? parseLabs(labsText(placeLabs, group.lab)) : []
    if (!labs.length)
      return [
        {
          place: group.lab,
          title: group.lab,
          rooms: group.rooms,
          entries: group.classes.map((c) => ({ ...c, total: c.students.length })),
        },
      ]
    return allocateLabs(group.classes, labs)
      .filter((lab) => lab.entries.length)
      .map((lab) => ({ place: group.lab, title: lab.name, rooms: group.rooms, ...lab }))
  })
}

/** Lab hasil pembagian otomatis untuk satu kelas di sesinya ("Lab RPL (15), Lab TKJ (1)"), atau null. */
function allocatedLabs(session, classroomId, rooms, placeLabs) {
  const sheets = labSheets(session, rooms, placeLabs).filter((sheet) => sheet.capacity)
  const parts = sheets
    .map((sheet) => [
      sheet.title,
      sheet.entries.find((e) => e.classroom.id === classroomId)?.students.length ?? 0,
    ])
    .filter(([, count]) => count)
  if (!parts.length) return null
  return parts.length === 1 ? parts[0][0] : parts.map(([lab, n]) => `${lab} (${n})`).join(', ')
}

const sheetKey = (session, sheet) =>
  `${session.time}-${sheet.place}-${sheet.title}-${sheet.classroom?.id ?? ''}`

/** Pembagian lembar susulan & remedial. */
const SPLITS = [
  { id: 'kelas', label: 'Per kelas' },
  { id: 'gabung', label: 'Semua kelas digabung' },
  { id: 'lab', label: 'Per tempat & lab' },
]

/**
 * Isian tempat ujian tiap kelas (sekali saja, diingat di browser ini), lalu daftar lab & kapasitas di tiap
 * tempat bila tempat itu punya beberapa lab. Tanpa daftar lab = satu lembar per tempat.
 */
function LabPicker({ classes, labs, onChange, placeLabs, onPlaceLabs }) {
  const suggestions = labSuggestions(classes, labs)
  const filled = classes.filter((c) => (labs[c.id] ?? '').trim())
  // Satu isian per tempat (huruf besar/kecil diabaikan), nama tampil = yang pertama diketik.
  const places = []
  for (const c of filled) {
    const name = labs[c.id].trim().replace(/\s+/g, ' ')
    if (!places.some((p) => placeKey(p) === placeKey(name))) places.push(name)
  }
  places.sort()
  return (
    <details open className="space-y-2 text-sm">
      <summary className="cursor-pointer font-medium text-slate-700">
        Tempat & lab ({filled.length}/{classes.length} kelas terisi) — lembar dipisah per lab
      </summary>
      <p className="mt-2 text-xs text-slate-500">
        1) Isi tempat tiap kelas (mis. Lab Putra / Lab Putri). 2) Jika satu tempat punya beberapa
        lab, isi daftar lab & jumlah komputernya: siswa dibagi otomatis, kelas masuk dulu ke lab
        jurusannya, kelebihan ditandai pakai laptop. Diingat di browser ini.
      </p>
      <datalist id="lab-options">
        {suggestions.map((lab) => (
          <option key={lab} value={lab} />
        ))}
      </datalist>
      <div className="grid max-h-56 gap-2 overflow-y-auto sm:grid-cols-2 lg:grid-cols-4">
        {classes.map((c) => (
          <label key={c.id} className="flex items-center gap-2">
            <span className="w-24 shrink-0 text-slate-700">{c.name}</span>
            <input
              list="lab-options"
              value={labs[c.id] ?? ''}
              onChange={(e) => onChange(c.id, e.target.value)}
              placeholder="mis. Lab Putra"
              className={`${inputClass} ring-slate-300`}
            />
          </label>
        ))}
      </div>
      {places.length > 0 && (
        <div className="grid gap-2 sm:grid-cols-2">
          {places.map((place) => {
            const text = labsText(placeLabs, place)
            const parsed = parseLabs(text)
            return (
              <label key={placeKey(place)} className="block">
                <span className="mb-1 block text-xs font-medium text-slate-600">
                  Lab di {place}{' '}
                  {parsed.length > 0 &&
                    `(${parsed.length} lab, ${parsed.reduce((n, l) => n + l.capacity, 0)} komputer)`}
                </span>
                <input
                  value={text}
                  onChange={(e) => onPlaceLabs(placeKey(place), e.target.value)}
                  placeholder="mis. Lab RPL=15, Lab DKV=20, Lab TKJ=15 (kosong = satu lab)"
                  className={`${inputClass} ring-slate-300`}
                />
                {parsed.length > 0 ? (
                  <span className="mt-1 block text-xs text-brand-700">
                    Terbaca: {parsed.map((l) => `${l.name} (${l.capacity})`).join(', ')}
                  </span>
                ) : text.trim() ? (
                  <span className="mt-1 block text-xs text-red-600">
                    Belum terbaca. Tulis nama lab lalu jumlah komputernya, dipisah koma: Lab RPL 15,
                    Lab DKV 20, Lab TKJ 15
                  </span>
                ) : (
                  <span className="mt-1 block text-xs text-slate-500">
                    Kosong = {place} satu lab (tidak dibagi).
                  </span>
                )}
              </label>
            )
          })}
        </div>
      )}
    </details>
  )
}

const field = `${inputClass} ring-slate-300`
const cell = 'border border-slate-500 px-1.5 py-1 align-middle'
const page =
  'mx-auto mb-4 w-full max-w-[190mm] bg-white p-6 text-slate-900 shadow-md print:mb-0 print:max-w-none print:p-0 print:shadow-none print:break-after-page print:last:break-after-auto'
// Isian yang diketik di layar dan tercetak sebagai teks biasa.
const printedInput =
  'w-full border-0 border-b border-dashed border-slate-300 bg-transparent p-0 text-inherit placeholder:text-slate-400 print:border-0 print:placeholder:text-transparent'

/**
 * Dokumen ujian panitia per tanggal: Daftar Hadir & Berita Acara per ruang (kelas-mapel), dan Daftar Siswa
 * per Lab untuk ditempel, dikelompokkan per sesi. Pengawas = isian panitia di Jadwal Ujian; bisa diganti di
 * sini (atau dikosongkan untuk ditulis tangan) jika pengawas berhalangan. ?tanggal=YYYY-MM-DD&q=&jenis=&sesi=
 * ?ujian=susulan|remedial: hanya siswa yang wajib ikut (bisa dicentang), satu lembar per kelas (bawaan), semua
 * kelas digabung, atau per lab.
 */
export default function ExamDocumentsPrintPage() {
  const [searchParams, setSearchParams] = useSearchParams()
  const date = searchParams.get('tanggal') || todayKey()
  const kind = searchParams.get('jenis') || 'hadir'
  const sessionFilter = searchParams.get('sesi') || ''
  const [keyword, setKeyword] = useState(searchParams.get('q') ?? '')
  const q = useDebounce(keyword)
  const { user, school } = useAuth()
  const type = EXAM_TYPES.find((t) => t.id === searchParams.get('ujian')) ?? EXAM_TYPES[0]
  const followup = type.api !== 'main'
  const { data: loaded, error, loading, reload } = useFetch(load, { date, q, type: type.api })
  // Saat berganti jenis ujian, data jenis sebelumnya tidak boleh sempat tampil sebagai jenis yang baru.
  const data = loaded?.docs.type === type.api ? loaded : null
  const prefix = `examDocs.${school?.id ?? 0}`
  const [rooms, setRooms] = useStored(`${prefix}.rooms`, {})
  const [choices, setChoices] = useStored(`${prefix}.proctors`, {})
  const [chair, setChair] = useStored(`${prefix}.chair`, { name: '', nip: '' })
  // Lab & kapasitas di tiap tempat (mis. "Lab Putra" -> "Lab RPL=15, Lab DKV=20, Lab TKJ=15").
  const [placeLabs, setPlaceLabs] = useStored(`${prefix}.placeLabs`, {})
  // Susulan & remedial: jam susulan, ruang, dan peserta yang tidak dicetak, per tanggal (dan jam).
  const [times, setTimes] = useStored(`${prefix}.makeupTimes`, {})
  const [places, setPlaces] = useStored(`${prefix}.followupPlaces`, {})
  const [excludedMap, setExcludedMap] = useStored(`${prefix}.followupExcluded`, {})
  const [split, setSplit] = useStored(`${prefix}.followupSplit`, 'kelas')
  const [examName, setExamName] = useState('')
  const [fromData, setFromData] = useState(false)
  const [showUsername, setShowUsername] = useState(false)
  const [notice, setNotice] = useState({ type: '', text: '' })
  const [saving, setSaving] = useState(null)

  const setParam = (key, value) => {
    const next = new URLSearchParams(searchParams)
    if (value) next.set(key, value)
    else next.delete(key)
    setSearchParams(next, { replace: true })
  }
  const back = `${isAdminRole(user.role) ? '/admin' : '/guru'}/jadwal-ujian`
  const docs = data?.docs
  const start = times[date]?.start || '08:00'
  const end =
    times[date]?.end ||
    addMinutes(start, longestDuration(docs?.sessions.flatMap((s) => s.rooms) ?? []))
  const allSessions =
    type.id === 'susulan'
      ? (docs?.sessions ?? []).map((s) => makeupSession(s, { date, start, end }))
      : (docs?.sessions ?? [])
  // Susulan: centang disimpan per jam, jadi tiap sesi susulan di hari yang sama punya pesertanya sendiri.
  const excludedKey = [type.id, date, type.id === 'susulan' ? start : ''].join('|')
  const excluded = followup ? (excludedMap[excludedKey] ?? []) : []
  const candidates = filterSessions(allSessions, type.id === 'susulan' ? '' : sessionFilter)
  const sessions = followup ? withoutExcluded(candidates, excluded) : candidates
  const closed = type.id === 'susulan' ? sessions.flatMap(closedRooms) : []
  const timeError = type.id === 'susulan' && end <= start
  // Susulan/remedial: per kelas atau digabung = isian tempat per kelas dari ujian utama tidak dipakai.
  const perLab = !followup || split === 'lab'
  const sheetsOf = (session) =>
    followup && split === 'kelas'
      ? classSheets(session)
      : labSheets(session, perLab ? rooms : {}, placeLabs)
  const name = (examName || docs?.exam_name || 'UJIAN').toUpperCase()
  const day = dateParts(date)

  const setChoice = (assessmentId, picks) => {
    const next = { ...choices }
    if (picks) next[assessmentId] = picks
    else delete next[assessmentId]
    setChoices(next)
  }
  // Pengganti disimpan sebagai pengawas di sistem: ia ikut bisa membuka panel Pengawasan Ujian.
  const saveProctors = async (room, picks) => {
    setSaving(room.assessment.id)
    setNotice({ type: '', text: '' })
    try {
      const ids = picks.filter((pick) => pick !== MANUAL)
      await assessmentsApi.bulkSettings([room.assessment.id], { proctors: ids })
      setChoice(room.assessment.id, null)
      setNotice({
        type: 'success',
        text: `Pengawas ${room.classroom.name} – ${room.subject.name} disimpan; pengawas baru bisa membuka panel Pengawasan Ujian.`,
      })
      reload()
    } catch (err) {
      setNotice({ type: 'error', text: getErrorMessage(err) })
    } finally {
      setSaving(null)
    }
  }

  const sheetProps = (session, room) => ({
    session,
    room,
    day,
    name,
    year: docs.academic_year,
    head: data.head,
    // Kelas yang dibagi otomatis ke beberapa lab: ruangnya = lab hasil pembagian (tidak diketik).
    ...(allocatedLabs(session, room.classroom.id, rooms, placeLabs)
      ? { roomName: allocatedLabs(session, room.classroom.id, rooms, placeLabs), onRoomName: null }
      : {
          roomName: rooms[room.classroom.id] ?? '',
          onRoomName: (value) => setRooms({ ...rooms, [room.classroom.id]: value }),
        }),
    fill: fromData && room.assessment.started,
  })
  const signProps = (room) => ({
    room,
    choice: choices[room.assessment.id],
    teachers: docs.teachers,
    onChoice: (picks) => setChoice(room.assessment.id, picks),
    onSave: (picks) => saveProctors(room, picks),
    saving: saving === room.assessment.id,
    place: data.head.city,
    day,
  })

  // Lembar per LAB (Daftar Hadir & Berita Acara): pengawas = pengawas semua asesmen di lab itu (bisa diganti).
  const saveLabProctors = async (key, labRooms, picks) => {
    setSaving(key)
    setNotice({ type: '', text: '' })
    try {
      const ids = picks.filter((pick) => pick !== MANUAL)
      // Ditambahkan ke pengawas tiap asesmen di lab ini (pengawas lama tidak dihapus: kelas yang dipecah ke
      // beberapa lab tetap bisa diawasi dari lab lain).
      for (const room of labRooms) {
        const merged = [...new Set([...room.proctors.map((p) => p.id), ...ids])]
        await assessmentsApi.bulkSettings([room.assessment.id], { proctors: merged })
      }
      // Lembar susulan/remedial tidak memakai pengawas ujian utama, jadi pilihannya tetap disimpan di sini.
      if (!followup) setChoice(key, null)
      setNotice({
        type: 'success',
        text: 'Pengawas lab disimpan ke asesmen di lab itu; pengawas bisa membuka panel Pengawasan Ujian.',
      })
      reload()
    } catch (err) {
      setNotice({ type: 'error', text: getErrorMessage(err) })
    } finally {
      setSaving(null)
    }
  }
  const labProps = (session, sheet) => {
    const ids = new Set(sheet.entries.map((e) => e.classroom.id))
    const labRooms = sheet.rooms.filter((r) => ids.has(r.classroom.id))
    const byId = new Map()
    for (const room of labRooms) for (const p of room.proctors) byId.set(p.id, p)
    const key = `${followup ? type.id : 'lab'}|${date}|${session.time}|${placeKey(sheet.place)}|${sheet.classroom ? `kelas-${sheet.classroom.id}` : placeKey(sheet.title)}`
    const pseudo = {
      proctors: followup
        ? []
        : [...byId.values()].sort((a, b) => a.full_name.localeCompare(b.full_name, 'id')),
    }
    const chosen = (choices[key] ?? []).filter((pick) => pick !== MANUAL)
    return {
      session,
      sheet,
      labRooms,
      day,
      name,
      year: docs.academic_year,
      head: data.head,
      fill: fromData && labRooms.some((r) => r.assessment.started),
      examType: type,
      place: sheet.title
        ? null
        : {
            value: places[key] ?? '',
            onChange: (value) => setPlaces({ ...places, [key]: value }),
          },
      sign: {
        saved:
          followup &&
          labRooms.every((r) => chosen.every((id) => r.proctors.some((p) => p.id === id))),
        room: pseudo,
        choice: choices[key],
        teachers: docs.teachers,
        onChoice: (picks) => setChoice(key, picks),
        onSave: (picks) => saveLabProctors(key, labRooms, picks),
        saving: saving === key,
        place: data.head.city,
        day,
      },
    }
  }

  return (
    <div className="min-h-screen bg-slate-200 print:bg-white">
      <title>{`${DOCUMENT_KINDS.find((k) => k.id === kind)?.label} ${type.title} ${name} ${day.long}`}</title>
      <div className="sticky top-0 z-10 space-y-3 bg-white px-4 py-3 shadow-sm print:hidden">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-3">
            <Link
              to={back}
              className="inline-flex size-9 items-center justify-center rounded-full text-slate-700 ring-1 ring-slate-200 hover:bg-slate-100"
              aria-label="Kembali ke Jadwal Ujian"
            >
              <ArrowLeft className="size-4" aria-hidden="true" />
            </Link>
            <div>
              <h1 className="font-semibold text-slate-900">Dokumen Ujian</h1>
              <p className="text-xs text-slate-500">
                {followup
                  ? 'Hanya siswa yang wajib ikut, satu baris per siswa berisi semua mapelnya. Ruang dan pengawas diisi langsung di lembar.'
                  : 'Satu halaman per lab per sesi (isi Tempat & lab di bawah); kelas yang tempatnya belum diisi = satu halaman per kelas-mapel. Pengawas bisa diganti langsung di lembar.'}
              </p>
            </div>
          </div>
          <Button onClick={() => window.print()} disabled={!data || !sessions.length || timeError}>
            <Printer className="size-4" aria-hidden="true" /> Cetak / Simpan PDF
          </Button>
        </div>
        <div className="flex flex-wrap items-center gap-1" role="group" aria-label="Jenis ujian">
          <span className="mr-1 text-sm text-slate-600">Ujian:</span>
          {EXAM_TYPES.map((t) => (
            <button
              key={t.id}
              type="button"
              aria-pressed={type.id === t.id}
              onClick={() => {
                const next = new URLSearchParams(searchParams)
                next.set('ujian', t.id)
                next.delete('sesi')
                setSearchParams(next, { replace: true })
              }}
              className={`rounded-full px-3 py-1 text-sm font-medium ${
                type.id === t.id
                  ? 'bg-brand-50 text-brand-800 ring-2 ring-brand-600'
                  : 'text-slate-600 ring-1 ring-slate-200 hover:bg-slate-50'
              }`}
            >
              {t.label}
            </button>
          ))}
        </div>
        <div className="flex flex-wrap gap-1" role="tablist" aria-label="Jenis dokumen">
          {DOCUMENT_KINDS.map((k) => (
            <button
              key={k.id}
              type="button"
              role="tab"
              aria-selected={kind === k.id}
              onClick={() => setParam('jenis', k.id)}
              className={`rounded-lg px-3 py-1.5 text-sm font-medium ${
                kind === k.id
                  ? 'bg-brand-600 text-white'
                  : 'text-slate-600 ring-1 ring-slate-200 hover:bg-slate-50'
              }`}
            >
              {k.label}
            </button>
          ))}
        </div>
        <div className="grid gap-3 text-sm sm:grid-cols-2 lg:grid-cols-5">
          <Field label={`Tanggal ${type.title ? type.title.toLowerCase() : 'ujian'}`}>
            <input
              type="date"
              value={date}
              onChange={(e) => setParam('tanggal', e.target.value)}
              className={field}
            />
          </Field>
          <Field label="Kata di judul asesmen">
            <input
              value={keyword}
              onChange={(e) => setKeyword(e.target.value)}
              placeholder="mis. SAS"
              className={field}
            />
          </Field>
          {type.id === 'susulan' ? (
            <Field label="Jam susulan (mulai – selesai)">
              <span className="flex items-center gap-1">
                <input
                  type="time"
                  aria-label="Jam mulai susulan"
                  value={start}
                  onChange={(e) => setTimes({ ...times, [date]: { start: e.target.value } })}
                  className={field}
                />
                <input
                  type="time"
                  aria-label="Jam selesai susulan"
                  value={end}
                  onChange={(e) => setTimes({ ...times, [date]: { start, end: e.target.value } })}
                  className={field}
                />
              </span>
            </Field>
          ) : (
            <Field label="Sesi">
              <select
                value={sessionFilter}
                onChange={(e) => setParam('sesi', e.target.value)}
                className={field}
              >
                <option value="">Semua sesi</option>
                {(docs?.sessions ?? []).map((s) => (
                  <option key={s.time} value={s.time}>
                    {sessionLabel(s)} ({s.time}, {s.rooms.length} ruang)
                  </option>
                ))}
              </select>
            </Field>
          )}
          <Field label="Nama ujian">
            <input
              value={examName}
              onChange={(e) => setExamName(e.target.value)}
              placeholder={docs?.exam_name || 'Nama ujian'}
              className={field}
            />
          </Field>
          {kind === 'berita' && (
            <Field label="Ketua panitia (opsional)">
              <input
                value={chair.name}
                onChange={(e) => setChair({ ...chair, name: e.target.value })}
                placeholder="Nama, untuk kolom Mengetahui"
                className={field}
              />
            </Field>
          )}
        </div>
        <div className="flex flex-wrap gap-x-5 gap-y-1 text-sm text-slate-700">
          {kind !== 'lab' && (
            <label className="flex items-center gap-2">
              <input
                type="checkbox"
                className="size-4 rounded border-slate-300 text-brand-600"
                checked={fromData}
                onChange={(e) => setFromData(e.target.checked)}
              />
              Isi kehadiran dari data ujian (hanya sesi yang sudah dimulai; siswa yang membuka ujian
              = hadir)
            </label>
          )}
          {kind === 'lab' && (
            <label className="flex items-center gap-2">
              <input
                type="checkbox"
                className="size-4 rounded border-slate-300 text-brand-600"
                checked={showUsername}
                onChange={(e) => setShowUsername(e.target.checked)}
              />
              Tampilkan username login
            </label>
          )}
        </div>
        {followup && (
          <div
            className="flex flex-wrap items-center gap-1"
            role="group"
            aria-label="Pembagian lembar"
          >
            <span className="mr-1 text-sm text-slate-600">Lembar:</span>
            {SPLITS.map((s) => (
              <button
                key={s.id}
                type="button"
                aria-pressed={split === s.id}
                onClick={() => setSplit(s.id)}
                className={`rounded-full px-3 py-1 text-sm font-medium ${
                  split === s.id
                    ? 'bg-brand-50 text-brand-800 ring-2 ring-brand-600'
                    : 'text-slate-600 ring-1 ring-slate-200 hover:bg-slate-50'
                }`}
              >
                {s.label}
              </button>
            ))}
          </div>
        )}
        {timeError && <Alert type="error">Jam selesai susulan harus setelah jam mulai.</Alert>}
        {closed.length > 0 && (
          <Alert type="warning">
            Tenggat {closed.length} asesmen sudah lewat saat susulan dimulai, jadi siswa belum bisa
            mengerjakan. Perpanjang tenggatnya di Jadwal Ujian:{' '}
            {closed.map((r) => `${r.classroom.name} – ${r.subject.name}`).join(', ')}.
          </Alert>
        )}
        {type.id === 'remedial' && docs && (
          <RemedialNotes docs={docs} date={date} onDate={(value) => setParam('tanggal', value)} />
        )}
        {followup && docs && candidates.length > 0 && (
          <FollowupPicker
            sessions={candidates}
            excluded={excluded}
            onChange={(next) => setExcludedMap({ ...excludedMap, [excludedKey]: next })}
            hint={
              type.id === 'susulan'
                ? 'Centang mapel yang disusulkan pada jam ini. Untuk sesi susulan lain di hari yang sama, ubah jam mulainya: centangnya disimpan terpisah.'
                : 'Hilangkan centang peserta yang tidak ikut dicetak.'
            }
          />
        )}
        {docs && perLab && (
          <LabPicker
            classes={dayClasses(docs.sessions)}
            labs={rooms}
            onChange={(id, value) => setRooms({ ...rooms, [id]: value })}
            placeLabs={placeLabs}
            onPlaceLabs={(place, text) => setPlaceLabs({ ...placeLabs, [place]: text })}
          />
        )}
        {notice.text && <Alert type={notice.type}>{notice.text}</Alert>}
      </div>

      <div className="p-4 print:p-0">
        {error && (
          <div className="mx-auto max-w-3xl">
            <Alert type="error">{error}</Alert>
          </div>
        )}
        {loading && !data && (
          <div className="py-16 text-center text-brand-600">
            <Spinner className="size-8" />
          </div>
        )}
        {data && followup && sessions.length === 0 && (
          <p className="mx-auto max-w-3xl rounded-xl bg-white p-6 text-center text-sm text-slate-600 shadow-sm">
            {candidates.length
              ? 'Belum ada peserta yang dicentang.'
              : type.id === 'susulan'
                ? `Tidak ada siswa yang perlu susulan per ${day.long}: semua sudah ikut, atau ujian utamanya belum selesai.`
                : `Tidak ada peserta remedial yang dijadwalkan pada ${day.weekday}, ${day.long}.`}
          </p>
        )}
        {data && !followup && sessions.length === 0 && (
          <p className="mx-auto max-w-3xl rounded-xl bg-white p-6 text-center text-sm text-slate-600 shadow-sm">
            Tidak ada ujian terjadwal pada {day.weekday}, {day.long}
            {q.trim() ? ` dengan judul berisi “${q.trim()}”` : ''}. Dokumen dibuat dari asesmen yang
            terbit (atau sudah dijadwalkan panitia) dengan jam dibuka di tanggal ini.
          </p>
        )}
        {data &&
          kind === 'lab' &&
          sessions.map((session) =>
            sheetsOf(session).map((sheet) => (
              <LabSheet
                key={sheetKey(session, sheet)}
                session={session}
                sheet={sheet}
                day={day}
                name={name}
                year={docs.academic_year}
                head={data.head}
                showUsername={showUsername}
                examType={type}
                place={labProps(session, sheet).place}
              />
            )),
          )}
        {data &&
          kind !== 'lab' &&
          sessions.map((session) =>
            sheetsOf(session).map((sheet) => {
              // Kelas yang tempatnya belum diisi: tetap satu lembar per kelas-mapel.
              if (!sheet.title && !followup)
                return sheet.rooms.map((room) => {
                  const key = `${session.time}-${room.assessment.id}`
                  if (kind === 'berita')
                    return (
                      <MinutesSheet
                        key={key}
                        {...sheetProps(session, room)}
                        sign={signProps(room)}
                        chair={chair}
                        schoolName={data.head.official_name || data.head.school_name}
                      />
                    )
                  return (
                    <AttendanceSheet
                      key={key}
                      {...sheetProps(session, room)}
                      sign={signProps(room)}
                    />
                  )
                })
              const lab = labProps(session, sheet)
              const key = sheetKey(session, sheet)
              return kind === 'berita' ? (
                <LabMinutesSheet
                  key={key}
                  {...lab}
                  chair={chair}
                  schoolName={data.head.official_name || data.head.school_name}
                />
              ) : (
                <LabAttendanceSheet key={key} {...lab} />
              )
            }),
          )}
      </div>
    </div>
  )
}

/** Bantuan remedial: tanggal yang terjadwal, asesmen tanpa jadwal remedial, dan nilai yang belum lengkap. */
function RemedialNotes({ docs, date, onDate }) {
  return (
    <div className="space-y-2 text-sm">
      {docs.remedial_dates.length > 0 && (
        <p className="flex flex-wrap items-center gap-2 text-slate-600">
          Tanggal remedial terjadwal:
          {docs.remedial_dates.map((day) => (
            <button
              key={day}
              type="button"
              aria-pressed={day === date}
              onClick={() => onDate(day)}
              className={`rounded-full px-2.5 py-0.5 text-xs font-medium ring-1 ${
                day === date
                  ? 'bg-brand-600 text-white ring-brand-600'
                  : 'text-slate-700 ring-slate-300 hover:bg-slate-50'
              }`}
            >
              {dateParts(day).long}
            </button>
          ))}
        </p>
      )}
      {docs.unscheduled.length > 0 && (
        <Alert type="warning">
          Belum punya jadwal remedial, jadi tidak masuk dokumen (isi “Remedial dibuka” di Jadwal
          Ujian):{' '}
          {docs.unscheduled
            .map((u) => `${u.classroom} – ${u.subject} (${u.count} siswa)`)
            .join(', ')}
          .
        </Alert>
      )}
      {docs.waiting_grades > 0 && (
        <Alert type="warning">
          {docs.waiting_grades} pengerjaan masih menunggu nilai esai dari guru; siswanya belum bisa
          ditentukan remedial atau tidak.
        </Alert>
      )}
    </div>
  )
}

function Field({ label, children }) {
  return (
    <label className="block">
      <span className="mb-1 block text-xs font-medium text-slate-600">{label}</span>
      {children}
    </label>
  )
}

/** Kop ringkas (Daftar Hadir & Daftar Lab), agar 30-an baris siswa muat satu halaman. */
function CompactHead({ head }) {
  return (
    <header className="flex items-center gap-3 border-b-2 border-slate-800 pb-2">
      {head.logo_url ? (
        <img src={apiUrl(head.logo_url)} alt="" className="size-12 shrink-0 object-contain" />
      ) : (
        <DefaultLogo className="size-12 shrink-0" label="" name={head.school_name} />
      )}
      <div className="leading-tight">
        {head.foundation && <p className="text-[11px] uppercase">{head.foundation}</p>}
        <p className="text-sm font-bold uppercase">{head.official_name || head.school_name}</p>
        {head.address && <p className="text-[10px]">{head.address}</p>}
      </div>
    </header>
  )
}

function RoomInput({ value, onChange }) {
  if (!onChange) return <span className="font-semibold">{value}</span>
  return (
    <>
      <input
        aria-label="Ruang / lab"
        value={value}
        onChange={(e) => onChange(e.target.value)}
        placeholder="ketik ruang/lab"
        className={`${printedInput} font-semibold ${value.trim() ? '' : 'print:hidden'}`}
      />
      {/* Belum diisi: titik-titik di kertas agar bisa ditulis tangan. */}
      {!value.trim() && <span className="hidden print:inline">..............................</span>}
    </>
  )
}

/** Tabel identitas ruang: mapel, kelas, hari/tanggal, sesi & waktu, ruang. */
function RoomInfo({ session, room, day, roomName, onRoomName }) {
  const rows = [
    ['Mata Pelajaran', room.subject.name],
    ['Kelas', room.classroom.name],
    ['Hari / Tanggal', `${day.weekday}, ${day.long}`],
    ['Sesi / Waktu', `${sessionLabel(session)} · ${roomTime(room.assessment)} WIB`],
    ['Ruang / Lab', <RoomInput key="room" value={roomName} onChange={onRoomName} />],
  ]
  return (
    <table className="mb-3 w-full text-xs">
      <tbody>
        {rows.map(([label, value]) => (
          <tr key={label}>
            <td className="w-32 py-0.5">{label}</td>
            <td className="w-3">:</td>
            <td className="font-semibold">{value}</td>
          </tr>
        ))}
      </tbody>
    </table>
  )
}

function DraftWarning({ room }) {
  if (room.assessment.is_published) return null
  return (
    <p className="mb-2 rounded bg-amber-50 px-2 py-1 text-xs text-amber-800 print:hidden">
      Asesmen ini masih DRAF (sudah dijadwalkan panitia, belum diterbitkan).
    </p>
  )
}

function AttendanceSheet({
  session,
  room,
  day,
  name,
  year,
  head,
  roomName,
  onRoomName,
  fill,
  sign,
}) {
  const counts = attendance(room.students)
  return (
    <article className={`${page} text-xs`}>
      <CompactHead head={head} />
      <h2 className="mt-3 text-center text-sm font-bold uppercase">Daftar Hadir Peserta</h2>
      <p className="mb-3 text-center text-xs font-semibold uppercase">
        {name} · Tahun Ajaran {year}
      </p>
      <DraftWarning room={room} />
      <RoomInfo {...{ session, room, day, roomName, onRoomName }} />
      <table className="w-full border-collapse text-[11px]">
        <thead>
          <tr className="bg-slate-100">
            <th className={`${cell} w-8`}>No</th>
            <th className={`${cell} w-24`}>NIS</th>
            <th className={cell}>Nama Peserta</th>
            <th className={cell} colSpan={2}>
              Tanda Tangan
            </th>
            <th className={`${cell} w-24`}>Ket.</th>
          </tr>
        </thead>
        <tbody>
          {room.students.map((student, index) => {
            const number = index + 1
            return (
              <tr key={student.id} className="h-[6.2mm] break-inside-avoid">
                <td className={`${cell} text-center`}>{number}</td>
                <td className={cell}>{student.nis || '-'}</td>
                <td className={cell}>{student.full_name}</td>
                <td className={`${cell} w-[27mm] text-[10px]`}>{number % 2 ? `${number}.` : ''}</td>
                <td className={`${cell} w-[27mm] text-[10px]`}>{number % 2 ? '' : `${number}.`}</td>
                <td className={cell}>{fill && student.status === 'absent' ? 'Tidak hadir' : ''}</td>
              </tr>
            )
          })}
        </tbody>
      </table>
      <div className="mt-3 flex flex-wrap items-start justify-between gap-4 break-inside-avoid">
        <table className="text-xs">
          <tbody>
            <tr>
              <td className="pr-2">Jumlah peserta</td>
              <td>: {counts.total} orang</td>
            </tr>
            <tr>
              <td className="pr-2">Hadir</td>
              <td>: {fill ? counts.present : '........'} orang</td>
            </tr>
            <tr>
              <td className="pr-2">Tidak hadir</td>
              <td>: {fill ? counts.absent.length : '........'} orang</td>
            </tr>
          </tbody>
        </table>
        <ProctorSignatures {...sign} />
      </div>
    </article>
  )
}

function MinutesSheet({
  session,
  room,
  day,
  name,
  year,
  head,
  roomName,
  onRoomName,
  fill,
  sign,
  chair,
  schoolName,
}) {
  const counts = attendance(room.students)
  const [start, end] = roomTime(room.assessment).split(' – ')
  const blank = '..........'
  return (
    <article className={`${page} text-[13px] leading-relaxed`}>
      <LetterheadHeader head={head} />
      <h2 className="mt-4 text-center text-base font-bold uppercase">Berita Acara Pelaksanaan</h2>
      <p className="text-center font-bold uppercase">{name}</p>
      <p className="mb-4 text-center font-bold uppercase">Tahun Ajaran {year}</p>
      <DraftWarning room={room} />
      <p className="mb-3 text-justify">
        Pada hari ini <b>{day.weekday}</b> tanggal <b>{day.words.day}</b> bulan{' '}
        <b>{day.words.month}</b> tahun <b>{day.words.year}</b> ({day.long}), di {schoolName}, telah
        diselenggarakan {name} mata pelajaran <b>{room.subject.name}</b> untuk kelas{' '}
        <b>{room.classroom.name}</b>, {sessionLabel(session)}, mulai pukul <b>{start}</b> sampai
        pukul <b>{end}</b> WIB.
      </p>
      <table className="mb-3 w-full">
        <tbody>
          <tr>
            <td className="w-6 align-top">1.</td>
            <td className="w-64 align-top">Ruang / Lab</td>
            <td className="w-3 align-top">:</td>
            <td>
              <RoomInput value={roomName} onChange={onRoomName} />
            </td>
          </tr>
          <tr>
            <td>2.</td>
            <td>Jumlah peserta seharusnya</td>
            <td>:</td>
            <td>{counts.total} orang</td>
          </tr>
          <tr>
            <td>3.</td>
            <td>Jumlah peserta hadir</td>
            <td>:</td>
            <td>{fill ? counts.present : blank} orang</td>
          </tr>
          <tr>
            <td>4.</td>
            <td>Jumlah peserta tidak hadir</td>
            <td>:</td>
            <td>{fill ? counts.absent.length : blank} orang</td>
          </tr>
          <tr>
            <td className="align-top">5.</td>
            <td className="align-top">Nama peserta tidak hadir (NIS)</td>
            <td className="align-top">:</td>
            <td>
              {fill ? (
                counts.absent.length ? (
                  <ol className="list-decimal pl-4">
                    {counts.absent.map((s) => (
                      <li key={s.id}>
                        {s.full_name} ({s.nis || '-'})
                      </li>
                    ))}
                  </ol>
                ) : (
                  'Nihil'
                )
              ) : (
                <DottedLines count={3} />
              )}
            </td>
          </tr>
        </tbody>
      </table>
      <p className="mb-1">6. Catatan selama pelaksanaan ujian:</p>
      <DottedLines count={5} />
      <p className="mt-3 mb-6">
        Demikian berita acara ini dibuat dengan sesungguhnya untuk dipergunakan sebagaimana
        mestinya.
      </p>
      <div className="flex items-start justify-between gap-6 break-inside-avoid">
        {chair.name ? (
          <div className="w-56 text-center">
            <p>Mengetahui,</p>
            <p>Ketua Panitia</p>
            <div className="h-16" />
            <p className="font-semibold underline">{chair.name}</p>
          </div>
        ) : (
          <span />
        )}
        <ProctorSignatures {...sign} />
      </div>
    </article>
  )
}

/** Kelas & mapel di satu lab: [{ classroom, subjects, students, total }]. */
function labClasses(sheet, labRooms) {
  return sheet.entries.map((entry) => ({
    ...entry,
    subjects: labRooms
      .filter((r) => r.classroom.id === entry.classroom.id)
      .map((r) => r.subject.name)
      .join(', '),
  }))
}

function LabInfo({ session, sheet, labRooms, day, examType, place }) {
  const classes = labClasses(sheet, labRooms)
  const rows = [
    ['Hari / Tanggal', `${day.weekday}, ${day.long}`],
    ['Sesi / Waktu', `${sessionLabel(session)} · ${sessionTime(sheet)} WIB`],
    [
      'Ruang / Lab',
      place ? (
        <RoomInput key="room" {...place} />
      ) : (
        `${sheet.title}${placeKey(sheet.place) !== placeKey(sheet.title) ? ` (${sheet.place})` : ''}`
      ),
    ],
    // Susulan & remedial: mapel tiap siswa ada di tabel, cukup sebut kelasnya.
    examType.title
      ? ['Kelas', classes.map((c) => c.classroom.name).join(', ')]
      : [
          'Kelas / Mapel',
          classes
            .map(
              (c) =>
                `${c.classroom.name} – ${c.subjects}${c.students.length < c.total ? ` (${c.students.length} dari ${c.total} siswa)` : ''}`,
            )
            .join('; '),
        ],
  ]
  return (
    <table className="mb-3 w-full text-xs">
      <tbody>
        {rows.map(([label, value]) => (
          <tr key={label}>
            <td className="w-32 py-0.5 align-top">{label}</td>
            <td className="w-3 align-top">:</td>
            <td className="font-semibold">{value}</td>
          </tr>
        ))}
      </tbody>
    </table>
  )
}

/** Daftar Hadir satu LAB di satu sesi (semua kelas di lab itu), ditandatangani pengawas lab. */
function LabAttendanceSheet({
  session,
  sheet,
  labRooms,
  day,
  name,
  year,
  head,
  fill,
  sign,
  examType,
  place,
}) {
  const followup = Boolean(examType.title)
  const students = followup
    ? followupRows(sheet)
    : sheet.entries.flatMap((e) => e.students.map((s) => ({ ...s, classroom: e.classroom })))
  const note = (student) => {
    if (!fill) return ''
    if (student.status === 'absent') return 'Tidak hadir'
    return student.missed?.length ? `Tidak ikut: ${student.missed.join(', ')}` : ''
  }
  const counts = attendance(students)
  return (
    <article className={`${page} text-xs`}>
      <CompactHead head={head} />
      <h2 className="mt-3 text-center text-sm font-bold uppercase">
        Daftar Hadir Peserta {examType.title}
      </h2>
      <p className="mb-3 text-center text-xs font-semibold uppercase">
        {name} · Tahun Ajaran {year}
      </p>
      <LabInfo {...{ session, sheet, labRooms, day, examType, place }} />
      <table className="w-full border-collapse text-[11px]">
        <thead>
          <tr className="bg-slate-100">
            <th className={`${cell} w-8`}>No</th>
            <th className={`${cell} w-20`}>NIS</th>
            <th className={cell}>Nama Peserta</th>
            <th className={`${cell} w-16`}>Kelas</th>
            {followup && <th className={`${cell} w-36`}>Mata Pelajaran</th>}
            <th className={cell} colSpan={2}>
              Tanda Tangan
            </th>
            <th className={`${cell} w-20`}>Ket.</th>
          </tr>
        </thead>
        <tbody>
          {students.map((student, index) => {
            const number = index + 1
            return (
              <tr key={student.id} className="h-[6.2mm] break-inside-avoid">
                <td className={`${cell} text-center`}>{number}</td>
                <td className={cell}>{student.nis || '-'}</td>
                <td className={cell}>{student.full_name}</td>
                <td className={`${cell} whitespace-nowrap`}>{student.classroom.name}</td>
                {followup && <td className={cell}>{student.subjects.join(', ')}</td>}
                <td className={`${cell} w-[24mm] text-[10px]`}>{number % 2 ? `${number}.` : ''}</td>
                <td className={`${cell} w-[24mm] text-[10px]`}>{number % 2 ? '' : `${number}.`}</td>
                <td className={cell}>{note(student)}</td>
              </tr>
            )
          })}
        </tbody>
      </table>
      <div className="mt-3 flex flex-wrap items-start justify-between gap-4 break-inside-avoid">
        <table className="text-xs">
          <tbody>
            <tr>
              <td className="pr-2">Jumlah peserta</td>
              <td>: {counts.total} orang</td>
            </tr>
            <tr>
              <td className="pr-2">Hadir</td>
              <td>: {fill ? counts.present : '........'} orang</td>
            </tr>
            <tr>
              <td className="pr-2">Tidak hadir</td>
              <td>: {fill ? counts.absent.length : '........'} orang</td>
            </tr>
          </tbody>
        </table>
        <ProctorSignatures {...sign} />
      </div>
    </article>
  )
}

/** Berita Acara satu LAB di satu sesi: rekap per kelas-mapel, ditandatangani pengawas lab. */
function LabMinutesSheet({
  session,
  sheet,
  labRooms,
  day,
  name,
  year,
  head,
  fill,
  sign,
  chair,
  schoolName,
  examType,
  place,
}) {
  const followup = Boolean(examType.title)
  const recap = followup
    ? followupRecap(sheet)
    : labClasses(sheet, labRooms).map((c) => ({
        key: c.classroom.id,
        classroom: c.classroom,
        subjects: c.subjects,
        counts: attendance(c.students),
      }))
  const sum = (pick) => recap.reduce((total, row) => total + pick(row.counts), 0)
  // Susulan/remedial: satu siswa bisa tidak ikut beberapa mapel, jadi ditulis per siswa dengan mapelnya.
  const absentees = followup
    ? followupRows(sheet)
        .filter((s) => s.missed.length)
        .map((s) => ({ ...s, className: s.classroom.name, detail: `: ${s.missed.join(', ')}` }))
    : recap.flatMap((row) =>
        row.counts.absent.map((s) => ({ ...s, className: row.classroom.name, detail: '' })),
      )
  const [start, end] = sessionTime(sheet).split(' – ')
  const placeName = `${sheet.title}${placeKey(sheet.place) !== placeKey(sheet.title) ? ` (${sheet.place})` : ''}`
  return (
    <article className={`${page} text-[13px] leading-relaxed`}>
      <LetterheadHeader head={head} />
      <h2 className="mt-4 text-center text-base font-bold uppercase">
        Berita Acara Pelaksanaan {followup && `Ujian ${examType.title}`}
      </h2>
      <p className="text-center font-bold uppercase">{name}</p>
      <p className="mb-4 text-center font-bold uppercase">Tahun Ajaran {year}</p>
      <p className="mb-3 text-justify">
        Pada hari ini <b>{day.weekday}</b> tanggal <b>{day.words.day}</b> bulan{' '}
        <b>{day.words.month}</b> tahun <b>{day.words.year}</b> ({day.long}), di {schoolName}, ruang{' '}
        {place ? (
          <span className="inline-block w-40">
            <RoomInput {...place} />
          </span>
        ) : (
          <b>{placeName}</b>
        )}
        , telah diselenggarakan {followup && `ujian ${examType.title.toLowerCase()} `}
        {name}
        {session.label ? '' : ` ${sessionLabel(session)}`}, mulai pukul <b>{start}</b> sampai pukul{' '}
        <b>{end}</b> WIB, dengan peserta sebagai berikut:
      </p>
      <table className="mb-3 w-full border-collapse text-xs">
        <thead>
          <tr className="bg-slate-100">
            {['No', 'Kelas', 'Mata Pelajaran', 'Seharusnya', 'Hadir', 'Tidak hadir'].map((t) => (
              <th key={t} className={cell}>
                {t}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {recap.map(({ key, classroom, subjects, counts }, index) => (
            <tr key={key}>
              <td className={`${cell} text-center`}>{index + 1}</td>
              <td className={cell}>{classroom.name}</td>
              <td className={cell}>{subjects}</td>
              <td className={`${cell} text-center`}>{counts.total}</td>
              <td className={`${cell} text-center`}>{fill ? counts.present : ''}</td>
              <td className={`${cell} text-center`}>{fill ? counts.absent.length : ''}</td>
            </tr>
          ))}
          <tr className="font-semibold">
            <td className={cell} colSpan={3}>
              Jumlah{followup && ` (${followupRows(sheet).length} siswa)`}
            </td>
            <td className={`${cell} text-center`}>{sum((c) => c.total)}</td>
            <td className={`${cell} text-center`}>{fill ? sum((c) => c.present) : ''}</td>
            <td className={`${cell} text-center`}>{fill ? sum((c) => c.absent.length) : ''}</td>
          </tr>
        </tbody>
      </table>
      <p className="mb-1">Nama peserta tidak hadir (kelas, NIS):</p>
      {fill ? (
        absentees.length ? (
          <ol className="mb-2 list-decimal pl-6">
            {absentees.map((s) => (
              <li key={s.id}>
                {s.full_name} ({s.className}, {s.nis || '-'}){s.detail}
              </li>
            ))}
          </ol>
        ) : (
          <p className="mb-2">Nihil</p>
        )
      ) : (
        <DottedLines count={3} />
      )}
      <p className="mt-2 mb-1">Catatan selama pelaksanaan ujian:</p>
      <DottedLines count={4} />
      <p className="mt-3 mb-6">
        Demikian berita acara ini dibuat dengan sesungguhnya untuk dipergunakan sebagaimana
        mestinya.
      </p>
      <div className="flex items-start justify-between gap-6 break-inside-avoid">
        {chair.name ? (
          <div className="w-56 text-center">
            <p>Mengetahui,</p>
            <p>Ketua Panitia</p>
            <div className="h-16" />
            <p className="font-semibold underline">{chair.name}</p>
          </div>
        ) : (
          <span />
        )}
        <ProctorSignatures {...sign} />
      </div>
    </article>
  )
}

function DottedLines({ count }) {
  return Array.from({ length: count }, (_, i) => (
    <div key={i} className="h-6 border-b border-dotted border-slate-500" />
  ))
}

/**
 * Daftar siswa untuk ditempel di lab: satu lembar per SESI per LAB (tempat duduk bebas; tanpa mapel), siswa
 * per kelas. Kelas yang dipecah ke beberapa lab ditulis "N dari total siswa".
 */
function LabSheet({ session, sheet, day, name, year, head, showUsername, examType, place }) {
  const { entries } = sheet
  const followup = Boolean(examType.title)
  const subjects = followup
    ? new Map(followupRows(sheet).map((row) => [row.id, row.subjects.join(', ')]))
    : null
  const total = entries.reduce((sum, e) => sum + e.students.length, 0)
  const table = (students, offset) => (
    <table className="w-full border-collapse text-[13px]">
      <thead>
        <tr className="bg-slate-100">
          <th className={`${cell} w-9`}>No</th>
          <th className={`${cell} w-24`}>NIS</th>
          <th className={cell}>Nama Siswa</th>
          {followup && <th className={cell}>Mata Pelajaran</th>}
          {showUsername && <th className={cell}>Username</th>}
        </tr>
      </thead>
      <tbody>
        {students.map((student, index) => (
          <tr key={student.id} className="break-inside-avoid">
            <td className={`${cell} text-center`}>{offset + index + 1}</td>
            <td className={cell}>{student.nis || '-'}</td>
            <td className={cell}>{student.full_name}</td>
            {followup && <td className={cell}>{subjects.get(student.id)}</td>}
            {showUsername && <td className={cell}>{student.username}</td>}
          </tr>
        ))}
      </tbody>
    </table>
  )
  return (
    <article className={page}>
      <CompactHead head={head} />
      <p className="mt-3 text-center text-sm font-semibold uppercase">
        Daftar Peserta {examType.title} {name} · {year}
      </p>
      <div className="my-4 rounded-xl border-4 border-slate-900 p-4 text-center">
        <p className="text-5xl font-extrabold tracking-wide uppercase">{sessionLabel(session)}</p>
        <p className="mt-1 text-2xl font-bold">{sessionTime(sheet)} WIB</p>
        {sheet.title ? (
          <p className="mt-2 text-3xl font-extrabold uppercase">{sheet.title}</p>
        ) : followup ? (
          <input
            aria-label="Ruang / lab"
            value={place.value}
            onChange={(e) => place.onChange(e.target.value)}
            placeholder="ketik ruang/lab"
            className={`${printedInput} mt-2 text-center text-3xl font-extrabold uppercase`}
          />
        ) : (
          <p className="mt-2 text-sm text-red-600 print:hidden">
            Tempat kelas-kelas ini belum diisi (isi di bagian “Tempat & lab” di atas).
          </p>
        )}
        {sheet.capacity && sheet.place !== sheet.title && (
          <p className="text-sm uppercase">{sheet.place}</p>
        )}
        <p className="mt-2 text-sm">
          {day.weekday}, {day.long} · Kelas {entries.map((e) => e.classroom.name).join(', ')} ·{' '}
          {total} peserta
          {sheet.capacity ? ` · ${sheet.capacity} komputer` : ''}
          {sheet.over ? ` · ${sheet.over} siswa memakai laptop` : ''}
        </p>
      </div>
      {entries.map(({ classroom, students, total: classSize }) => {
        // Tabel susulan/remedial berkolom mapel, terlalu lebar untuk dua kolom.
        const [left, right] = followup ? [students, []] : splitColumns(students)
        return (
          <section key={classroom.id} className="mb-4 break-inside-avoid">
            <h3 className="mb-1 text-base font-bold">
              Kelas {classroom.name}{' '}
              <span className="text-sm font-normal">
                (
                {students.length < classSize
                  ? `${students.length} dari ${classSize}`
                  : students.length}{' '}
                siswa)
              </span>
            </h3>
            {right.length ? (
              <div className="grid grid-cols-2 gap-3">
                {table(left, 0)}
                {table(right, left.length)}
              </div>
            ) : (
              table(left, 0)
            )}
          </section>
        )
      })}
    </article>
  )
}

/**
 * Kolom tanda tangan pengawas. Bawaan = pengawas yang diisi panitia di Jadwal Ujian; di layar setiap kolom
 * bisa diganti guru lain atau dikosongkan (ditulis tangan), dan pilihan itu bisa disimpan ke sistem.
 */
function ProctorSignatures({
  room,
  choice,
  teachers,
  onChoice,
  onSave,
  saving,
  saved = false,
  place,
  day,
}) {
  const slots = proctorSlots(room, choice, teachers)
  const picks = slots.map((slot) => slot?.id ?? MANUAL)
  const update = (next) => onChoice(next)
  const savedIds = new Set(room.proctors.map((p) => p.id))
  return (
    <div className="ml-auto text-center text-xs">
      <p>
        {place ? `${place}, ` : ''}
        {day.long}
      </p>
      <div className="flex justify-end gap-6">
        {slots.map((slot, index) => (
          <div key={index} className="w-48">
            <p>Pengawas{slots.length > 1 ? ` ${index + 1}` : ''},</p>
            <div className="h-14" />
            <p className="font-semibold underline">
              {slot ? slot.full_name : '(....................................)'}
            </p>
            <p>{slot ? (slot.nip ? `NIP. ${slot.nip}` : '') : 'NIP. ........................'}</p>
            <div className="mt-1 flex items-center gap-1 print:hidden">
              <select
                aria-label={`Pengawas ${index + 1}`}
                value={picks[index]}
                onChange={(e) => {
                  const next = [...picks]
                  next[index] = e.target.value === MANUAL ? MANUAL : Number(e.target.value)
                  update(next)
                }}
                className="min-w-0 flex-1 rounded-lg border-slate-300 py-1 text-xs"
              >
                <option value={MANUAL}>— Kosongkan (tulis tangan) —</option>
                {room.proctors.length > 0 && (
                  <optgroup label="Pengawas dari Jadwal Ujian">
                    {room.proctors.map((p) => (
                      <option key={p.id} value={p.id}>
                        {p.full_name}
                      </option>
                    ))}
                  </optgroup>
                )}
                <optgroup label="Guru lain (pengganti)">
                  {teachers
                    .filter((t) => !savedIds.has(t.id))
                    .map((t) => (
                      <option key={t.id} value={t.id}>
                        {t.full_name}
                      </option>
                    ))}
                </optgroup>
              </select>
              {slots.length > 1 && (
                <button
                  type="button"
                  onClick={() => update(picks.filter((_, i) => i !== index))}
                  className="rounded p-1 text-slate-500 hover:bg-slate-100"
                  aria-label={`Hapus kolom pengawas ${index + 1}`}
                >
                  <Trash2 className="size-3.5" aria-hidden="true" />
                </button>
              )}
            </div>
          </div>
        ))}
      </div>
      <div className="mt-2 flex flex-wrap justify-end gap-2 print:hidden">
        {slots.length < 3 && (
          <Button size="sm" variant="ghost" onClick={() => update([...picks, MANUAL])}>
            <Plus className="size-3.5" aria-hidden="true" /> Kolom pengawas
          </Button>
        )}
        {choice && (
          <Button size="sm" variant="ghost" onClick={() => onChoice(null)}>
            <RotateCcw className="size-3.5" aria-hidden="true" />{' '}
            {room.proctors.length ? 'Sesuai jadwal' : 'Kosongkan'}
          </Button>
        )}
        {proctorsChanged(room, choice) && !saved && (
          <Button
            size="sm"
            variant="secondary"
            loading={saving}
            onClick={() => onSave(picks)}
            title="Pengawas pengganti ikut bisa membuka panel Pengawasan Ujian"
          >
            <Save className="size-3.5" aria-hidden="true" /> Simpan sebagai pengawas di sistem
          </Button>
        )}
      </div>
    </div>
  )
}
