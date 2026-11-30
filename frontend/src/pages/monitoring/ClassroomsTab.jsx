import { CheckCircle2, CircleAlert, School } from 'lucide-react'
import { useState } from 'react'
import { monitoringApi } from '../../api/monitoring'
import Alert from '../../components/Alert'
import { StatCard, StatGrid } from '../../components/Dashboard'
import EmptyState from '../../components/EmptyState'
import Modal from '../../components/Modal'
import Spinner from '../../components/Spinner'
import { inputClass } from '../../components/TextField'
import useFetch from '../../hooks/useFetch'
import { formatDateTime, formatPercent, periodLabel } from '../../utils/monitoring'

const fieldClass = `${inputClass} ring-slate-300`
const loadClassroom = (params) =>
  params.id ? monitoringApi.classroom(params) : Promise.resolve(null)
const loadStudent = (params) => (params.id ? monitoringApi.student(params) : Promise.resolve(null))

function Loading() {
  return (
    <div className="py-10 text-center text-brand-600">
      <Spinner className="size-6" />
    </div>
  )
}

// Tab Per Kelas: pilih kelas -> kehadiran rata-rata, mapel sudah/belum ada nilai, siswa di bawah KKM.
export default function ClassroomsTab({ options, params }) {
  const classrooms = options?.classrooms ?? []
  const [selected, setSelected] = useState(params.classroom ?? '')
  const id = selected || classrooms[0]?.id || null
  const { data, error, loading } = useFetch(loadClassroom, { ...params, id })
  const [studentId, setStudentId] = useState(null)

  if (classrooms.length === 0) {
    return <EmptyState title="Belum ada kelas">Belum ada kelas di tahun ajaran aktif.</EmptyState>
  }
  return (
    <div className="space-y-6">
      <label className="block max-w-sm text-sm text-slate-600">
        <span className="mb-1 block font-medium">Kelas</span>
        <select
          value={id ?? ''}
          onChange={(e) => setSelected(e.target.value)}
          className={fieldClass}
        >
          {classrooms.map((classroom) => (
            <option key={classroom.id} value={classroom.id}>
              {classroom.name}
            </option>
          ))}
        </select>
      </label>
      {error && <Alert type="error">{error}</Alert>}
      {loading && !error && <Loading />}
      {data && !loading && (
        <>
          <StatGrid>
            <StatCard icon={School} label="Siswa" value={data.student_count} />
            <StatCard
              icon={CheckCircle2}
              label="Rata-rata kehadiran"
              value={formatPercent(data.attendance_rate)}
              hint={periodLabel(data.period)}
              tone="brand"
            />
            <StatCard
              label="Mapel sudah ada nilai"
              value={`${data.subjects_graded} / ${data.subjects.length}`}
              hint="Nilai baru di periode ini"
            />
            <StatCard
              icon={CircleAlert}
              label="Siswa di bawah KKM"
              value={data.students_below_kkm}
              tone={data.students_below_kkm ? 'red' : 'default'}
            />
          </StatGrid>

          <section className="rounded-xl bg-white p-4 shadow-sm ring-1 ring-slate-200">
            <h3 className="mb-2 font-semibold text-slate-900">Mapel</h3>
            <div className="overflow-x-auto">
              <table className="w-full text-sm">
                <thead className="text-left text-xs text-slate-500">
                  <tr>
                    <th className="py-1 pr-3 font-medium">Mapel</th>
                    <th className="py-1 pr-3 font-medium">Guru</th>
                    <th className="py-1 pr-3 font-medium">Nilai periode ini</th>
                    <th className="py-1 pr-3 font-medium">Rata-rata</th>
                    <th className="py-1 font-medium">Di bawah KKM</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {data.subjects.map((subject) => (
                    <tr key={subject.id}>
                      <td className="py-2 pr-3 font-medium text-slate-800">{subject.name}</td>
                      <td className="py-2 pr-3 text-slate-600">{subject.teachers.join(', ')}</td>
                      <td className="py-2 pr-3">
                        {subject.graded_in_period ? (
                          <span className="text-brand-700">Sudah</span>
                        ) : (
                          <span className="text-red-600">
                            Belum
                            <span className="block text-xs text-slate-500">
                              Terakhir: {formatDateTime(subject.last_grade_at)}
                            </span>
                          </span>
                        )}
                      </td>
                      <td className="py-2 pr-3 tabular-nums">{subject.average ?? '–'}</td>
                      <td className="py-2 tabular-nums">
                        {subject.below_kkm} siswa{' '}
                        <span className="text-xs text-slate-500">(KKM {subject.kkm})</span>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>

          <section className="rounded-xl bg-white p-4 shadow-sm ring-1 ring-slate-200">
            <h3 className="mb-2 font-semibold text-slate-900">Siswa</h3>
            <ul className="divide-y divide-slate-100">
              {data.students.map((student) => (
                <li
                  key={student.id}
                  className="flex flex-wrap items-center justify-between gap-2 py-2"
                >
                  <button
                    type="button"
                    onClick={() => setStudentId(student.id)}
                    className="text-left text-sm font-medium text-slate-800 hover:text-brand-700 hover:underline"
                  >
                    {student.full_name}
                    {student.nis && (
                      <span className="ml-1 text-xs text-slate-400">{student.nis}</span>
                    )}
                  </button>
                  <span className="flex flex-wrap gap-2 text-xs">
                    <span className="rounded-full bg-slate-100 px-2 py-0.5 text-slate-600">
                      Hadir {formatPercent(student.attendance_rate)}
                    </span>
                    {student.below.length > 0 && (
                      <span className="rounded-full bg-red-50 px-2 py-0.5 text-red-700">
                        {student.below.length} mapel di bawah KKM
                      </span>
                    )}
                  </span>
                </li>
              ))}
            </ul>
          </section>
        </>
      )}
      <StudentModal id={studentId} params={params} onClose={() => setStudentId(null)} />
    </div>
  )
}

function StudentModal({ id, params, onClose }) {
  const { data, error, loading } = useFetch(loadStudent, { ...params, id })
  return (
    <Modal
      open={Boolean(id)}
      onClose={onClose}
      title={data?.student.full_name ?? 'Siswa'}
      size="lg"
    >
      {error && <Alert type="error">{error}</Alert>}
      {(loading || !data) && !error && <Loading />}
      {data && !loading && (
        <div className="space-y-5 text-sm">
          <p className="text-slate-500">
            {data.student.classroom ?? 'Tanpa kelas'} · NIS {data.student.nis || '–'} · Aktivitas
            terakhir: {formatDateTime(data.last_activity)}
          </p>
          <section>
            <h3 className="mb-1 font-semibold text-slate-900">
              Kehadiran ({periodLabel(data.period)})
            </h3>
            <p className="text-slate-700">
              {formatPercent(data.attendance.rate)} · Hadir {data.attendance.H}, Sakit{' '}
              {data.attendance.S}, Izin {data.attendance.I}, Alpa {data.attendance.A}
            </p>
          </section>
          <section>
            <h3 className="mb-1 font-semibold text-slate-900">Nilai per mapel</h3>
            <ul className="divide-y divide-slate-100">
              {data.subjects.map((subject) => (
                <li key={subject.id} className="flex justify-between gap-3 py-1.5">
                  <span className="text-slate-700">{subject.name}</span>
                  <span
                    className={`tabular-nums ${subject.below_kkm ? 'font-semibold text-red-600' : 'text-slate-800'}`}
                  >
                    {subject.average ?? '–'}{' '}
                    <span className="text-xs font-normal text-slate-400">KKM {subject.kkm}</span>
                  </span>
                </li>
              ))}
            </ul>
          </section>
          <section>
            <h3 className="mb-1 font-semibold text-slate-900">Tugas belum dikumpulkan</h3>
            {data.pending_tasks.length === 0 ? (
              <p className="text-slate-500">
                Tidak ada tugas lewat tenggat yang belum dikumpulkan.
              </p>
            ) : (
              <ul className="space-y-1">
                {data.pending_tasks.map((task) => (
                  <li key={task.id} className="text-slate-700">
                    {task.title}{' '}
                    <span className="text-xs text-slate-500">
                      ({task.subject}, tenggat {formatDateTime(task.due_at)})
                    </span>
                  </li>
                ))}
              </ul>
            )}
          </section>
        </div>
      )}
    </Modal>
  )
}
