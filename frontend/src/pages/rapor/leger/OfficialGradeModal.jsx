import { RotateCcw } from 'lucide-react'
import { useState } from 'react'
import { conversionApi } from '../../../api/rapor'
import Badge from '../../../components/Badge'
import Button from '../../../components/Button'
import FormModal from '../../../components/FormModal'
import TextAreaField from '../../../components/TextAreaField'
import TextField from '../../../components/TextField'
import useFormSubmit from '../../../hooks/useFormSubmit'
import { getErrorMessage } from '../../../utils/errors'
import { parseScore } from '../../../utils/rapor'

// Ubah nilai rapor resmi satu siswa-mapel secara manual (RPT-I01): hanya Waka Kurikulum / admin, alasan wajib.
// Nilai murni tidak berubah. Nilai manual tidak ikut dihitung ulang saat aturan berubah.
export default function OfficialGradeModal({
  classGroup,
  term,
  student,
  curriculum,
  cell,
  onClose,
  onSaved,
}) {
  const [score, setScore] = useState(cell.official_score ?? '')
  const [reason, setReason] = useState(
    cell.official_source === 'manual' ? cell.official_reason : '',
  )
  const [scoreError, setScoreError] = useState('')
  const manual = cell.official_source === 'manual'
  const base = { class_group: classGroup, term, student: student.id, curriculum: curriculum.id }

  const { submit, submitting, errors, generalError } = useFormSubmit(async () => {
    const parsed = parseScore(score)
    const ok = parsed.ok && parsed.score !== null
    setScoreError(ok ? '' : 'Nilai resmi harus bilangan bulat 0-100.')
    if (!ok) return
    await conversionApi.setOfficial({ ...base, official_score: parsed.score, reason })
    onSaved()
  })

  const [clearing, setClearing] = useState(false)
  const [clearError, setClearError] = useState('')
  const clear = async () => {
    setClearing(true)
    setClearError('')
    try {
      await conversionApi.setOfficial({ ...base, clear: true, reason })
      onSaved()
    } catch (err) {
      setClearError(getErrorMessage(err))
    } finally {
      setClearing(false)
    }
  }

  return (
    <FormModal
      title={`Nilai Resmi ${curriculum.subject_name} – ${student.full_name}`}
      onClose={onClose}
      onSubmit={submit}
      submitting={submitting}
      error={generalError || clearError}
      submitLabel="Simpan Nilai Resmi"
    >
      <div className="flex flex-wrap gap-2 text-sm">
        <Badge color="blue">Nilai murni: {cell.pure_score ?? '-'}</Badge>
        <Badge color={manual ? 'amber' : 'green'}>
          {manual ? 'Diubah manual' : 'Dari aturan konversi'}
        </Badge>
        {cell.official_stale && (
          <Badge color="red">Nilai murni berubah sejak diubah manual — tinjau ulang</Badge>
        )}
      </div>
      <TextField
        label="Nilai resmi (0-100)"
        inputMode="numeric"
        value={score}
        error={scoreError || errors.official_score}
        onChange={(e) => setScore(e.target.value)}
      />
      <TextAreaField
        label="Alasan"
        hint="Wajib diisi. Tercatat di log rapor bersama nama Anda, waktu, dan nilai lama → baru."
        rows={3}
        value={reason}
        error={errors.reason}
        onChange={(e) => setReason(e.target.value)}
      />
      {manual && (
        <Button size="sm" variant="secondary" onClick={clear} loading={clearing}>
          <RotateCcw className="size-3.5" aria-hidden="true" /> Kembalikan ke aturan konversi
        </Button>
      )}
    </FormModal>
  )
}
