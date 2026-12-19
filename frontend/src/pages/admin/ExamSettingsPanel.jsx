import { SlidersHorizontal } from 'lucide-react'
import { useState } from 'react'
import { assessmentsApi } from '../../api/assessments'
import { examsApi } from '../../api/exams'
import Alert from '../../components/Alert'
import Button from '../../components/Button'
import ProctorPicker from '../../components/ProctorPicker'
import SelectField from '../../components/SelectField'
import TextField from '../../components/TextField'
import useFetch from '../../hooks/useFetch'
import { ALL } from '../../utils/academic'
import { getErrorMessage } from '../../utils/errors'
import { EMPTY_SETTINGS_FORM, SETTING_BOOLEANS, settingsPayload } from '../../utils/examSchedule'
import { fromDatetimeLocal } from '../../utils/tasks'

const KEEP = { value: '', label: '— tidak diubah —' }
const YES_NO = [KEEP, { value: 'yes', label: 'Ya' }, { value: 'no', label: 'Tidak' }]
const range = (from, to) => Array.from({ length: to - from + 1 }, (_, i) => from + i)

/**
 * Pengaturan ujian sekaligus untuk asesmen terpilih (isian form Info Asesmen selain jadwal, judul &
 * petunjuk). Isian "tidak diubah" tidak dikirim. Diperiksa server dengan aturan yang sama dengan form.
 */
export default function ExamSettingsPanel({ selectedIds, onSaved }) {
  const [form, setForm] = useState(EMPTY_SETTINGS_FORM)
  const [saving, setSaving] = useState(false)
  const [notice, setNotice] = useState(null)
  const events = useFetch(examsApi.list, ALL)
  const settings = settingsPayload(form, fromDatetimeLocal)
  const changed = Object.keys(settings).length

  const handleChange = (event) => setForm({ ...form, [event.target.name]: event.target.value })
  const save = async () => {
    setSaving(true)
    setNotice(null)
    try {
      const result = await assessmentsApi.bulkSettings(selectedIds, settings)
      setNotice({
        type: 'success',
        text: `Pengaturan ${result.updated} asesmen berhasil disimpan.`,
      })
      setForm(EMPTY_SETTINGS_FORM)
      onSaved()
    } catch (error) {
      setNotice({ type: 'error', text: getErrorMessage(error) })
    } finally {
      setSaving(false)
    }
  }

  return (
    <section className="mb-4 space-y-4 rounded-xl bg-sky-50 p-4 ring-1 ring-sky-100">
      <h2 className="flex items-center gap-2 font-semibold text-sky-950">
        <SlidersHorizontal className="size-5" aria-hidden="true" />
        Pengaturan ujian untuk {selectedIds.length} asesmen terpilih
      </h2>
      <p className="text-sm text-sky-900">
        Sama dengan isian form Info Asesmen guru. Yang dibiarkan &ldquo;tidak diubah&rdquo; tetap
        seperti sekarang di setiap asesmen.
      </p>

      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3 [&>*]:min-w-0">
        <SelectField
          label="KKM"
          name="passing_score"
          value={form.passing_score}
          onChange={handleChange}
          options={[
            KEEP,
            { value: 'none', label: 'Tanpa KKM' },
            ...[50, 55, 60, 65, 70, 72, 75, 76, 78, 80, 85, 90].map((n) => ({
              value: String(n),
              label: String(n),
            })),
          ]}
        />
        <SelectField
          label="Kesempatan remedial"
          name="remedial_attempts"
          value={form.remedial_attempts}
          onChange={handleChange}
          options={[
            KEEP,
            ...range(0, 3).map((n) => ({
              value: String(n),
              label: n ? `${n} kali` : 'Tanpa remedial',
            })),
          ]}
          hint="Remedial butuh KKM."
        />
        <div className="space-y-2">
          <SelectField
            label="Tenggat remedial"
            name="remedialDue"
            value={form.remedialDue}
            onChange={handleChange}
            options={[
              KEEP,
              { value: 'follow', label: 'Sama dengan tenggat utama' },
              { value: 'date', label: 'Tanggal & jam tertentu' },
            ]}
          />
          {form.remedialDue === 'date' && (
            <TextField
              label="Tenggat remedial (setelah tenggat utama)"
              type="datetime-local"
              name="remedial_due_at"
              value={form.remedial_due_at}
              onChange={handleChange}
            />
          )}
        </div>
        <div className="space-y-2">
          <SelectField
            label="Remedial dibuka"
            name="remedialOpens"
            value={form.remedialOpens}
            onChange={handleChange}
            options={[
              KEEP,
              { value: 'now', label: 'Langsung setelah nilai keluar' },
              { value: 'date', label: 'Mulai tanggal & jam tertentu' },
            ]}
          />
          {form.remedialOpens === 'date' && (
            <TextField
              label="Remedial dibuka mulai (hari remedial)"
              type="datetime-local"
              name="remedial_opens_at"
              value={form.remedial_opens_at}
              onChange={handleChange}
            />
          )}
        </div>
        <SelectField
          label="Kumpul otomatis setelah keluar halaman"
          name="max_violations"
          value={form.max_violations}
          onChange={handleChange}
          options={[
            KEEP,
            { value: '0', label: 'Tidak (hanya dicatat)' },
            ...[...range(1, 10), 15, 20].map((n) => ({ value: String(n), label: `${n} kali` })),
          ]}
        />
        {SETTING_BOOLEANS.map(([key, label]) => (
          <SelectField
            key={key}
            label={label}
            name={key}
            value={form[key]}
            onChange={handleChange}
            options={YES_NO}
          />
        ))}
        <SelectField
          label="Kartu ujian (acara)"
          name="exam_event"
          value={form.exam_event}
          onChange={handleChange}
          options={[
            KEEP,
            { value: 'none', label: 'Tanpa kartu ujian' },
            ...(events.data?.results ?? []).map((e) => ({
              value: String(e.id),
              label: `${e.name} (${e.academic_year})`,
            })),
          ]}
          hint="Hanya untuk kelas yang ikut acara itu."
        />
      </div>

      <div className="space-y-2">
        <SelectField
          label="Guru pengawas"
          name="proctorsMode"
          value={form.proctorsMode}
          onChange={handleChange}
          options={[KEEP, { value: 'set', label: 'Ganti dengan guru yang dipilih di bawah' }]}
          className="sm:max-w-md"
        />
        {form.proctorsMode === 'set' && (
          <ProctorPicker
            value={form.proctors}
            onChange={(proctors) => setForm({ ...form, proctors })}
          />
        )}
      </div>

      {notice && <Alert type={notice.type}>{notice.text}</Alert>}
      <div className="flex flex-wrap items-center gap-2">
        <Button onClick={save} loading={saving} disabled={!selectedIds.length || !changed}>
          Simpan pengaturan ke {selectedIds.length} asesmen
        </Button>
        <Button
          variant="secondary"
          onClick={() => setForm(EMPTY_SETTINGS_FORM)}
          disabled={!changed || saving}
        >
          Kosongkan isian
        </Button>
        <span className="text-xs text-slate-600">
          {changed ? `${changed} pengaturan akan diubah.` : 'Belum ada pengaturan yang diubah.'}
        </span>
      </div>
      <p className="text-xs text-slate-600">
        Judul dan petunjuk berbeda tiap asesmen, jadi diubah lewat Impor Excel. Asesmen yang diatur
        di sini terkunci bagi guru, sama seperti jadwal.
      </p>
    </section>
  )
}
