import { ArrowLeft, Printer } from 'lucide-react'
import { Fragment } from 'react'
import { useParams, useSearchParams } from 'react-router-dom'
import { legerApi } from '../../../api/rapor'
import Alert from '../../../components/Alert'
import Button from '../../../components/Button'
import Spinner from '../../../components/Spinner'
import useFetch from '../../../hooks/useFetch'
import {
  formatAverage,
  INTERNAL_WATERMARK,
  needsInternalWatermark,
  PRINT_VERSIONS,
  printVersion,
  termLabel,
} from '../../../utils/rapor'
import { InternalWatermark } from './PrintShell'

// Cetak / PDF Leger semester satu rombel (RPT-I04): nilai per mapel + rata-rata, kertas F4 mendatar.
// Versi nilai dipilih di bilah atas (?versi=); versi murni bertanda air "dokumen internal".
const PAGE_CSS = '@page { size: 330mm 215mm; margin: 10mm; }'

export default function LegerPrintPage() {
  const { id } = useParams()
  const [searchParams, setSearchParams] = useSearchParams()
  const versi = printVersion(searchParams.get('versi'))
  const term = searchParams.get('term') || undefined
  const { data, error } = useFetch(legerApi.get, { class_group: id, term, versi })
  const curricula = (data?.groups ?? []).flatMap((g) => g.curricula)
  const internal = needsInternalWatermark(data)

  const chooseVersion = (value) => {
    const next = new URLSearchParams(searchParams)
    if (value === 'murni') next.set('versi', value)
    else next.delete('versi')
    setSearchParams(next, { replace: true })
  }

  return (
    <div className="min-h-screen bg-slate-200 print:bg-white">
      <style>{PAGE_CSS}</style>
      <div className="sticky top-0 z-10 flex flex-wrap items-center justify-between gap-3 bg-white px-4 py-3 shadow-sm print:hidden">
        <div className="flex items-center gap-3">
          <button
            type="button"
            onClick={() => window.close()}
            className="inline-flex size-9 items-center justify-center rounded-full text-slate-700 ring-1 ring-slate-200 hover:bg-slate-100"
            aria-label="Tutup"
          >
            <ArrowLeft className="size-4" aria-hidden="true" />
          </button>
          <div>
            <h1 className="font-semibold text-slate-900">
              Cetak Leger{' '}
              {data ? `${data.class_group.name} · Semester ${data.semester_number}` : ''}
            </h1>
            <p className="text-xs text-slate-500">
              Kertas F4 mendatar · pilih &quot;Simpan sebagai PDF&quot; di dialog cetak untuk PDF.
            </p>
          </div>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <select
            aria-label="Versi nilai"
            className="rounded-lg border border-slate-300 px-2 py-1.5 text-base sm:text-sm"
            value={versi}
            onChange={(e) => chooseVersion(e.target.value)}
          >
            {Object.entries(PRINT_VERSIONS).map(([value, label]) => (
              <option key={value} value={value}>
                Versi nilai: {label}
              </option>
            ))}
          </select>
          <Button onClick={() => window.print()} disabled={!data}>
            <Printer className="size-4" aria-hidden="true" /> Cetak
          </Button>
        </div>
      </div>
      <div className="p-4 print:p-0">
        {error && (
          <div className="mx-auto max-w-3xl">
            <Alert type="error">{error}</Alert>
          </div>
        )}
        {!data && !error && (
          <div className="py-16 text-center text-brand-600">
            <Spinner className="size-8" />
          </div>
        )}
        {internal && (
          <div className="mx-auto mb-4 max-w-3xl print:hidden">
            <Alert type="warning">
              Versi nilai murni untuk internal sekolah: dicetak bertanda &quot;{INTERNAL_WATERMARK}
              &quot;.
            </Alert>
          </div>
        )}
        {data && (
          <div className="relative mx-auto w-[310mm] bg-white p-[10mm] text-black shadow-md print:w-auto print:p-0 print:shadow-none">
            <div className="relative z-[1]">
              <h2 className="text-center text-base font-bold">
                {internal ? 'LEGER NILAI MURNI (INTERNAL)' : 'LEGER NILAI RAPOR'}
              </h2>
              <p className="mb-3 text-center text-sm">
                Kelas {data.class_group.name} · Fase {data.class_group.phase || '-'} · Semester{' '}
                {data.semester_number} · {termLabel(data.term)}
              </p>
              <table className="w-full border-collapse text-[8pt]">
                <thead>
                  <tr>
                    <th rowSpan={2} className="border border-black px-1 py-0.5">
                      No
                    </th>
                    <th rowSpan={2} className="border border-black px-1 py-0.5 text-left">
                      Nama Lengkap
                    </th>
                    {data.groups.map((g) => (
                      <th
                        key={g.id}
                        colSpan={g.curricula.length}
                        className="border border-black px-1 py-0.5"
                      >
                        {g.name}
                      </th>
                    ))}
                    <th rowSpan={2} className="border border-black px-1 py-0.5">
                      Rata-rata
                    </th>
                  </tr>
                  <tr>
                    {data.groups.map((g) => (
                      <Fragment key={g.id}>
                        {g.curricula.map((c) => (
                          <th key={c.id} className="border border-black px-1 py-0.5">
                            {c.code}
                          </th>
                        ))}
                      </Fragment>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {data.students.map((s) => (
                    <tr key={s.id} className="break-inside-avoid">
                      <td className="border border-black px-1 py-0.5 text-center">{s.number}</td>
                      <td className="border border-black px-1 py-0.5 whitespace-nowrap">
                        {s.full_name}
                      </td>
                      {curricula.map((c) => (
                        <td key={c.id} className="border border-black px-1 py-0.5 text-center">
                          {s.cells[String(c.id)].score ?? ''}
                        </td>
                      ))}
                      <td className="border border-black px-1 py-0.5 text-center font-semibold">
                        {formatAverage(s.average)}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            {internal && <InternalWatermark />}
          </div>
        )}
      </div>
    </div>
  )
}
