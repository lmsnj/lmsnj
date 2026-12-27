import { DownloadCloud, FileSpreadsheet } from 'lucide-react'
import { useState } from 'react'
import { analysisApi, gradesApi } from '../../../api/rapor'
import Alert from '../../../components/Alert'
import Badge from '../../../components/Badge'
import Button from '../../../components/Button'
import TabHero, { HeroAction, HeroSelect } from '../../../components/rapor/TabHero'
import Spinner from '../../../components/Spinner'
import useFetch from '../../../hooks/useFetch'
import { getErrorMessage } from '../../../utils/errors'
import { saveBlob } from '../../../utils/media'
import {
  formatAverage,
  LMS_RESULT_STATUS,
  noGroupsHint,
  pullSummaryText,
  remedialItemText,
  termLabel,
} from '../../../utils/rapor'
import SubjectRanges from './SubjectRanges'

// Analisis nilai (RPT-H04) & remedial (H05-H06) per rombel. Analisis = yang boleh membuka leger; daftar remedial
// juga untuk guru mapel (mapelnya saja). Asesmen remedial diatur di LMS; di sini hanya dibaca lalu ditarik.

const loadAnalysis = ({ class_group, term, all }) =>
  class_group && all ? analysisApi.get({ class_group, term }) : Promise.resolve(null)
const loadRemedial = ({ class_group, term }) =>
  class_group ? analysisApi.remedial({ class_group, term }) : Promise.resolve(null)

export default function AnalysisTab() {
  const [selection, setSelection] = useState({ term: '', class_group: '' })
  const groups = useFetch(gradesApi.classGroups, selection.term ? { term: selection.term } : null)
  const options = groups.data?.class_groups ?? []
  const classGroup = selection.class_group || String(options[0]?.id ?? '')
  const term = selection.term || String(groups.data?.term ?? '')
  const current = options.find((g) => String(g.id) === classGroup)
  const all = current?.access === 'all'
  const analysis = useFetch(loadAnalysis, { class_group: classGroup, term, all })
  const remedial = useFetch(loadRemedial, { class_group: classGroup, term })
  const [busy, setBusy] = useState('')
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')

  const act = async (key, action) => {
    setBusy(key)
    setError('')
    setNotice('')
    try {
      await action()
    } catch (err) {
      setError(getErrorMessage(err))
    } finally {
      setBusy('')
    }
  }

  const download = () =>
    act('export', async () => {
      const blob = await analysisApi.export({ class_group: classGroup, term })
      const url = URL.createObjectURL(blob)
      saveBlob(
        url,
        `ANALISIS_SMT_${analysis.data.semester_number}_${analysis.data.class_group.name}.xlsx`,
      )
      URL.revokeObjectURL(url)
    })

  const pull = (subject) =>
    act(`pull-${subject.id}`, async () => {
      const summary = await gradesApi.pull({
        class_group: Number(classGroup),
        term: Number(term),
        curricula: [subject.id],
      })
      setNotice(`${subject.code}: ${pullSummaryText(summary)}`)
      remedial.reload()
      analysis.reload()
    })

  if (groups.error) return <Alert type="error">{groups.error}</Alert>
  if (!groups.data)
    return (
      <div className="py-16 text-center text-brand-600">
        <Spinner className="size-8" />
      </div>
    )
  if (!groups.data.terms.length)
    return (
      <Alert type="warning">
        Belum ada tahun ajaran & semester (Pengaturan &gt; Tahun Ajaran & Semester).
      </Alert>
    )

  return (
    <section className="space-y-4">
      <Alert type="info">{noGroupsHint(groups.data)}</Alert>
      <TabHero
        title={current ? `Analisis ${current.name}` : 'Analisis & Remedial'}
        subtitle={
          analysis.data &&
          `Semester ${analysis.data.semester_number} · ${termLabel(analysis.data.term)}`
        }
        selects={
          <>
            <HeroSelect
              label="Semester"
              value={term}
              onChange={(e) => setSelection({ term: e.target.value, class_group: '' })}
              options={groups.data.terms.map((t) => ({
                value: String(t.id),
                label: `${termLabel(t)}${t.is_active ? ' (aktif)' : ''}`,
              }))}
            />
            <HeroSelect
              label="Rombel"
              value={classGroup}
              onChange={(e) => setSelection({ term, class_group: e.target.value })}
              options={
                options.length
                  ? options.map((g) => ({ value: String(g.id), label: g.name }))
                  : [{ value: '', label: 'Tidak ada rombel untuk Anda' }]
              }
            />
          </>
        }
        stats={[
          analysis.data && {
            label: 'Rata-rata kelas',
            value: formatAverage(analysis.data.class_average) || '–',
          },
          analysis.data && { label: 'Siswa', value: analysis.data.student_count },
          ...(analysis.data?.predicates.slice(0, 2) ?? []).map((name) => ({
            label: `Rata-rata ${name}`,
            value: analysis.data.average_predicates[name],
            note: 'siswa',
          })),
          remedial.data && {
            label: 'Perlu remedial',
            value: remedial.data.subjects.reduce((n, s) => n + s.students.length, 0),
            note: 'nilai mapel siswa',
          },
        ]}
        actions={
          analysis.data && (
            <HeroAction
              icon={FileSpreadsheet}
              onClick={download}
              busy={busy === 'export'}
              disabled={!analysis.data.student_count}
            >
              Unduh Analisis
            </HeroAction>
          )
        }
      />
      <Alert type="error">{error || analysis.error || remedial.error}</Alert>
      <Alert type="success">{notice}</Alert>
      {current && !all && (
        <Alert type="info">
          Analisis seluruh mapel hanya untuk wali kelas rombel ini dan pengelola rapor. Anda dapat
          melihat daftar remedial mapel Anda di bawah.
        </Alert>
      )}
      {analysis.data && <AnalysisPanel data={analysis.data} />}
      {remedial.loading && !remedial.data ? (
        <div className="py-10 text-center text-brand-600">
          <Spinner className="size-6" />
        </div>
      ) : (
        remedial.data && <RemedialPanel data={remedial.data} busy={busy} onPull={pull} />
      )}
    </section>
  )
}

