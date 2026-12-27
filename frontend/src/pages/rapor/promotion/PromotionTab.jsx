import { ArrowRightLeft, Printer, Wand2 } from 'lucide-react'
import { useState } from 'react'
import { graduationApi, promotionApi } from '../../../api/rapor'
import Alert from '../../../components/Alert'
import ChoiceButtons from '../../../components/rapor/ChoiceButtons'
import SaveBar from '../../../components/rapor/SaveBar'
import TabHero, { HeroAction, HeroSelect } from '../../../components/rapor/TabHero'
import Spinner from '../../../components/Spinner'
import useFetch from '../../../hooks/useFetch'
import { getErrorMessage } from '../../../utils/errors'
import {
  changedPromotionRecords,
  effectiveTarget,
  PROMOTION_STATUSES,
  promotionCounts,
} from '../../../utils/rapor'
import PromotionProcessModal from './PromotionProcessModal'

// Kenaikan kelas (Tahap 3 langkah 3c, RPT-D05/H07/H08): saran dari kriteria sekolah, keputusan Naik / Tidak Naik
// oleh wali kelas (atau admin & Waka Kurikulum), lalu siswa dimasukkan ke rombel tahun ajaran berikutnya. Rombel
// tingkat akhir memakai tab Kelulusan. Akun & kelas LMS tidak diubah: lewat menu Tahun Ajaran Baru LMS.

const loadSheet = ({ class_group }) =>
  class_group ? promotionApi.sheet({ class_group }) : Promise.resolve(null)

const toRows = (students) =>
  students.map((s) => ({ ...s, target_group: s.target_group ?? '', note: s.note ?? '' }))

const input =
  'w-full rounded-lg border-0 px-2.5 py-2 text-base ring-1 ring-slate-300 ring-inset focus:ring-2 focus:ring-brand-600 disabled:bg-slate-50 disabled:text-slate-500 sm:text-sm'

const DECISIONS = [
  { value: 'naik', label: PROMOTION_STATUSES.naik.label, color: 'green' },
  { value: 'tidak_naik', label: PROMOTION_STATUSES.tidak_naik.label, color: 'red' },
]

export default function PromotionTab() {
  const [selection, setSelection] = useState({ year: '', class_group: '' })
  const groups = useFetch(
    graduationApi.classGroups,
    selection.year ? { year: selection.year, purpose: 'promotion' } : { purpose: 'promotion' },
  )
  const options = (groups.data?.class_groups ?? []).filter((g) => !g.final_grade)
  const classGroup = selection.class_group || String(options[0]?.id ?? '')
  const year = selection.year || groups.data?.year || ''
  const sheet = useFetch(loadSheet, { class_group: classGroup })

  if (groups.error) return <Alert type="error">{groups.error}</Alert>
  if (!groups.data)
    return (
      <div className="py-16 text-center text-brand-600">
        <Spinner className="size-8" />
      </div>
    )
  if (!groups.data.years.length)
    return <Alert type="warning">Belum ada rombel (Pengaturan &gt; Rombel).</Alert>

  const selects = (
    <>
      <HeroSelect
        label="Tahun ajaran"
        value={year}
        onChange={(e) => setSelection({ year: e.target.value, class_group: '' })}
        options={groups.data.years.map((y) => ({ value: y, label: y }))}
      />
      <HeroSelect
        label="Rombel"
        value={classGroup}
        onChange={(e) => setSelection({ year, class_group: e.target.value })}
        options={
          options.length
            ? options.map((g) => ({ value: String(g.id), label: g.name }))
            : [{ value: '', label: 'Tidak ada rombel untuk Anda' }]
        }
      />
    </>
  )

  return (
    <section className="space-y-4">
      {!sheet.data && <TabHero title="Kenaikan Kelas" selects={selects} />}
      {!options.length && (
        <Alert type="info">
          Kenaikan kelas untuk rombel selain tingkat akhir, dibuka wali kelas rombel dan pengelola
          rapor. Rombel tingkat akhir memakai tab Kelulusan.
        </Alert>
      )}
      <Alert type="error">{sheet.error}</Alert>
      {sheet.loading && !sheet.data ? (
        <div className="py-10 text-center text-brand-600">
          <Spinner className="size-6" />
        </div>
      ) : sheet.data ? (
        <PromotionSheet
          selects={selects}
          key={JSON.stringify(
            sheet.data.students.map((s) => [s.id, s.status, s.target_group, s.note, s.placed_in]),
          )}
          data={sheet.data}
          classGroup={classGroup}
          onReload={sheet.reload}
        />
      ) : null}
    </section>
  )
}

