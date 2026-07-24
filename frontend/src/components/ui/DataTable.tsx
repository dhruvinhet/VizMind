import { ChevronLeft, ChevronRight } from 'lucide-react'
import { useEffect, useMemo, useState } from 'react'
import { Button } from './Button'

interface DataTableProps {
  columns: string[]
  rows: unknown[][]
  limit?: number
  columnLimit?: number
  caption?: string
}

function rowKey(row: unknown[], absoluteIndex: number): string {
  return `${absoluteIndex}-${row.slice(0, 3).map((value) => String(value ?? '')).join('|')}`
}

export function DataTable({ columns, rows, limit = 10, columnLimit = 8, caption = 'Dataset preview' }: DataTableProps) {
  const [page, setPage] = useState(0)
  const [columnPage, setColumnPage] = useState(0)
  const pageCount = Math.max(1, Math.ceil(rows.length / limit))
  const columnPageCount = Math.max(1, Math.ceil(columns.length / columnLimit))
  useEffect(() => setPage(0), [rows])
  useEffect(() => setColumnPage(0), [columns])
  const visibleRows = useMemo(() => rows.slice(page * limit, (page + 1) * limit), [limit, page, rows])
  const visibleColumns = useMemo(() => columns.slice(columnPage * columnLimit, (columnPage + 1) * columnLimit), [columnLimit, columnPage, columns])
  const columnOffset = columnPage * columnLimit

  if (!columns.length) return <p className="rounded-xl border border-dashed border-slate-300 p-5 text-sm text-slate-500">No preview columns are available.</p>
  return (
    <div>
      <div className="max-w-full overflow-auto rounded-xl border border-slate-200 dark:border-slate-700">
        <table className="min-w-full text-left text-sm">
          <caption className="sr-only">{caption}. Showing rows {rows.length ? page * limit + 1 : 0}–{Math.min((page + 1) * limit, rows.length)} of {rows.length} and columns {columnOffset + 1}–{Math.min(columnOffset + columnLimit, columns.length)} of {columns.length}.</caption>
          <thead className="bg-slate-50 text-xs uppercase tracking-wide text-slate-500 dark:bg-slate-800 dark:text-slate-300">
            <tr>{visibleColumns.map((column) => <th className="whitespace-nowrap px-4 py-3 font-semibold" key={column} scope="col">{column}</th>)}</tr>
          </thead>
          <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
            {visibleRows.map((row, rowIndex) => <tr key={rowKey(row, page * limit + rowIndex)} className="hover:bg-slate-50/70 dark:hover:bg-slate-800/70">{visibleColumns.map((column, visibleIndex) => {
              const value = String(row[columnOffset + visibleIndex] ?? '—')
              return <td className="max-w-64 px-4 py-3 text-slate-700 dark:text-slate-200" key={column}><span className="block truncate whitespace-nowrap" title={value}>{value}</span></td>
            })}</tr>)}
          </tbody>
        </table>
      </div>
      {(pageCount > 1 || columnPageCount > 1) && <div className="mt-3 flex flex-wrap items-center justify-between gap-3 text-xs text-slate-500">
        <div className="flex items-center gap-2"><Button aria-label="Previous rows" disabled={page === 0} onClick={() => setPage((value) => value - 1)} size="sm" variant="ghost"><ChevronLeft className="h-4 w-4" /></Button><span>Rows {page + 1}/{pageCount}</span><Button aria-label="Next rows" disabled={page + 1 >= pageCount} onClick={() => setPage((value) => value + 1)} size="sm" variant="ghost"><ChevronRight className="h-4 w-4" /></Button></div>
        <div className="flex items-center gap-2"><Button aria-label="Previous columns" disabled={columnPage === 0} onClick={() => setColumnPage((value) => value - 1)} size="sm" variant="ghost"><ChevronLeft className="h-4 w-4" /></Button><span>Columns {columnPage + 1}/{columnPageCount}</span><Button aria-label="Next columns" disabled={columnPage + 1 >= columnPageCount} onClick={() => setColumnPage((value) => value + 1)} size="sm" variant="ghost"><ChevronRight className="h-4 w-4" /></Button></div>
      </div>}
    </div>
  )
}
