import { ArrowUp, Sparkles } from 'lucide-react'
import { useEffect, useId, useState, type FormEvent, type KeyboardEvent } from 'react'
import { Button } from '../../components/ui/Button'

const MAX_QUERY_LENGTH = 4_000

interface QueryEditorProps {
  onSubmit: (query: string) => void
  pending?: boolean
  disabled?: boolean
  suggestions?: string[]
  initialValue?: string
}

export function QueryEditor({ onSubmit, pending = false, disabled = false, suggestions = [], initialValue = '' }: QueryEditorProps) {
  const [query, setQuery] = useState(initialValue)
  const hintId = useId()
  const error = query.length > MAX_QUERY_LENGTH ? `Keep the question under ${MAX_QUERY_LENGTH.toLocaleString()} characters.` : null
  useEffect(() => setQuery(initialValue), [initialValue])
  const submit = (event: FormEvent) => {
    event.preventDefault()
    const normalized = query.trim()
    if (normalized && !error && !disabled && !pending) onSubmit(normalized)
  }
  const keyboardSubmit = (event: KeyboardEvent<HTMLTextAreaElement>) => {
    if ((event.metaKey || event.ctrlKey) && event.key === 'Enter') {
      event.preventDefault()
      event.currentTarget.form?.requestSubmit()
    }
  }
  return <form onSubmit={submit}>
    {suggestions.length > 0 && <div className="mb-3 flex gap-2 overflow-x-auto pb-1" aria-label="Suggested questions">{suggestions.slice(0, 4).map((suggestion) => <button className="shrink-0 rounded-full border border-slate-200 bg-white px-3 py-1.5 text-xs font-medium text-slate-600 hover:border-violet-300 hover:text-violet-700 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-300" key={suggestion} onClick={() => setQuery(suggestion)} type="button">{suggestion}</button>)}</div>}
    <label htmlFor="analysis-query" className="sr-only">What do you want to understand?</label>
    <div className={`rounded-2xl border bg-white p-2 shadow-sm focus-within:ring-4 dark:bg-slate-900 ${error ? 'border-rose-400 focus-within:ring-rose-100' : 'border-slate-200 focus-within:border-violet-400 focus-within:ring-violet-100 dark:border-slate-700'}`}>
      <textarea id="analysis-query" aria-describedby={hintId} aria-invalid={Boolean(error)} rows={4} value={query} onKeyDown={keyboardSubmit} onChange={(event) => setQuery(event.target.value)} placeholder="Ask a question about this dataset…" className="w-full resize-none rounded-xl border-0 bg-transparent px-3 py-2 text-base text-slate-950 outline-none placeholder:text-slate-400 dark:text-white" />
      <div className="flex flex-wrap items-center justify-between gap-3 border-t border-slate-100 px-2 pt-2 dark:border-slate-800">
        <span id={hintId} className={`flex items-center gap-2 text-xs ${error ? 'text-rose-700' : 'text-slate-500'}`}><Sparkles aria-hidden="true" className="h-4 w-4 text-violet-600" />{error ?? `${query.length.toLocaleString()}/${MAX_QUERY_LENGTH.toLocaleString()} · Ctrl/⌘ + Enter to run`}</span>
        <Button aria-label={pending ? 'Running workflow' : 'Generate insight'} disabled={!query.trim() || pending || disabled || Boolean(error)} type="submit">{pending ? 'Running…' : 'Ask VizMind'}<ArrowUp className="h-4 w-4" /></Button>
      </div>
    </div>
  </form>
}
