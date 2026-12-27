import {
  AlertTriangle,
  CheckCircle2,
  CircleX,
  Lock,
  LockOpen,
  Printer,
  Send,
  UserCheck,
  UserX,
  Undo2,
} from 'lucide-react'
import { useState } from 'react'
import { Link } from 'react-router-dom'
import { gradesApi, reportStatusApi } from '../../../api/rapor'
import Alert from '../../../components/Alert'
import Badge from '../../../components/Badge'
import Button from '../../../components/Button'
import SelectField from '../../../components/SelectField'
import Spinner from '../../../components/Spinner'
import useFetch from '../../../hooks/useFetch'
import { getErrorMessage } from '../../../utils/errors'
import { formatDate } from '../../../utils/media'
import {
  issueHref,
  REPORT_STATES,
  termLabel,
  VALIDATION_RESULTS,
  noGroupsHint,
} from '../../../utils/rapor'
import NoteModal from '../NoteModal'
import GradeChangesPanel from './GradeChangesPanel'
import StatusSteps from './StatusSteps'

// Status & validasi rapor rombel (RPT-G01, H01..H03): Draf -> Diajukan -> Final (terkunci).

const loadStatus = ({ class_group, term }) =>
  class_group ? reportStatusApi.get({ class_group, term }) : Promise.resolve(null)
const loadAll = ({ term }) => (term ? reportStatusApi.all({ term }) : Promise.resolve(null))

function IssueList({ issues, level }) {
  const list = issues.filter((i) => i.level === level)
  if (!list.length) return null
  const blocker = level === 'blocker'
  return (
    <div
      className={`rounded-xl p-4 ring-1 ${blocker ? 'bg-red-50 ring-red-200' : 'bg-amber-50 ring-amber-200'}`}
    >
      <p
        className={`mb-2 flex items-center gap-2 font-semibold ${blocker ? 'text-red-800' : 'text-amber-800'}`}
      >
        {blocker ? (
          <CircleX className="size-4" aria-hidden="true" />
        ) : (
          <AlertTriangle className="size-4" aria-hidden="true" />
        )}
        {blocker ? `Harus diperbaiki (${list.length})` : `Peringatan (${list.length})`}
      </p>
      <ul className="space-y-1.5 text-sm">
        {list.map((i) => (
          <li key={i.code} className="grid grid-cols-[1fr_auto] items-start gap-3">
            <span className="text-slate-700">{i.message}</span>
            <Link
              to={issueHref(i.link)}
              className="shrink-0 font-medium text-brand-700 hover:underline"
            >
              Perbaiki
            </Link>
          </li>
        ))}
      </ul>
    </div>
  )
}

