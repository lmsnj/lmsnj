import { useState } from 'react'

/**
 * Kotak isian yang tersimpan sendiri saat ditinggalkan. `value` = nilai server; `parse(text)` = { ok, value };
 * `onSave(value)` boleh gagal (throw): ketikan tetap ada dan ditandai merah.
 */
export default function InlineField({
  value,
  parse,
  onSave,
  label,
  errorText,
  multiline = false,
  className = '',
  onKeyDown,
  ...props
}) {
  const [draft, setDraft] = useState(null) // { text, base, bad }: berlaku selama nilai server masih `base`
  const server = value ?? null
  const active = draft && draft.base === server ? draft : null
  const text = active ? active.text : (server ?? '')

  const commit = async () => {
    if (!active) return
    const parsed = parse(active.text)
    if (!parsed.ok) return setDraft({ ...active, bad: true })
    if (parsed.value === (server === '' ? null : server) || parsed.value === server)
      return setDraft(null)
    try {
      await onSave(parsed.value)
    } catch {
      setDraft((current) => current && { ...current, bad: true })
    }
  }
  const Tag = multiline ? 'textarea' : 'input'
  return (
    <Tag
      {...props}
      aria-label={label}
      aria-invalid={active?.bad || undefined}
      title={active?.bad ? errorText : undefined}
      value={text}
      onChange={(e) => setDraft({ text: e.target.value, base: server })}
      onBlur={commit}
      onKeyDown={onKeyDown}
      className={`rounded-lg border-0 bg-white text-base text-slate-800 ring-1 outline-none ring-inset placeholder:text-slate-400 focus:ring-2 focus:ring-brand-600 sm:text-sm ${
        active?.bad ? 'bg-red-50 ring-2 ring-red-500' : 'ring-slate-200'
      } ${className}`}
    />
  )
}
