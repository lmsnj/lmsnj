import { Download, Eye, GraduationCap, Hash, Printer, Upload, Wand2 } from 'lucide-react'
import { useState } from 'react'
import { graduationApi } from '../../../api/rapor'
import Alert from '../../../components/Alert'
import Button from '../../../components/Button'
import ChoiceButtons from '../../../components/rapor/ChoiceButtons'
import SaveBar from '../../../components/rapor/SaveBar'
import TabHero, { HeroAction, heroActionClass, HeroSelect } from '../../../components/rapor/TabHero'
import Dropdown, { DropdownItem } from '../../../components/Dropdown'
import SelectField from '../../../components/SelectField'
import Spinner from '../../../components/Spinner'
import TextField from '../../../components/TextField'
import useFetch from '../../../hooks/useFetch'
import { getErrorMessage } from '../../../utils/errors'
import { saveBlob } from '../../../utils/media'
import {
  changedGraduationRecords,
  fillGraduationRows,
  GRADUATION_FIELDS,
  GRADUATION_STATUSES,
} from '../../../utils/rapor'
import GraduationDetailModal from './GraduationDetailModal'
import GraduationImportModal from './GraduationImportModal'

// Kelulusan (Tahap 3 langkah 3b): status lulus, tanggal lulus & tanggal dokumen, nomor ijazah / transkrip / SKL per
// siswa rombel tingkat akhir; nilai akhir = rata-rata semester (RPT-F04); Leger Tabulasi (F02); cetak Transkrip
// Rapor, Transkrip Nilai, SKL. Wali kelas mengisi status; admin & Waka Kurikulum mengisi semuanya.

const loadSheet = ({ class_group }) =>
  class_group ? graduationApi.sheet({ class_group }) : Promise.resolve(null)

const toRows = (students) =>
  students.map((s) => ({
    ...s,
    ...Object.fromEntries(GRADUATION_FIELDS.map((field) => [field, s[field] ?? ''])),
  }))

const input =
  'w-full min-w-28 rounded-lg border-0 px-2 py-1 text-base ring-1 ring-slate-300 ring-inset focus:ring-2 focus:ring-brand-600 disabled:bg-slate-50 disabled:text-slate-500 sm:text-sm'

const DECISIONS = Object.entries(GRADUATION_STATUSES).map(([value, s]) => ({ value, ...s }))

export default function GraduationTab() {
  const [selection, setSelection] = useState({ year: '', class_group: '' })
  const groups = useFetch(
    graduationApi.classGroups,
    selection.year ? { year: selection.year } : null,
  )
  const options = groups.data?.class_groups ?? []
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
            ? options.map((g) => ({
                value: String(g.id),
                label: `${g.name}${g.final_grade ? ' (tingkat akhir)' : ''}`,
              }))
            : [{ value: '', label: 'Tidak ada rombel untuk Anda' }]
        }
      />
    </>
  )

  return (
    <section className="space-y-4">
      {!sheet.data && <TabHero title="Kelulusan" selects={selects} />}
      {!options.length && (
        <Alert type="info">Kelulusan hanya untuk wali kelas rombel dan pengelola rapor.</Alert>
      )}
      <Alert type="error">{sheet.error}</Alert>
      {sheet.loading && !sheet.data ? (
        <div className="py-10 text-center text-brand-600">
          <Spinner className="size-6" />
        </div>
      ) : sheet.data ? (
        <GraduationSheet
          selects={selects}
          key={JSON.stringify(
            sheet.data.students.map((s) => [s.id, ...GRADUATION_FIELDS.map((f) => s[f])]),
          )}
          data={sheet.data}
          classGroup={classGroup}
          onReload={sheet.reload}
        />
      ) : null}
    </section>
  )
}