export default function StatusTab() {
  const [selection, setSelection] = useState({ term: '', class_group: '' })
  const groups = useFetch(gradesApi.classGroups, selection.term ? { term: selection.term } : null)
  const term = selection.term || String(groups.data?.term ?? '')
  const all = useFetch(loadAll, { term })
  const rows = all.data?.class_groups ?? []
  const classGroup = selection.class_group || String(rows[0]?.id ?? '')
  const status = useFetch(loadStatus, { class_group: classGroup, term })
  const [message, setMessage] = useState({ type: 'success', text: '' })
  const [busy, setBusy] = useState('')
  const [confirmed, setConfirmed] = useState(false)
  const [dialog, setDialog] = useState('') // return | unlock
  const data = status.data

  const act = async (action, extra = {}) => {
    setBusy(action)
    try {
      await reportStatusApi.act({ class_group: classGroup, term, action, ...extra })
      setMessage({ type: 'success', text: 'Status rapor diperbarui.' })
      setConfirmed(false)
      setDialog('')
      status.reload()
      all.reload()
    } catch (err) {
      setMessage({ type: 'error', text: getErrorMessage(err) })
      throw err
    } finally {
      setBusy('')
    }
  }
  const run = (action, extra) => act(action, extra).catch(() => {})
  const warnings = (data?.issues ?? []).filter((i) => i.level === 'warning').map((i) => i.code)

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
      <div className="flex flex-wrap items-end gap-3 rounded-xl bg-white p-4 shadow-sm ring-1 ring-slate-200">
        <SelectField
          label="Semester"
          value={term}
          onChange={(e) => setSelection({ term: e.target.value, class_group: '' })}
          options={groups.data.terms.map((t) => ({
            value: String(t.id),
            label: `${termLabel(t)}${t.is_active ? ' (aktif)' : ''}`,
          }))}
        />
      </div>
      <Alert type={message.type}>{message.text}</Alert>
      <Alert type="error">{all.error || status.error}</Alert>
      {all.data && !rows.length && (
        <Alert type="info">
          Status rapor hanya untuk wali kelas rombel itu dan pengelola rapor.
        </Alert>
      )}
      <div className="grid gap-4 lg:grid-cols-[18rem_1fr]">
        <div className="space-y-2">
          {rows.map((g) => {
            const state = REPORT_STATES[g.state]
            const result = VALIDATION_RESULTS[g.result]
            const active = String(g.id) === classGroup
            return (
              <button
                key={g.id}
                type="button"
                onClick={() => {
                  setSelection({ term, class_group: String(g.id) })
                  setConfirmed(false)
                }}
                className={`w-full rounded-xl bg-white p-3 text-left shadow-sm ring-1 ${
                  active ? 'ring-2 ring-brand-600' : 'ring-slate-200 hover:ring-brand-300'
                }`}
              >
                <span className="flex items-center justify-between gap-2">
                  <span className="font-semibold text-slate-800">{g.name}</span>
                  <Badge color={state.color}>{state.label}</Badge>
                </span>
                <span className="mt-1 block text-xs text-slate-500">
                  {g.homeroom_teacher_name || 'Tanpa wali kelas'} · {g.members} siswa
                </span>
                {g.state !== 'final' && (
                  <span className="mt-1 block text-xs">
                    <Badge color={result.color}>{result.label}</Badge>
                  </span>
                )}
              </button>
            )
          })}
        </div>
        {status.loading && !data ? (
          <div className="py-10 text-center text-brand-600">
            <Spinner className="size-6" />
          </div>
        ) : !data ? null : (
          <div className="space-y-4">
            <div className="rounded-xl bg-white p-4 shadow-sm ring-1 ring-slate-200">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <div>
                  <h3 className="text-lg font-semibold text-slate-800">{data.class_group.name}</h3>
                  <p className="text-sm text-slate-500">
                    Wali kelas: {data.class_group.homeroom_teacher_name || '-'}
                  </p>
                </div>
                <Badge color={REPORT_STATES[data.state].color}>{data.state_label}</Badge>
              </div>
              <StatusSteps state={data.state} released={Boolean(data.released_at)} />
              {data.released_at && (
                <p className="mt-3 flex items-center gap-2 text-sm font-medium text-brand-700">
                  <UserCheck className="size-4" aria-hidden="true" /> Sudah dirilis ke akun siswa
                  (menu Rapor Saya) · {data.released_by || '-'} · {formatDate(data.released_at)}
                </p>
              )}
              {data.state === 'draft' && data.return_note && (
                <Alert type="warning" className="mt-3">
                  Catatan: {data.return_note}
                </Alert>
              )}
              {data.state !== 'final' && data.summary.result === 'passed' && (
                <p className="mt-3 flex items-center gap-2 text-sm font-medium text-brand-700">
                  <CheckCircle2 className="size-4" aria-hidden="true" /> Lolos validasi otomatis.
                </p>
              )}
              <div className="mt-4 flex flex-wrap gap-2">
                {data.roles.submit && data.state === 'draft' && (
                  <Button
                    onClick={() => run('submit')}
                    loading={busy === 'submit'}
                    disabled={!data.can.submit}
                  >
                    <Send className="size-4" aria-hidden="true" /> Ajukan ke Waka Kurikulum
                  </Button>
                )}
                {data.can.return && (
                  <Button variant="secondary" onClick={() => setDialog('return')}>
                    <Undo2 className="size-4" aria-hidden="true" /> Kembalikan ke wali kelas
                  </Button>
                )}
                {data.roles.validate && data.state === 'submitted' && (
                  <Button
                    onClick={() => run('validate', { confirmed: confirmed ? warnings : [] })}
                    loading={busy === 'validate'}
                    disabled={!data.can.validate || (warnings.length > 0 && !confirmed)}
                  >
                    <Lock className="size-4" aria-hidden="true" /> Validasi &amp; kunci
                  </Button>
                )}
                <Button
                  variant={data.state === 'final' ? 'primary' : 'secondary'}
                  onClick={() =>
                    window.open(
                      `/cetak/rapor/${classGroup}?${new URLSearchParams({ term })}`,
                      '_blank',
                    )
                  }
                  title={
                    data.state === 'final'
                      ? 'Cetak rapor semua siswa rombel ini'
                      : 'Pratinjau (bertanda DRAF sampai rapor Final)'
                  }
                >
                  <Printer className="size-4" aria-hidden="true" />{' '}
                  {data.state === 'final' ? 'Cetak Rapor' : 'Pratinjau Rapor'}
                </Button>
                {data.can.release && (
                  <Button
                    onClick={() => run('release')}
                    loading={busy === 'release'}
                    title="Siswa dapat melihat & mengunduh rapor ini di menu Rapor Saya"
                  >
                    <UserCheck className="size-4" aria-hidden="true" /> Rilis ke siswa
                  </Button>
                )}
                {data.can.withdraw && (
                  <Button
                    variant="secondary"
                    onClick={() => run('withdraw')}
                    loading={busy === 'withdraw'}
                  >
                    <UserX className="size-4" aria-hidden="true" /> Tarik rilis
                  </Button>
                )}
                {data.can.unlock && (
                  <Button variant="secondary" onClick={() => setDialog('unlock')}>
                    <LockOpen className="size-4" aria-hidden="true" /> Buka kunci
                  </Button>
                )}
              </div>
              {data.roles.validate && data.state === 'submitted' && warnings.length > 0 && (
                <label className="mt-3 flex items-start gap-2 text-sm text-slate-700">
                  <input
                    type="checkbox"
                    className="mt-0.5"
                    checked={confirmed}
                    onChange={(e) => setConfirmed(e.target.checked)}
                  />
                  Saya sudah memeriksa {warnings.length} peringatan di bawah dan menyetujuinya
                  (tercatat di log).
                </label>
              )}
              {data.roles.submit && data.state === 'draft' && !data.can.submit && (
                <p className="mt-3 text-sm text-red-700">
                  Perbaiki semua masalah &quot;Harus diperbaiki&quot; sebelum mengajukan.
                </p>
              )}
            </div>
            {data.state !== 'final' && (
              <>
                <IssueList issues={data.issues} level="blocker" />
                <IssueList issues={data.issues} level="warning" />
              </>
            )}
            <div className="rounded-xl bg-white p-4 shadow-sm ring-1 ring-slate-200">
              <h4 className="mb-2 font-semibold text-slate-800">Riwayat</h4>
              {data.history.length === 0 ? (
                <p className="text-sm text-slate-500">Belum ada riwayat.</p>
              ) : (
                <ul className="space-y-2 text-sm">
                  {data.history.map((h) => (
                    <li key={h.id} className="border-l-2 border-brand-200 pl-3">
                      <span className="font-medium text-slate-800">{h.action_label}</span>
                      <span className="text-slate-500">
                        {' '}
                        · {h.user || '-'} · {formatDate(h.created_at)}
                      </span>
                      {h.note && <span className="block text-slate-600">{h.note}</span>}
                    </li>
                  ))}
                </ul>
              )}
            </div>
            <GradeChangesPanel changes={data.grade_changes} />
          </div>
        )}
      </div>
      {dialog === 'return' && (
        <NoteModal
          title="Kembalikan ke wali kelas"
          label="Catatan untuk wali kelas"
          confirmText="Kembalikan"
          onClose={() => setDialog('')}
          onSubmit={(note) => act('return', { note })}
        />
      )}
      {dialog === 'unlock' && (
        <NoteModal
          title="Buka kunci rapor"
          label="Alasan membuka kunci (tercatat di log). Rilis ke siswa ikut ditarik."
          confirmText="Buka kunci"
          onClose={() => setDialog('')}
          onSubmit={(note) => act('unlock', { note })}
        />
      )}
    </section>
  )
}