function AnalysisPanel({ data }) {
  if (!data.subjects.length)
    return (
      <Alert type="info">
        Struktur kurikulum semester {data.semester_number} masih kosong (Pengaturan &gt; Struktur
        Kurikulum).
      </Alert>
    )
  return (
    <div className="grid grid-cols-[minmax(0,1fr)] items-start gap-4 xl:grid-cols-[minmax(0,5fr)_minmax(0,3fr)]">
      <SubjectRanges data={data} />
      <section className="rounded-2xl bg-white shadow-sm ring-1 ring-slate-200">
        <h3 className="border-b border-slate-100 px-4 py-3 font-semibold text-slate-900">
          Peringkat rata-rata siswa
        </h3>
        <ol className="max-h-[32rem] overflow-y-auto [scrollbar-width:thin] p-2">
          {data.ranking.map((r) => (
            <li
              key={r.id}
              className="grid grid-cols-[2rem_1fr_auto] items-center gap-2 px-2 py-1.5"
            >
              <span
                className={`flex size-7 items-center justify-center rounded-full text-xs font-bold tabular-nums ${
                  r.rank && r.rank <= 3
                    ? 'bg-amber-300 text-slate-900'
                    : 'bg-slate-100 text-slate-600'
                }`}
              >
                {r.rank ?? '–'}
              </span>
              <span className="min-w-0">
                <span className="block truncate text-sm font-medium text-slate-800">
                  {r.full_name}
                </span>
                <span className="mt-1 block h-1.5 overflow-hidden rounded-full bg-slate-100">
                  <span
                    className="block h-full rounded-full bg-brand-600"
                    style={{ width: `${r.average ?? 0}%` }}
                  />
                </span>
              </span>
              <b className="text-sm text-slate-900 tabular-nums">
                {formatAverage(r.average) || '–'}
              </b>
            </li>
          ))}
        </ol>
      </section>
    </div>
  )
}

