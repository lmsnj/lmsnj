import { CircleCheckBig, ClipboardCheck, Printer, RefreshCw, TriangleAlert } from 'lucide-react'
import { useState } from 'react'
import { assessmentsApi } from '../../api/assessments'
import Alert from '../../components/Alert'
import Badge from '../../components/Badge'
import Button from '../../components/Button'
import Spinner from '../../components/Spinner'
import TextField from '../../components/TextField'
import useFetch from '../../hooks/useFetch'
import useRecapQuery from '../../hooks/useRecapQuery'
import { groupBySession, ISSUES, readinessSummary, todayKey } from '../../utils/examReadiness'

const timeOf = (iso) =>
  iso
    ? new Intl.DateTimeFormat('id-ID', {
        timeZone: 'Asia/Jakarta',
        hour: '2-digit',
        minute: '2-digit',
        hour12: false,
      })
        .format(new Date(iso))
        .replace(':', '.')
    : '-'

/** Satu asesmen di baris kelas: status, jam, soal/kunci, kartu, peserta. */
function AssessmentLine({ a, students }) {
  return (
    <li className={`text-sm ${a.is_published ? 'text-slate-700' : 'text-slate-400'}`}>
      <Badge color={a.is_published ? 'green' : 'gray'}>{a.is_published ? 'Terbit' : 'Draf'}</Badge>{' '}
      <span className="font-medium">#{a.id}</span> · {timeOf(a.opens_at)}–{timeOf(a.due_at)} ·{' '}
      {a.question_count} soal
      {a.missing_keys > 0 && <span className="text-red-600"> ({a.missing_keys} tanpa kunci)</span>}
      {a.is_published && (
        <>
          {' '}
          · {a.exam_event ? 'kartu ujian' : 'tanpa kartu'} · mulai {a.started}/{students}, kumpul{' '}
          {a.submitted}
        </>
      )}
      {!a.is_published && ' · tidak terlihat siswa'}
    </li>
  )
}

/**
 * Kesiapan Ujian (panitia, baca saja): pada tanggal terpilih, apakah setiap kelas punya tepat satu asesmen
 * terbit, bersoal & berkunci, di jam sesi kelasnya. Masalah ditandai merah (lihat apps/assessments/readiness.py).
 */
export default function ExamReadinessPanel({ initialDate }) {
  const [date, setDate] = useState(() => initialDate ?? todayKey())
  const [onlyProblems, setOnlyProblems] = useState(false)
  const { keyword, setKeyword, params } = useRecapQuery()
  const readiness = useFetch(assessmentsApi.readiness, { ...params, date })
  const rows = readiness.data?.rows ?? []
  const summary = readinessSummary(rows)
  const groups = groupBySession(rows, onlyProblems)

  return (
    <section
      aria-labelledby="kesiapan-ujian"
      className="mb-4 space-y-4 rounded-xl bg-white p-4 shadow-sm ring-1 ring-slate-200"
    >
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h2 id="kesiapan-ujian" className="flex items-center gap-2 font-semibold text-slate-900">
            <ClipboardCheck className="size-5 text-brand-600" aria-hidden="true" />
            Kesiapan Ujian
          </h2>
          <p className="text-sm text-slate-500">
            Per kelas pada tanggal ujian: tepat satu asesmen terbit, ada soal & kunci, jam sesuai
            sesi kelas (sesi = jam yang paling sering dipakai panitia untuk kelas itu).
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <Button
            size="sm"
            onClick={() =>
              window.open(
                `/cetak/dokumen-ujian?${new URLSearchParams({ tanggal: date, q: keyword.trim() })}`,
                '_blank',
              )
            }
            title="Daftar Hadir, Berita Acara (tanda tangan pengawas), dan Daftar Siswa per Lab untuk tanggal ini"
          >
            <Printer className="size-4" aria-hidden="true" /> Cetak Dokumen Ujian
          </Button>
          <Button
            variant="secondary"
            size="sm"
            onClick={readiness.reload}
            disabled={readiness.loading}
          >
            <RefreshCw className="size-4" aria-hidden="true" /> Muat ulang
          </Button>
        </div>
      </div>

      <div className="grid gap-3 sm:grid-cols-3">
        <TextField
          label="Tanggal ujian"
          type="date"
          value={date}
          onChange={(e) => setDate(e.target.value || todayKey())}
        />
        <TextField
          label="Kata di judul asesmen"
          value={keyword}
          onChange={(e) => setKeyword(e.target.value)}
          placeholder="mis. SAS"
        />
        <label className="flex items-center gap-2 self-end pb-2 text-sm text-slate-700">
          <input
            type="checkbox"
            className="size-4 rounded border-slate-300 text-brand-600"
            checked={onlyProblems}
            onChange={(e) => setOnlyProblems(e.target.checked)}
          />
          Hanya yang bermasalah
        </label>
      </div>

      <Alert type="error">{readiness.error}</Alert>
      {readiness.loading && !readiness.data ? (
        <div className="py-6 text-center text-brand-600">
          <Spinner />
        </div>
      ) : rows.length === 0 ? (
        <p className="rounded-lg bg-slate-50 p-4 text-sm text-slate-600">
          Tidak ada ujian pada tanggal ini
          {keyword.trim() ? ` dengan judul berisi “${keyword.trim()}”` : ''}.
        </p>
      ) : (
        <>
          <div
            className={`flex flex-wrap items-center gap-x-4 gap-y-1 rounded-lg p-3 text-sm ring-1 ${
              summary.problem
                ? 'bg-red-50 text-red-800 ring-red-200'
                : 'bg-brand-50 text-brand-800 ring-brand-100'
            }`}
            role="status"
          >
            {summary.problem ? (
              <TriangleAlert className="size-5" aria-hidden="true" />
            ) : (
              <CircleCheckBig className="size-5" aria-hidden="true" />
            )}
            <strong>
              {summary.problem
                ? `${summary.problem} dari ${summary.total} kelas-mapel bermasalah`
                : `Semua ${summary.total} kelas-mapel siap`}
            </strong>
            <span>
              Siswa: {summary.students} · mulai {summary.started} · kumpul {summary.submitted}
            </span>
          </div>

          {groups.length === 0 && (
            <p className="text-sm text-slate-600">Tidak ada yang bermasalah.</p>
          )}
          {groups.map((group) => (
            <div key={group.session}>
              <h3 className="mb-2 text-sm font-semibold text-slate-700">{group.label}</h3>
              <ul className="divide-y divide-slate-100 rounded-lg ring-1 ring-slate-200">
                {group.rows.map((row) => (
                  <li
                    key={`${row.classroom.id}-${row.subject.id}`}
                    className={`p-3 ${row.issues.length ? 'bg-red-50/60' : ''}`}
                  >
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="font-semibold text-slate-900">{row.classroom.name}</span>
                      <span className="text-sm text-slate-500">
                        {row.subject.name} · {row.students} siswa
                      </span>
                      {row.issues.length === 0 ? (
                        <Badge color="green">Siap</Badge>
                      ) : (
                        row.issues.map((code) => (
                          <Badge key={code} color="red">
                            {ISSUES[code] ?? code}
                          </Badge>
                        ))
                      )}
                    </div>
                    {row.assessments.length > 0 && (
                      <ul className="mt-1.5 space-y-1">
                        {row.assessments.map((a) => (
                          <AssessmentLine key={a.id} a={a} students={row.students} />
                        ))}
                      </ul>
                    )}
                  </li>
                ))}
              </ul>
            </div>
          ))}
        </>
      )}
    </section>
  )
}
