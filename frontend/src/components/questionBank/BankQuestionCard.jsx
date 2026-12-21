import { AlertTriangle, CheckCircle2, OctagonAlert } from 'lucide-react'
import { questionDir } from '../../utils/assessments'
import {
  LEVELS,
  VERDICTS,
  choiceLetter,
  isCorrectChoice,
  percentOf,
  topDistractor,
} from '../../utils/questionBank'
import Badge from '../Badge'
import { ChoiceContent, QuestionBody } from '../QuestionContent'
import RichText from '../RichText'

/**
 * Satu soal Bank Soal: isi soal (dengan gambar), kunci, dan analisis butir — tingkat kesukaran, daya
 * beda, dan sebaran jawaban per pilihan. Dipakai halaman rincian paket dan halaman cetak (`print`).
 * `showKey=false` (untuk siswa) juga menyembunyikan analisis, karena kunci bisa ditebak dari sebarannya.
 */
export default function BankQuestionCard({ question, showKey = true, print = false }) {
  const stats = question.analysis
  const counts = showKey ? stats.choice_counts : null
  const hasChoices = ['choice', 'multiple', 'category'].includes(question.kind)
  const distractor = showKey ? topDistractor(question) : null

  return (
    <article
      className={
        print
          ? 'break-inside-avoid border-b border-slate-300 py-3'
          : 'rounded-xl bg-white p-4 shadow-sm ring-1 ring-slate-200'
      }
    >
      <div className="mb-3 flex flex-wrap items-center gap-2 text-xs">
        <span className="font-semibold text-slate-900">Soal {question.number}</span>
        <Badge>{question.kind_label}</Badge>
        <span className="text-slate-500">{question.points} poin</span>
        {showKey && <AnalysisBadges stats={stats} />}
      </div>

      <QuestionBody question={question} />

      {hasChoices && (
        <ul className="mt-3 space-y-1.5">
          {question.choices.map((_, index) => {
            const correct = showKey && isCorrectChoice(question, index)
            const count = counts?.[index]
            const option = stats.options?.[index]
            return (
              <li
                key={index}
                className={`flex items-start gap-2 rounded-lg px-2 py-1.5 text-sm ${
                  correct ? 'bg-brand-50 ring-1 ring-brand-200' : ''
                }`}
              >
                <span className={`w-5 shrink-0 font-semibold ${correct ? 'text-brand-700' : ''}`}>
                  {question.kind === 'category' ? `${index + 1}.` : `${choiceLetter(index)}.`}
                </span>
                <ChoiceContent question={question} index={index} />
                {question.kind === 'category' && showKey && (
                  <span className="shrink-0 text-xs font-semibold text-brand-700">
                    {question.category_labels[question.correct_choices[index]] ?? '?'}
                  </span>
                )}
                {correct && (
                  <CheckCircle2 className="size-4 shrink-0 text-brand-600" aria-label="Kunci" />
                )}
                {count !== undefined && (
                  <ChoiceBar
                    count={count}
                    total={stats.respondents}
                    correct={correct}
                    option={option}
                  />
                )}
              </li>
            )
          })}
        </ul>
      )}

      {!hasChoices && showKey && question.kind !== 'essay' && (
        <div className="mt-3 rounded-lg bg-brand-50 px-3 py-2 text-sm ring-1 ring-brand-200">
          <span className="font-semibold text-brand-800">Kunci: </span>
          <RichText text={question.key_text} dir={questionDir(question)} as="span" />
        </div>
      )}

      {showKey && (distractor || stats.blank > 0) && (
        <p className="mt-2 text-xs text-slate-600">
          {distractor && (
            <>
              Pengecoh paling banyak dipilih: <b>{choiceLetter(distractor.index)}</b> (
              {distractor.count} siswa).{' '}
            </>
          )}
          {stats.blank > 0 && <>Tidak dijawab: {stats.blank} siswa.</>}
        </p>
      )}
      {showKey && stats.findings?.length > 0 && (
        <ul className="mt-3 space-y-1 rounded-lg bg-amber-50 px-3 py-2 text-xs text-amber-900 ring-1 ring-amber-200">
          {stats.findings.map((finding) => (
            <li key={finding.code} className="flex gap-1.5">
              {finding.level === 'danger' ? (
                <OctagonAlert
                  className="mt-0.5 size-3.5 shrink-0 text-red-600"
                  aria-hidden="true"
                />
              ) : (
                <AlertTriangle
                  className="mt-0.5 size-3.5 shrink-0 text-amber-600"
                  aria-hidden="true"
                />
              )}
              <span className={finding.level === 'danger' ? 'font-semibold text-red-800' : ''}>
                {finding.text}
              </span>
            </li>
          ))}
        </ul>
      )}
      {showKey && stats.by_class?.length > 1 && (
        <p className="mt-2 flex flex-wrap gap-1.5 text-xs text-slate-600">
          <span>Kesukaran per kelas:</span>
          {stats.by_class.map((c) => (
            <span key={c.classroom} className="rounded bg-slate-100 px-1.5 py-0.5">
              {c.classroom} <b>{c.p}</b>
            </span>
          ))}
        </p>
      )}
      {!showKey || question.has_answer_key || question.kind === 'essay' ? null : (
        <p className="mt-2 text-xs font-semibold text-red-700">
          Soal ini belum punya kunci jawaban.
        </p>
      )}
    </article>
  )
}

/** Lencana kesukaran, daya beda, r, rekomendasi, dan jumlah siswa yang benar. */
function AnalysisBadges({ stats }) {
  const level = LEVELS[stats.level]
  const verdict = VERDICTS[stats.verdict]
  return (
    <>
      {level ? (
        <Badge color={level.color}>
          {level.label} · P {stats.p}
        </Badge>
      ) : (
        <Badge>Belum dikerjakan</Badge>
      )}
      {stats.discrimination !== null && (
        <span
          className={stats.low_discrimination ? 'font-semibold text-red-700' : 'text-slate-500'}
        >
          Daya beda {stats.discrimination}
        </span>
      )}
      {stats.r !== null && (
        <span
          className={stats.low_discrimination ? 'font-semibold text-red-700' : 'text-slate-500'}
          title="Point-biserial: korelasi soal dengan skor total (-1..1)"
        >
          r {stats.r}
        </span>
      )}
      {verdict && <Badge color={verdict.color}>{verdict.label}</Badge>}
      {stats.graded > 0 && (
        <span className="text-slate-500">
          Benar {stats.correct}/{stats.graded} siswa
        </span>
      )}
    </>
  )
}

/** Batang kecil: berapa persen siswa memilih pilihan ini. */
function ChoiceBar({ count, total, correct, option }) {
  const percent = percentOf(count, total)
  return (
    <span className="flex w-40 shrink-0 items-center gap-1.5 text-xs text-slate-600 sm:w-48">
      <span className="h-2 flex-1 overflow-hidden rounded-full bg-slate-100">
        <span
          className={`block h-full rounded-full ${correct ? 'bg-brand-500' : 'bg-slate-400'}`}
          style={{ width: `${percent}%` }}
        />
      </span>
      <span className="w-14 text-right tabular-nums">
        {count} ({percent}%)
      </span>
      {option && (
        <span
          className="w-12 text-right text-[11px] text-slate-500 tabular-nums"
          title="Pemilih dari kelompok atas (27% nilai tertinggi) / kelompok bawah (27% terendah)"
          aria-label={`Kelompok atas ${option.upper}, kelompok bawah ${option.lower}`}
        >
          ↑{option.upper} ↓{option.lower}
        </span>
      )}
    </span>
  )
}
