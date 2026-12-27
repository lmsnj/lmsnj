import { useState } from 'react'
import { printTemplateApi } from '../../../api/rapor'
import Alert from '../../../components/Alert'
import Button from '../../../components/Button'
import SelectField from '../../../components/SelectField'
import Spinner from '../../../components/Spinner'
import TextAreaField from '../../../components/TextAreaField'
import TextField from '../../../components/TextField'
import useFetch from '../../../hooks/useFetch'
import useFormSubmit from '../../../hooks/useFormSubmit'
import { LETTERHEAD_MODES } from '../../../utils/rapor'

// Template cetak per jenis dokumen (RPT-G02): kertas A4/F4, margin, dan semua teks tetap dokumen.
// Isian teks yang tampil = `text_options` jenis dokumen itu dari server; label & petunjuk khusus di bawah.

const PLACEHOLDER_HINT = 'Boleh memakai {sekolah}, {npsn}, {tahun_ajaran}, {tanggal_lulus}'
const HINTS = [
  ['title', 'Judul dokumen'],
  [
    'number_format',
    'Format nomor',
    'Wajib {urut} (3 digit); boleh {bulan}, {bulan_romawi}, {tahun}. Contoh: NJ-H/18/{urut}/A.IX/{bulan}.{tahun}',
  ],
  ['opening', 'Narasi pembuka', PLACEHOLDER_HINT],
  ['criteria', 'Narasi kriteria kelulusan', PLACEHOLDER_HINT],
  ['closing', 'Narasi penutup'],
  ['headmaster_position', 'Jabatan penanda tangan', 'Harus sama dengan jabatan di Penanda Tangan'],
  ['headmaster_label', 'Label tanda tangan kepala'],
  ['homeroom_label', 'Label tanda tangan wali kelas'],
  ['parent_label', 'Label tanda tangan orang tua'],
  ['parent_response_label', 'Judul kotak tanggapan orang tua'],
  ['mentor_label', 'Label tanda tangan guru pembimbing'],
  [
    'teacher_id_label',
    'Label nomor pegawai wali kelas / pembimbing',
    'Contoh: NIP atau NIUP (nomor dari data NIP akun guru)',
  ],
]
const MARGINS = [
  ['top', 'Atas'],
  ['right', 'Kanan'],
  ['bottom', 'Bawah'],
  ['left', 'Kiri'],
]

export default function PrintTemplatePanel({ canEdit }) {
  const [documentType, setDocumentType] = useState('rapor_semester')
  const template = useFetch(printTemplateApi.get, { document_type: documentType })
  const [notice, setNotice] = useState('')
  if (template.error) return <Alert type="error">{template.error}</Alert>
  if (!template.data) return <Spinner className="size-6 text-brand-600" />
  return (
    <TemplateForm
      key={documentType + JSON.stringify(template.data)}
      initial={template.data}
      documentType={documentType}
      onDocumentType={(value) => {
        setNotice('')
        setDocumentType(value)
      }}
      canEdit={canEdit}
      notice={notice}
      onSaved={() => {
        setNotice('Template cetak disimpan.')
        template.reload()
      }}
    />
  )
}

