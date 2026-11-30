import { FileWarning, History } from 'lucide-react'
import { useState } from 'react'
import { lettersApi, monitoringApi } from '../../api/monitoring'
import Alert from '../../components/Alert'
import Button from '../../components/Button'
import Modal from '../../components/Modal'
import StatusBadge, { RateBar } from '../../components/monitoring/StatusBadge'
import Spinner from '../../components/Spinner'
import useFetch from '../../hooks/useFetch'
import {
  formatDateTime,
  formatJp,
  formatProgress,
  officialJpLabel,
  periodLabel,
} from '../../utils/monitoring'
import LetterFormModal from './LetterFormModal'
import { LetterList, LetterViewModal } from './LettersTab'

const load = (params) => (params.id ? monitoringApi.teacher(params) : Promise.resolve(null))
const loadLetters = ({ id }) => (id ? lettersApi.list({ teacher: id }) : Promise.resolve([]))

// Rincian satu guru: capaian indikator, JP, rincian per kelas-mapel, riwayat aktivitas & surat
// teguran. Kepala Sekolah (`canIssue`) bisa membuat surat teguran dari sini.
export default function TeacherDetailModal({ id, params, canIssue, onClose }) {
  const { data, error, loading } = useFetch(load, { ...params, id })
  const letters = useFetch(loadLetters, { id })
  const [writing, setWriting] = useState(null)
  const [openLetter, setOpenLetter] = useState(null)
  const teacher = data?.teacher
  return (
    <Modal
      open={Boolean(id)}
      onClose={onClose}
      title={teacher?.full_name ?? 'Rincian guru'}
      size="lg"
    >
      {error && <Alert type="error">{error}</Alert>}
      {(loading || !data) && !error && (
        <div className="py-10 text-center text-brand-600">
          <Spinner className="size-6" />
        </div>
      )}
      {data && !loading && (
        <div className="space-y-6">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <p className="text-sm text-slate-500">
              {periodLabel(data.period)}
              {teacher.nip && ` · NIP ${teacher.nip}`}
            </p>
            <div className="flex items-center gap-3">
              <span className="text-2xl font-bold text-slate-900">
                {teacher.score == null ? '–' : Math.round(teacher.score)}
              </span>
              <StatusBadge
                status={teacher.status}
                level={teacher.status_level}
                bandCount={data.bands.length}
              />
            </div>
          </div>

          {teacher.jp && (
            <section className="rounded-xl bg-slate-50 p-3 ring-1 ring-slate-200">
              <p className="text-xs font-medium tracking-wide text-slate-500 uppercase">
                JP terlaksana
              </p>
              <p className="text-xl font-bold text-slate-900 tabular-nums">
                {formatJp(teacher.jp)}
              </p>
              <p className="text-xs text-slate-500">{officialJpLabel(teacher.jp)}</p>
            </section>
          )}

          <section>
            <h3 className="mb-2 font-semibold text-slate-900">Capaian indikator</h3>
            <div className="overflow-x-auto">
              <table className="w-full text-sm">
                <thead className="text-left text-xs text-slate-500">
                  <tr>
                    <th className="py-1 pr-3 font-medium">Indikator</th>
                    <th className="py-1 pr-3 font-medium">Bobot</th>
                    <th className="py-1 pr-3 font-medium">Tercapai / target</th>
                    <th className="w-48 py-1 font-medium">Capaian</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {(teacher.indicators ?? []).map((item) => (
                    <tr key={item.code}>
                      <td className="py-2 pr-3 text-slate-800">{item.label}</td>
                      <td className="py-2 pr-3 tabular-nums">{item.weight}%</td>
                      <td className="py-2 pr-3 tabular-nums">
                        {formatProgress(item.achieved, item.target)}
                      </td>
                      <td className="py-2">
                        <RateBar value={item.rate} label={item.label} />
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>

          <section>
            <h3 className="mb-2 font-semibold text-slate-900">Per kelas-mapel</h3>
            {data.assignments.length === 0 ? (
              <p className="text-sm text-slate-500">Belum mengampu kelas di tahun ajaran aktif.</p>
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full text-sm">
                  <thead className="text-left text-xs text-slate-500">
                    <tr>
                      <th className="py-1 pr-3 font-medium">Kelas – Mapel</th>
                      <th className="py-1 pr-3 font-medium">Presensi diisi</th>
                      <th className="py-1 pr-3 font-medium">JP</th>
                      <th className="py-1 pr-3 font-medium">Materi</th>
                      <th className="py-1 pr-3 font-medium">Tugas</th>
                      <th className="py-1 pr-3 font-medium">Penilaian</th>
                      <th className="py-1 font-medium">Kuis</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100 tabular-nums">
                    {data.assignments.map((row) => (
                      <tr key={row.id}>
                        <td className="py-2 pr-3 text-slate-800">
                          {row.classroom} – {row.subject}
                        </td>
                        <td className="py-2 pr-3">
                          {row.meetings_recorded} / {row.meetings_scheduled}
                        </td>
                        <td className="py-2 pr-3 whitespace-nowrap">
                          {row.jp?.recorded ?? 0} / {row.jp?.scheduled ?? 0}
                        </td>
                        <td className="py-2 pr-3">{row.counts.materi}</td>
                        <td className="py-2 pr-3">{row.counts.tugas}</td>
                        <td className="py-2 pr-3">{row.counts.nilai}</td>
                        <td className="py-2">{row.counts.kuis}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </section>

          <section>
            <div className="mb-2 flex flex-wrap items-center justify-between gap-2">
              <h3 className="flex items-center gap-2 font-semibold text-slate-900">
                <FileWarning className="size-4 text-brand-600" aria-hidden="true" /> Surat teguran
              </h3>
              {canIssue && (
                <Button size="sm" onClick={() => setWriting(teacher.id)}>
                  Buat Surat Teguran
                </Button>
              )}
            </div>
            {letters.error ? (
              <Alert type="error">{letters.error}</Alert>
            ) : (
              <LetterList letters={letters.data ?? []} onOpen={setOpenLetter} />
            )}
          </section>

          <section>
            <h3 className="mb-2 flex items-center gap-2 font-semibold text-slate-900">
              <History className="size-4 text-brand-600" aria-hidden="true" /> Riwayat aktivitas
            </h3>
            {data.history.length === 0 ? (
              <p className="text-sm text-slate-500">Tidak ada aktivitas di periode ini.</p>
            ) : (
              <ol className="max-h-80 space-y-2 overflow-y-auto pr-1">
                {data.history.map((event, index) => (
                  <li key={index} className="rounded-lg bg-slate-50 px-3 py-2 text-sm">
                    <p className="flex flex-wrap justify-between gap-2">
                      <span className="font-medium text-slate-800">{event.title}</span>
                      <span className="text-xs text-slate-500">{formatDateTime(event.at)}</span>
                    </p>
                    {event.detail && <p className="text-xs text-slate-600">{event.detail}</p>}
                  </li>
                ))}
              </ol>
            )}
          </section>
        </div>
      )}
      <LetterFormModal
        key={`form-${writing ?? 'none'}`}
        teacherId={writing}
        params={params}
        onClose={() => setWriting(null)}
        onIssued={letters.reload}
      />
      <LetterViewModal
        key={`letter-${openLetter?.id ?? 'none'}`}
        letter={openLetter}
        canIssue={canIssue}
        onClose={() => setOpenLetter(null)}
        onChanged={letters.reload}
      />
    </Modal>
  )
}
