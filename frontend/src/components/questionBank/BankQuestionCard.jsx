import { AlertTriangle, CheckCircle2 } from 'lucide-react'
import { questionDir } from '../../utils/assessments'
import {
  LEVELS,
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
 */
export default function BankQuestionCard({ question, showKey = true, print = false }) {
  const stats = question.analysis
  const level = LEVELS[stats.level]
  const counts = stats.choice_counts
  const hasChoices = ['choice', 'multiple', 'category'].includes(question.kind)
  const distractor = topDistractor(question)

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
        {stats.low_discrimination && (
          <span className="inline-flex items-center gap-1 font-semibold text-red-700">
            <AlertTriangle className="size-3.5" aria-hidden="true" /> Perlu ditinjau
          </span>
        )}
        {stats.graded > 0 && (
          <span className="text-slate-500">
            Benar {stats.correct}/{stats.graded} siswa
          </span>
        )}
      </div>

      <QuestionBody question={question} />

      {hasChoices && (
        <ul className="mt-3 space-y-1.5">
          {question.choices.map((_, index) => {
            const correct = showKey && isCorrectChoice(question, index)
            const count = counts?.[index]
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
                  <ChoiceBar count={count} total={stats.respondents} correct={correct} />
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

      {(distractor || stats.blank > 0) && (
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
      {!showKey || question.has_answer_key || question.kind === 'essay' ? null : (
        <p className="mt-2 text-xs font-semibold text-red-700">
          Soal ini belum punya kunci jawaban.
        </p>
      )}
    </article>
  )
}

/** Batang kecil: berapa persen siswa memilih pilihan ini. */
function ChoiceBar({ count, total, correct }) {
  const percent = percentOf(count, total)
  return (
    <span className="flex w-28 shrink-0 items-center gap-1.5 text-xs text-slate-600 sm:w-36">
      <span className="h-2 flex-1 overflow-hidden rounded-full bg-slate-100">
        <span
          className={`block h-full rounded-full ${correct ? 'bg-brand-500' : 'bg-slate-400'}`}
          style={{ width: `${percent}%` }}
        />
      </span>
      <span className="w-14 text-right tabular-nums">
        {count} ({percent}%)
      </span>
    </span>
  )
}
