import { ChevronDown, Download, FileSpreadsheet, FileText, FileX } from 'lucide-react'
import { useState } from 'react'
import { assessmentsApi } from '../../api/assessments'
import { saveBlob } from '../../utils/media'
import Dropdown, { DropdownItem } from '../Dropdown'
import Spinner from '../Spinner'

// Pilihan unduhan satu paket Bank Soal.
const OPTIONS = [
  {
    key: 'word',
    icon: FileText,
    label: 'Word (dengan kunci)',
    hint: 'Bisa diimpor lagi ke asesmen lain',
    load: (id) => assessmentsApi.exportQuestionBankWord(id, true),
    file: (name) => `Soal ${name}.docx`,
  },
  {
    key: 'word-student',
    icon: FileX,
    label: 'Word tanpa kunci',
    hint: 'Untuk dibagikan ke siswa saat pembahasan',
    load: (id) => assessmentsApi.exportQuestionBankWord(id, false),
    file: (name) => `Soal ${name} (tanpa kunci).docx`,
  },
  {
    key: 'excel',
    icon: FileSpreadsheet,
    label: 'Excel (soal + analisis)',
    hint: 'Lembar Soal format impor + lembar Analisis',
    load: (id) => assessmentsApi.exportQuestionBank(id),
    file: (name) => `Bank Soal ${name}.xlsx`,
  },
]

/** Tombol "Unduh" (Word berkunci / Word tanpa kunci / Excel). `onError(pesan)` saat unduhan gagal. */
export default function DownloadMenu({ pkg, onError, align = 'right' }) {
  const [busy, setBusy] = useState(false)
  const name = `${pkg.subject.name} - ${pkg.title} ${pkg.academic_year}`.replace(
    /[\\/:*?"<>|]+/g,
    '',
  )

  const download = async (option) => {
    setBusy(true)
    onError?.('')
    try {
      const url = URL.createObjectURL(await option.load(pkg.id))
      saveBlob(url, option.file(name))
      URL.revokeObjectURL(url)
    } catch {
      onError?.('Gagal mengunduh paket soal. Coba lagi.')
    } finally {
      setBusy(false)
    }
  }

  return (
    <Dropdown
      label="Unduh paket soal"
      align={align}
      width="w-72"
      buttonClassName="inline-flex items-center gap-2 rounded-lg bg-white px-4 py-2 text-sm font-medium text-slate-700 ring-1 ring-slate-300 hover:bg-slate-50"
      button={() => (
        <>
          {busy ? (
            <Spinner className="size-4" />
          ) : (
            <Download className="size-4" aria-hidden="true" />
          )}
          Unduh <ChevronDown className="size-4" aria-hidden="true" />
        </>
      )}
    >
      {(close) =>
        OPTIONS.map((option) => (
          <DropdownItem
            key={option.key}
            icon={option.icon}
            disabled={busy}
            onClick={() => {
              close()
              download(option)
            }}
          >
            <span className="block font-medium text-slate-800">{option.label}</span>
            <span className="block text-xs text-slate-500">{option.hint}</span>
          </DropdownItem>
        ))
      }
    </Dropdown>
  )
}