function criteriaText(criteria, lowest) {
  const parts = []
  if (criteria.max_low_subjects !== null)
    parts.push(`maks. ${criteria.max_low_subjects} mapel berpredikat ${lowest || 'terendah'}`)
  if (criteria.max_absent !== null)
    parts.push(`maks. ${criteria.max_absent} hari tanpa keterangan setahun`)
  return parts.join(' dan ')
}

function PromotionSheet({ data, classGroup, selects, onReload }) {
  const [rows, setRows] = useState(() => toRows(data.students))
  const [message, setMessage] = useState({ type: 'success', text: '' })
  const [busy, setBusy] = useState('')
  const [processing, setProcessing] = useState(false)

  const original = toRows(data.students)
  const changes = changedPromotionRecords(original, rows)
  const counts = promotionCounts(rows)
  const criteria = criteriaText(data.criteria, data.lowest_predicate)
  const targetName = Object.fromEntries(data.targets.map((t) => [t.id, t.name]))

  const act = async (name, work) => {
    setBusy(name)
    try {
      await work()
    } catch (err) {
      setMessage({ type: 'error', text: getErrorMessage(err) })
    } finally {
      setBusy('')
    }
  }
  const setField = (id, field, value) =>
    setRows((current) => current.map((r) => (r.id === id ? { ...r, [field]: value } : r)))

  const save = () =>
    act('save', async () => {
      const result = await promotionApi.save({ class_group: classGroup, records: changes })
      setMessage({ type: 'success', text: `Keputusan ${result.changed} siswa tersimpan.` })
      onReload()
    })

  const suggest = () =>
    act('suggest', async () => {
      const result = await promotionApi.suggest({ class_group: classGroup })
      setMessage({
        type: 'success',
        text: result.changed
          ? `${result.changed} siswa yang memenuhi kriteria ditetapkan Naik.`
          : 'Tidak ada siswa memenuhi kriteria yang belum diputuskan.',
      })
      onReload()
    })

  return (
    <div className="space-y-4">
      <TabHero
        title={`Kenaikan ${data.class_group.name}`}
        subtitle={`${data.class_group.academic_year} ke ${data.next_year}`}
        selects={selects}
        stats={[
          { label: 'Naik', value: counts.naik, note: `dari ${rows.length} siswa` },
          { label: 'Tidak naik', value: counts.tidak_naik, note: 'siswa' },
          { label: 'Belum diputuskan', value: counts.undecided, note: 'siswa' },
          counts.review > 0 && {
            label: 'Ditinjau rapat',
            value: counts.review,
            note: 'tidak memenuhi kriteria',
          },
        ]}
        actions={
          <>
            {data.can_process && (
              <>
                <HeroAction
                  icon={Wand2}
                  onClick={suggest}
                  busy={busy === 'suggest'}
                  disabled={changes.length > 0}
                >
                  Terapkan Saran
                </HeroAction>
                <HeroAction
                  icon={ArrowRightLeft}
                  onClick={() => setProcessing(true)}
                  disabled={changes.length > 0}
                >
                  Proses ke {data.next_year}
                </HeroAction>
              </>
            )}
            <HeroAction
              icon={Printer}
              onClick={() => window.open(`/cetak/hasil-belajar/${classGroup}`)}
            >
              Cetak Hasil Belajar
            </HeroAction>
          </>
        }
      />
      <Alert type={message.type}>{message.text}</Alert>
      <Alert type="info">
        {criteria
          ? `Kriteria naik: ${criteria}. Siswa yang tidak memenuhi ditandai "Ditinjau rapat"; keputusan tetap diisi.`
          : 'Kriteria kenaikan belum diatur (Pengaturan > Data Sekolah), semua siswa disarankan naik.'}{' '}
        Akun LMS dipindah lewat menu Tahun Ajaran Baru, yang bisa mengambil daftar tinggal kelas
        dari sini.
      </Alert>
      {!data.targets.length && (
        <Alert type="warning">
          Belum ada rombel di tahun ajaran {data.next_year}. Buat dulu (Pengaturan &gt; Rombel) agar
          rombel tujuan bisa dipilih.
        </Alert>
      )}
      {changes.length > 0 && data.can_process && (
        <p className="text-xs text-amber-700">Simpan perubahan tabel dulu sebelum memproses.</p>
      )}

      <ul className="divide-y divide-slate-100 overflow-hidden rounded-2xl bg-white shadow-sm ring-1 ring-slate-200">
        {rows.length === 0 && (
          <li className="px-4 py-10 text-center text-sm text-slate-500">
            Rombel ini belum punya anggota (Pengaturan &gt; Rombel &gt; Anggota).
          </li>
        )}
        {rows.map((row) => {
          const target = effectiveTarget(row)
          const review = row.suggestion !== 'naik'
          return (
            <li
              key={row.id}
              className={`grid gap-x-5 gap-y-3 px-4 py-3 lg:grid-cols-[minmax(0,1fr)_auto_11rem_minmax(0,14rem)] lg:items-center ${review && !row.status ? 'bg-amber-50/60' : ''}`}
            >
              <div className="min-w-0">
                <p className="font-semibold text-slate-900">
                  <span className="mr-2 font-normal text-slate-400 tabular-nums">{row.number}</span>
                  {row.full_name}
                </p>
                <p className={`text-xs ${review ? 'text-amber-800' : 'text-slate-500'}`}>
                  {review
                    ? `Ditinjau rapat: ${row.reasons.join('; ')}`
                    : `Memenuhi kriteria · ${row.low_subjects} mapel ${data.lowest_predicate || 'terendah'} · ${row.absent} hari alpa`}
                </p>
              </div>
              <ChoiceButtons
                label={`Keputusan kenaikan ${row.full_name}`}
                value={row.status}
                disabled={!data.can_edit}
                options={DECISIONS}
                onChange={(value) => setField(row.id, 'status', value)}
              />
              {row.placed_in ? (
                <p className="text-sm text-slate-700">Sudah di {row.placed_in.name}</p>
              ) : (
                <select
                  aria-label={`Rombel tujuan ${row.full_name}`}
                  className={input}
                  disabled={!data.can_edit || !data.targets.length}
                  value={row.target_group ? String(row.target_group) : ''}
                  onChange={(e) => setField(row.id, 'target_group', e.target.value)}
                >
                  <option value="">
                    {target && !row.target_group
                      ? `Otomatis: ${targetName[target]}`
                      : 'Rombel belum dipilih'}
                  </option>
                  {data.targets.map((t) => (
                    <option key={t.id} value={String(t.id)}>
                      {t.name}
                    </option>
                  ))}
                </select>
              )}
              <input
                aria-label={`Catatan rapat ${row.full_name}`}
                placeholder="Catatan rapat"
                className={input}
                disabled={!data.can_edit}
                maxLength={255}
                value={row.note}
                onChange={(e) => setField(row.id, 'note', e.target.value)}
              />
            </li>
          )
        })}
      </ul>
      {data.can_edit && (
        <SaveBar
          count={changes.length}
          busy={busy === 'save'}
          onSave={save}
          onReset={() => setRows(toRows(data.students))}
        />
      )}
      {processing && (
        <PromotionProcessModal
          classGroup={classGroup}
          nextYear={data.next_year}
          onClose={() => setProcessing(false)}
          onDone={(added) => {
            setProcessing(false)
            setMessage({
              type: 'success',
              text: `${added} siswa dimasukkan ke rombel ${data.next_year}.`,
            })
            onReload()
          }}
        />
      )}
    </div>
  )
}
