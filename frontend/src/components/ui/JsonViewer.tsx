export function JsonViewer({ value }: { value: unknown }) {
  return <pre className="max-h-96 overflow-auto rounded-xl bg-slate-950 p-4 text-xs leading-6 text-slate-200">{JSON.stringify(value, null, 2)}</pre>
}