function GraduationSheet({ data, classGroup, selects, onReload }) {
  const [rows, setRows] = useState(() => toRows(data.students))
  const [message, setMessage] = useState({ type: 'success', text: '' })
  const [busy, setBusy] = useState('')
  const [bulk, setBulk] = useState({
    status: '',
    graduation_date: '',
    issued_on: '',
    overwrite: false,
  })
  const [numbers, setNumbers] = useState({ field: 'letter_number', start: '1', overwrite: false })
  const [detail, setDetail] = useState(null)
  const [importing, setImporting] = useState(false)

  const original = toRows(data.students)
  const allowed = data.can_edit_all ? GRADUATION_FIELDS : ['status']
  const changes = changedGraduationRecords(original, rows, allowed)
  const editable = data.can_edit_status
  const count = (status) => rows.filter((r) => r.status === status).length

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
      const result = await graduationApi.save({ class_group: classGroup, records: changes })
      setMessage({ type: 'success', text: `Data kelulusan ${result.changed} siswa tersimpan.` })
      onReload()
    })

  const generate = () =>
    act('numbers', async () => {
      const result = await graduationApi.numbers({
        class_group: classGroup,
        field: numbers.field,
        start: Number(numbers.start),
        overwrite: numbers.overwrite,
      })
      setMessage({ type: 'success', text: `Nomor dibuat untuk ${result.changed} siswa.` })
      onReload()
    })

  const download = () =>
    act('export', async () => {
      const blob = await graduationApi.export({ class_group: classGroup })
      const url = URL.createObjectURL(blob)
      saveBlob(url, `LEGER_NILAI_${data.class_group.name}.xlsx`)
      URL.revokeObjectURL(url)
    })

  const open = (kind) => window.open(`/cetak/${kind}/${classGroup}`)

  const alumni = () =>
    act('alumni', async () => {
      const result = await graduationApi.alumni({ class_group: classGroup })
      setMessage({
        type: 'success',
        text: result.passed
          ? `${result.changed} siswa menjadi alumni (status buku induk Lulus); ${result.passed - result.changed} sudah alumni sebelumnya.`
          : 'Belum ada siswa berstatus Lulus.',
      })
    })

  return (
    <div className="space-y-4">
      <TabHero
        title={`Kelulusan ${data.class_group.name}`}
        subtitle={`${data.class_group.academic_year} · ${data.subjects.length} mapel`}
        selects={selects}
        stats={
          data.final_grade
            ? [
                { label: 'Lulus', value: count('lulus'), note: `dari ${rows.length} siswa` },
                { label: 'Tidak lulus', value: count('tidak_lulus'), note: 'siswa' },
                { label: 'Belum ditetapkan', value: count(''), note: 'siswa' },
                {
                  label: 'Nomor SKL',
                  value: rows.filter((r) => r.letter_number).length,
                  note: 'sudah terisi',
                },
              ]
            : [{ label: 'Siswa', value: rows.length }]
        }
        actions={
          <>
            <Dropdown
              label="Cetak dokumen kelulusan"
              align="left"
              buttonClassName={`${heroActionClass} bg-white/10`}
              button={() => (
                <>
                  <Printer className="size-4" aria-hidden="true" /> Cetak
                </>
              )}
            >
              {(close) => (
                <>
                  {[
                    ['transkrip-rapor', 'Transkrip Rapor', true],
                    ['transkrip-nilai', 'Transkrip Nilai', data.final_grade],
                    ['skl', 'Surat Keterangan Lulus', data.final_grade],
                    ['hasil-belajar', 'Hasil Belajar', true],
                  ]
                    .filter(([, , shown]) => shown)
                    .map(([kind, label]) => (
                      <DropdownItem
                        key={kind}
                        icon={Printer}
                        onClick={() => {
                          close()
                          open(kind)
                        }}
                      >
                        {label}
                      </DropdownItem>
                    ))}
                </>
              )}
            </Dropdown>
            <HeroAction icon={Download} onClick={download} busy={busy === 'export'}>
              Unduh Leger Tabulasi
            </HeroAction>
            {data.can_edit_all && (
              <HeroAction icon={Upload} onClick={() => setImporting(true)}>
                Impor Nomor
              </HeroAction>
            )}
            {data.can_edit_all && data.final_grade && (
              <HeroAction
                icon={GraduationCap}
                onClick={alumni}
                busy={busy === 'alumni'}
                disabled={changes.length > 0}
                title="Siswa berstatus Lulus menjadi alumni di buku induk (akun LMS tidak berubah)"
              >
                Jadikan Alumni
              </HeroAction>
            )}
          </>
        }
      />
      <Alert type={message.type}>{message.text}</Alert>
      {!data.final_grade && (
        <Alert type="info">
          Rombel ini bukan tingkat akhir: data kelulusan, Transkrip Nilai, dan SKL hanya untuk
          tingkat akhir. Nilai akhir sementara & Transkrip Rapor tetap bisa dilihat.
        </Alert>
      )}
      {data.final_grade && !data.can_edit_all && editable && (
        <Alert type="info">
          Sebagai wali kelas Anda menetapkan status lulus. Tanggal & nomor diisi admin / Waka
          Kurikulum.
        </Alert>
      )}

      {data.can_edit_all && (
        <details className="group rounded-2xl bg-white shadow-sm ring-1 ring-slate-200">
          <summary className="cursor-pointer px-4 py-3 font-semibold text-slate-900">
            Isi banyak siswa sekaligus
            <span className="ml-2 text-sm font-normal text-slate-500">
              status, tanggal, dan nomor berurutan
            </span>
          </summary>
          <div className="grid gap-4 border-t border-slate-100 p-4 lg:grid-cols-2">
            <div className="space-y-3 rounded-xl p-4 ring-1 ring-slate-200">
              <h3 className="font-semibold text-slate-900">Isi sekaligus</h3>
              <div className="grid gap-3 sm:grid-cols-3">
                <SelectField
                  label="Status"
                  value={bulk.status}
                  onChange={(e) => setBulk({ ...bulk, status: e.target.value })}
                  options={[
                    { value: '', label: 'Tidak diubah' },
                    ...data.statuses.map((s) => ({ value: s.value, label: s.label })),
                  ]}
                />
                <TextField
                  label="Tanggal kelulusan"
                  type="date"
                  value={bulk.graduation_date}
                  onChange={(e) => setBulk({ ...bulk, graduation_date: e.target.value })}
                />
                <TextField
                  label="Tanggal dokumen"
                  type="date"
                  hint="Tanggal tanda tangan transkrip & SKL"
                  value={bulk.issued_on}
                  onChange={(e) => setBulk({ ...bulk, issued_on: e.target.value })}
                />
              </div>
              <div className="flex flex-wrap items-center justify-between gap-3">
                <label className="flex items-center gap-2 text-sm text-slate-700">
                  <input
                    type="checkbox"
                    checked={bulk.overwrite}
                    onChange={(e) => setBulk({ ...bulk, overwrite: e.target.checked })}
                  />
                  Timpa yang sudah terisi
                </label>
                <Button
                  variant="secondary"
                  onClick={() => {
                    const { overwrite, ...values } = bulk
                    setRows(fillGraduationRows(rows, values, !overwrite))
                  }}
                >
                  <Wand2 className="size-4" aria-hidden="true" /> Terapkan ke tabel
                </Button>
              </div>
            </div>
            <div className="space-y-3 rounded-xl p-4 ring-1 ring-slate-200">
              <h3 className="font-semibold text-slate-900">Buat nomor berurutan</h3>
              <div className="grid gap-3 sm:grid-cols-2">
                <SelectField
                  label="Nomor"
                  value={numbers.field}
                  onChange={(e) => setNumbers({ ...numbers, field: e.target.value })}
                  options={[
                    { value: 'letter_number', label: 'Nomor SKL' },
                    { value: 'transcript_number', label: 'Nomor transkrip' },
                  ]}
                />
                <TextField
                  label="Nomor urut awal"
                  type="number"
                  min={1}
                  value={numbers.start}
                  onChange={(e) => setNumbers({ ...numbers, start: e.target.value })}
                />
              </div>
              <p className="text-xs text-slate-500">
                Format dari Pengaturan &gt; Template Cetak (SKL / Transkrip Nilai), urut nomor
                absen; bulan & tahun dari tanggal dokumen. Nomor ijazah diisi manual atau lewat
                Impor Nomor.
              </p>
              <div className="flex flex-wrap items-center justify-between gap-3">
                <label className="flex items-center gap-2 text-sm text-slate-700">
                  <input
                    type="checkbox"
                    checked={numbers.overwrite}
                    onChange={(e) => setNumbers({ ...numbers, overwrite: e.target.checked })}
                  />
                  Ganti nomor yang sudah ada
                </label>
                <Button
                  variant="secondary"
                  onClick={generate}
                  loading={busy === 'numbers'}
                  disabled={changes.length > 0 || !(Number(numbers.start) >= 1)}
                >
                  <Hash className="size-4" aria-hidden="true" /> Buat Nomor
                </Button>
              </div>
              {changes.length > 0 && (
                <p className="text-xs text-amber-700">Simpan perubahan tabel dulu.</p>
              )}
            </div>
          </div>
        </details>
      )}

      <div className="rounded-2xl bg-white p-3 shadow-sm ring-1 ring-slate-200 sm:p-4">
        <div className="overflow-x-auto [scrollbar-width:thin]">
          <table className="min-w-full text-sm">
            <thead>
              <tr className="text-left text-xs text-slate-500">
                <th className="px-2 py-2 font-medium">No</th>
                <th className="sticky left-0 z-10 bg-white px-2 py-2 font-medium">Nama</th>
                <th className="px-2 py-2 font-medium">Status</th>
                <th className="px-2 py-2 font-medium">Tgl. Lulus</th>
                <th className="px-2 py-2 font-medium">Tgl. Dokumen</th>
                <th className="px-2 py-2 font-medium">No. Ijazah</th>
                <th className="px-2 py-2 font-medium">No. Transkrip</th>
                <th className="px-2 py-2 font-medium">No. SKL</th>
                <th className="px-2 py-2 text-center font-medium">Rata-rata</th>
                <th className="px-2 py-2" />
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {rows.length === 0 && (
                <tr>
                  <td colSpan={10} className="px-2 py-8 text-center text-slate-500">
                    Rombel ini belum punya anggota (Pengaturan &gt; Rombel &gt; Anggota).
                  </td>
                </tr>
              )}
              {rows.map((row) => (
                <tr key={row.id} className="align-middle">
                  <td className="px-2 py-1.5 text-slate-400">{row.number}</td>
                  <td className="sticky left-0 z-10 min-w-40 bg-white px-2 py-1.5">
                    <span className="block font-medium text-slate-800">{row.full_name}</span>
                    <span className="text-xs text-slate-500">NISN {row.nisn || '-'}</span>
                  </td>
                  <td className="min-w-40 px-2 py-1.5">
                    <ChoiceButtons
                      label={`Status kelulusan ${row.full_name}`}
                      value={row.status}
                      disabled={!editable}
                      options={DECISIONS}
                      onChange={(value) => setField(row.id, 'status', value)}
                    />
                  </td>
                  {[
                    ['graduation_date', 'date', 'Tanggal kelulusan'],
                    ['issued_on', 'date', 'Tanggal dokumen'],
                    ['certificate_number', 'text', 'Nomor ijazah'],
                    ['transcript_number', 'text', 'Nomor transkrip'],
                    ['letter_number', 'text', 'Nomor SKL'],
                  ].map(([field, type, label]) => (
                    <td
                      key={field}
                      className={`px-2 py-1.5 ${type === 'text' ? 'min-w-48' : 'min-w-36'}`}
                    >
                      <input
                        type={type}
                        aria-label={`${label} ${row.full_name}`}
                        className={input}
                        disabled={!data.can_edit_all}
                        value={row[field]}
                        onChange={(e) => setField(row.id, field, e.target.value)}
                      />
                    </td>
                  ))}
                  <td className="px-2 py-1.5 text-center whitespace-nowrap">
                    <span className="font-semibold">{row.transcript.average_text || '-'}</span>
                    {row.transcript.missing > 0 && (
                      <span className="block text-xs text-amber-700">
                        {row.transcript.missing} mapel kosong
                      </span>
                    )}
                  </td>
                  <td className="px-2 py-1.5 text-right">
                    <button
                      type="button"
                      onClick={() => setDetail(row)}
                      className="rounded-lg p-2 text-slate-500 hover:bg-slate-100 hover:text-brand-700"
                      aria-label={`Lihat nilai akhir ${row.full_name}`}
                    >
                      <Eye className="size-4" />
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
      {editable && (
        <SaveBar
          count={changes.length}
          busy={busy === 'save'}
          onSave={save}
          onReset={() => setRows(toRows(data.students))}
        />
      )}
      {detail && (
        <GraduationDetailModal data={data} student={detail} onClose={() => setDetail(null)} />
      )}
      {importing && (
        <GraduationImportModal
          classGroup={classGroup}
          groupName={data.class_group.name}
          onClose={() => setImporting(false)}
          onSaved={(text) => {
            setImporting(false)
            setMessage({ type: 'success', text })
            onReload()
          }}
        />
      )}
    </div>
  )
}