function TemplateForm({ initial, documentType, onDocumentType, canEdit, notice, onSaved }) {
  const hints = Object.fromEntries(HINTS.map(([name, label, hint]) => [name, { label, hint }]))
  const texts = (initial.text_options ?? []).map(([name, label, long]) => [
    name,
    hints[name]?.label ?? label,
    hints[name]?.hint,
    long,
  ])
  const documents = Object.entries(initial.documents ?? { rapor_semester: 'Rapor Semester' })
  const [form, setForm] = useState({
    paper_size: initial.paper_size,
    margins: initial.margins,
    options: initial.options,
  })
  const setOption = (name, value) =>
    setForm({ ...form, options: { ...form.options, [name]: value } })
  const { submit, submitting, errors, generalError } = useFormSubmit(async () => {
    await printTemplateApi.save(form, { document_type: documentType })
    onSaved()
  })

  return (
    <form
      onSubmit={submit}
      className="rounded-xl bg-white p-4 shadow-sm ring-1 ring-slate-200 sm:p-5"
    >
      <div className="flex flex-wrap items-end justify-between gap-3">
        <h2 className="text-lg font-semibold text-slate-900">Template Cetak</h2>
        <SelectField
          label="Dokumen"
          value={documentType}
          onChange={(e) => onDocumentType(e.target.value)}
          options={documents.map(([value, label]) => ({ value, label }))}
        />
      </div>
      <p className="mb-4 text-sm text-slate-500">
        Kertas, margin, dan teks tetap di rapor. Kota & tanggal dari Data Sekolah dan Tahun Ajaran
        &amp; Semester; Kepala Sekolah dari Penanda Tangan yang menjabat pada tanggal rapor.
      </p>
      <Alert type="success" className="mb-3">
        {notice}
      </Alert>
      <Alert type="error" className="mb-3">
        {generalError}
      </Alert>
      <fieldset disabled={!canEdit} className="min-w-0 space-y-5">
        <div className="grid gap-4 sm:grid-cols-3">
          <SelectField
            label="Ukuran kertas"
            value={form.paper_size}
            error={errors.paper_size}
            onChange={(e) => setForm({ ...form, paper_size: e.target.value })}
            options={[
              { value: 'A4', label: 'A4 (210 × 297 mm)' },
              { value: 'F4', label: 'F4 (215 × 330 mm)' },
            ]}
          />
          <TextField
            label="Ukuran huruf (pt)"
            type="number"
            min={8}
            max={20}
            value={form.options.font_size ?? ''}
            error={errors.font_size}
            onChange={(e) => setOption('font_size', e.target.value)}
          />
          {initial.defaults.note_max_length !== undefined && (
            <TextField
              label="Maks. karakter catatan wali kelas"
              type="number"
              min={50}
              max={2000}
              value={form.options.note_max_length ?? ''}
              error={errors.note_max_length}
              onChange={(e) => setOption('note_max_length', e.target.value)}
            />
          )}
        </div>
        {initial.defaults.letterhead_mode !== undefined && (
          <div className="grid gap-4 sm:grid-cols-2">
            <SelectField
              label="Kop surat (bawaan saat cetak)"
              hint="Kop dicetak memakai Kop Surat di Pengaturan Pembelajaran > Monitoring. Bisa diganti di halaman cetak."
              value={form.options.letterhead_mode ?? initial.defaults.letterhead_mode}
              error={errors.letterhead_mode}
              onChange={(e) => setOption('letterhead_mode', e.target.value)}
              options={Object.entries(LETTERHEAD_MODES).map(([value, label]) => ({ value, label }))}
            />
            <TextField
              label="Tinggi kop di kertas berkop (mm)"
              type="number"
              min={0}
              max={100}
              hint="Ukur dari tepi atas kertas sampai garis bawah kop, lalu kurangi margin atas."
              value={form.options.letterhead_space ?? ''}
              error={errors.letterhead_space}
              onChange={(e) => setOption('letterhead_space', e.target.value)}
            />
          </div>
        )}
        <div>
          <p className="mb-2 text-sm font-medium text-slate-700">Margin (mm)</p>
          <div className="grid grid-cols-2 gap-4 sm:grid-cols-4">
            {MARGINS.map(([side, label]) => (
              <TextField
                key={side}
                label={label}
                type="number"
                min={0}
                max={50}
                value={form.margins[side] ?? ''}
                error={errors[`margin_${side}`]}
                onChange={(e) =>
                  setForm({ ...form, margins: { ...form.margins, [side]: e.target.value } })
                }
              />
            ))}
          </div>
        </div>
        <div className="grid gap-4 sm:grid-cols-2">
          {texts.map(([name, label, hint, long]) => {
            const Field = long ? TextAreaField : TextField
            return (
              <Field
                key={name}
                label={label}
                className={long ? 'sm:col-span-2' : ''}
                rows={long ? 3 : undefined}
                hint={hint ?? `Bawaan: ${initial.defaults[name]}`}
                placeholder={long ? initial.defaults[name] : undefined}
                value={form.options[name] ?? ''}
                error={errors[name]}
                onChange={(e) => setOption(name, e.target.value)}
              />
            )
          })}
        </div>
      </fieldset>
      {canEdit && (
        <div className="mt-5 flex justify-end">
          <Button type="submit" loading={submitting}>
            Simpan Template
          </Button>
        </div>
      )}
    </form>
  )
}
