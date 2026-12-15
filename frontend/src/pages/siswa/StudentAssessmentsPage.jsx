import { useState } from 'react'
import { assessmentsApi } from '../../api/assessments'
import Alert from '../../components/Alert'
import EmptyState from '../../components/EmptyState'
import ExamTicket from '../../components/sas/ExamTicket'
import ExamTimeline from '../../components/sas/ExamTimeline'
import NextExamCard from '../../components/sas/NextExamCard'
import ProgressCard from '../../components/sas/ProgressCard'
import SasHeader from '../../components/sas/SasHeader'
import Spinner from '../../components/Spinner'
import useFetch from '../../hooks/useFetch'
import useServerClock from '../../hooks/useServerClock'
import { ALL } from '../../utils/academic'
import {
  clockOffset,
  countByStatus,
  FILTERS,
  nextExam,
  sasStatus,
  sortBySchedule,
} from '../../utils/sasSchedule'

// Selisih jam server dihitung tepat saat respons tiba (sebelum jeda render).
const loadAssessments = (params) =>
  assessmentsApi.list(params).then((data) => ({ ...data, offset: clockOffset(data.server_time) }))

// Halaman "Sumatif Akhir Semester" siswa: semua asesmen terbit untuk kelasnya, mengikuti jadwal
// (jam dibuka & tenggat) yang diatur guru/panitia. Status dihitung dari jam SERVER dan berganti
// sendiri tiap detik. Mengerjakan, token kartu, dan hasil tetap di halaman detail /siswa/asesmen/:id.
export default function StudentAssessmentsPage() {
  const [filter, setFilter] = useState('all')
  const assessments = useFetch(loadAssessments, { ...ALL, ordering: 'due_at' })
  const now = useServerClock(assessments.data?.offset)
  const all = sortBySchedule(assessments.data?.results ?? [])
  const counts = countByStatus(all, now)
  const shown = filter === 'all' ? all : all.filter((a) => sasStatus(a, now) === filter)

  return (
    <div className="space-y-6 text-sas-ink">
      <SasHeader title="Sumatif Akhir Semester" />
      <Alert type="error">{assessments.error}</Alert>

      {assessments.loading && !assessments.data ? (
        <div className="py-16 text-center text-brand-600">
          <Spinner />
        </div>
      ) : (
        <>
          <div className="grid gap-5 lg:grid-cols-[1.35fr_1fr]">
            <NextExamCard next={nextExam(all, now)} now={now} hasAny={all.length > 0} />
            <ProgressCard counts={counts} />
          </div>

          <ExamTimeline items={all} now={now} />

          <section aria-labelledby="daftar-asesmen">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <h2 id="daftar-asesmen" className="text-lg font-bold">
                Daftar asesmen <span className="font-medium text-sas-muted">({all.length})</span>
              </h2>
              <div role="group" aria-label="Saring status" className="flex flex-wrap gap-2">
                {FILTERS.map((item) => {
                  const active = filter === item.id
                  return (
                    <button
                      key={item.id}
                      type="button"
                      aria-pressed={active}
                      onClick={() => setFilter(item.id)}
                      className={`min-h-11 rounded-full px-4 text-sm font-semibold transition focus-visible:ring-4 focus-visible:ring-brand-300 focus-visible:outline-none ${
                        active
                          ? 'bg-sas-forest text-white'
                          : 'border border-sas-line bg-white text-sas-muted hover:text-sas-ink'
                      }`}
                    >
                      {item.label} · {counts[item.id]}
                    </button>
                  )
                })}
              </div>
            </div>

            <div className="mt-4">
              {shown.length === 0 ? (
                <EmptyState
                  title={all.length ? 'Tidak ada asesmen pada kategori ini.' : 'Belum ada asesmen'}
                >
                  {all.length ? null : 'Asesmen dari guru/panitia akan muncul di sini.'}
                </EmptyState>
              ) : (
                <ul className="space-y-3">
                  {shown.map((a) => (
                    <li key={a.id}>
                      <ExamTicket assessment={a} now={now} />
                    </li>
                  ))}
                </ul>
              )}
            </div>
          </section>
        </>
      )}
    </div>
  )
}