function RemedialPanel({ data, busy, onPull }) {
  const low = data.lowest_predicate
  const subjects = data.subjects.filter((s) => s.students.length)
  return (
    <div className="rounded-2xl bg-white p-4 shadow-sm ring-1 ring-slate-200">
      <h3 className="font-semibold text-slate-900">Remedial</h3>
      <p className="mb-3 text-sm text-slate-500">
        Siswa dengan predikat{' '}
        <b>
          {low
            ? `${low.name} (${low.min_score}–${low.max_score})`
            : 'terendah (atur predikat dulu)'}
        </b>
        . Atur asesmen remedial di LMS (KKM dan jumlah remedial pada asesmen); setelah siswa
        mengerjakan, tekan <b>Tarik nilai remedial</b>. Nilai rapor dari remedial{' '}
        {data.remedial_cap !== null
          ? `dibatasi maksimal ${data.remedial_cap}`
          : 'tidak dibatasi (batas diatur di Pengaturan > Data Sekolah)'}
        ; nilai lama tersimpan di riwayat.
      </p>
      {!data.has_classroom && (
        <Alert type="warning" className="mb-3">
          Rombel ini belum dihubungkan ke kelas LMS, jadi hasil remedial tidak bisa ditarik.
        </Alert>
      )}
      {subjects.length === 0 ? (
        <p className="py-6 text-center text-sm text-slate-500">
          Tidak ada siswa yang perlu remedial.
        </p>
      ) : (
        <div className="space-y-4">
          {subjects.map((subject) => (
            <div key={subject.id} className="rounded-lg ring-1 ring-slate-200">
              <div className="flex flex-wrap items-center justify-between gap-2 bg-slate-50 px-3 py-2">
                <p className="font-medium text-slate-800">
                  {subject.code}{' '}
                  <span className="font-normal text-slate-500">· {subject.subject_name}</span>
                </p>
                {subject.can_edit && subject.has_weights && data.has_classroom && (
                  <Button
                    size="sm"
                    variant="secondary"
                    onClick={() => onPull(subject)}
                    loading={busy === `pull-${subject.id}`}
                  >
                    <DownloadCloud className="size-3.5" aria-hidden="true" /> Tarik nilai remedial
                  </Button>
                )}
              </div>
              {!subject.has_weights && (
                <p className="px-3 pt-2 text-xs text-amber-700">
                  Mapel ini diisi manual (tanpa rumus bobot), jadi hasil remedial LMS tidak ditarik
                  otomatis.
                </p>
              )}
              <ul className="divide-y divide-slate-100">
                {subject.students.map((s) => (
                  <li key={s.id} className="flex flex-wrap gap-x-6 gap-y-1 px-3 py-2 text-sm">
                    <div className="min-w-44">
                      <p className="font-medium text-slate-800">{s.full_name}</p>
                      <p className="text-xs text-slate-500">
                        Nilai rapor {s.score ?? '–'} {s.predicate && `· ${s.predicate}`}
                        {s.is_overridden && ' · diubah manual (tidak ditimpa)'}
                      </p>
                    </div>
                    <div className="min-w-0 flex-1 space-y-1">
                      {s.assessments.length === 0 && (
                        <p className="text-xs text-slate-500">Belum ada pengerjaan asesmen LMS.</p>
                      )}
                      {s.assessments.map((item) => {
                        const [color, label] = LMS_RESULT_STATUS[item.status] ?? [
                          'gray',
                          item.status,
                        ]
                        return (
                          <p key={item.assessment} className="text-xs text-slate-600">
                            <Badge color={color}>{label}</Badge> {item.title}:{' '}
                            {remedialItemText(item)}
                          </p>
                        )
                      })}
                      {s.history.map((h) => (
                        <p key={h.changed_at} className="text-xs text-brand-800">
                          Diganti remedial: {h.old_score ?? '–'} → {h.new_score}
                        </p>
                      ))}
                    </div>
                  </li>
                ))}
              </ul>
            </div>
          ))}
        </div>
      )}
    </div>
  )
}
