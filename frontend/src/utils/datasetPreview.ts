import type { DatasetPreview } from '../types/workflow'
import type { SupportedFileFormat } from './fileValidation'

const PREVIEW_BYTES = 256 * 1024
const PREVIEW_ROWS = 25
const PREVIEW_COLUMNS = 50

function inferValueType(values: unknown[]): string {
  const present = values.filter((value) => value !== null && value !== undefined && value !== '')
  if (present.length === 0) return 'empty'
  if (present.every((value) => typeof value === 'boolean' || /^(true|false|yes|no)$/iu.test(String(value)))) return 'boolean'
  if (present.every((value) => typeof value === 'number' || Number.isFinite(Number(String(value).replace(/[$,%]/gu, ''))))) return 'number'
  if (present.every((value) => !Number.isNaN(Date.parse(String(value))) && /[-/:T]/u.test(String(value)))) return 'date'
  return 'text'
}

function parseCsv(source: string): string[][] {
  const rows: string[][] = []
  let row: string[] = []
  let cell = ''
  let quoted = false
  for (let index = 0; index < source.length && rows.length <= PREVIEW_ROWS; index += 1) {
    const character = source[index]
    if (character === '"') {
      if (quoted && source[index + 1] === '"') {
        cell += '"'
        index += 1
      } else quoted = !quoted
    } else if (character === ',' && !quoted) {
      row.push(cell)
      cell = ''
    } else if ((character === '\n' || character === '\r') && !quoted) {
      if (character === '\r' && source[index + 1] === '\n') index += 1
      row.push(cell)
      if (row.some((value) => value.trim())) rows.push(row)
      row = []
      cell = ''
    } else cell += character
  }
  if (cell || row.length) {
    row.push(cell)
    if (row.some((value) => value.trim())) rows.push(row)
  }
  return rows
}

function csvPreview(filename: string, source: string, truncated: boolean): DatasetPreview {
  const normalized = source.replace(/^\uFEFF/u, '')
  const delimiters = [',', ';', '\t', '|']
  const firstLine = normalized.split(/\r?\n/u, 1)[0] ?? ''
  const delimiter = delimiters.reduce((best, candidate) => firstLine.split(candidate).length > firstLine.split(best).length ? candidate : best)
  const rows = parseCsv(delimiter === ',' ? normalized : normalized.replaceAll(delimiter, ','))
  const columns = (rows.shift() ?? []).slice(0, PREVIEW_COLUMNS).map((value, index) => value.trim() || `Column ${index + 1}`)
  const previewRows = rows.slice(0, PREVIEW_ROWS).map((row) => row.slice(0, columns.length))
  return {
    filename,
    columns,
    rows: previewRows,
    inferredTypes: Object.fromEntries(columns.map((column, index) => [column, inferValueType(previewRows.map((row) => row[index]))])),
    totalRows: truncated ? null : previewRows.length,
    truncated: truncated || rows.length > PREVIEW_ROWS,
    warnings: columns.length >= PREVIEW_COLUMNS ? ['Only the first 50 columns are shown in the browser preview.'] : [],
    sheets: [],
  }
}

function jsonPreview(filename: string, source: string, truncated: boolean): DatasetPreview {
  const parsed = JSON.parse(source) as unknown
  let records: Record<string, unknown>[]
  if (Array.isArray(parsed)) records = parsed.filter((item): item is Record<string, unknown> => typeof item === 'object' && item !== null && !Array.isArray(item))
  else if (typeof parsed === 'object' && parsed !== null) {
    const entries = Object.entries(parsed)
    const length = Math.max(0, ...entries.map(([, value]) => Array.isArray(value) ? value.length : 0))
    records = Array.from({ length }, (_, rowIndex) => Object.fromEntries(entries.map(([key, value]) => [key, Array.isArray(value) ? value[rowIndex] : null])))
  } else records = []
  const columns = [...new Set(records.flatMap((record) => Object.keys(record)))].slice(0, PREVIEW_COLUMNS)
  const rows = records.slice(0, PREVIEW_ROWS).map((record) => columns.map((column) => record[column] ?? null))
  return {
    filename,
    columns,
    rows,
    inferredTypes: Object.fromEntries(columns.map((column, index) => [column, inferValueType(rows.map((row) => row[index]))])),
    totalRows: truncated ? null : records.length,
    truncated: truncated || records.length > PREVIEW_ROWS,
    warnings: [],
    sheets: [],
  }
}

export async function inspectDataset(file: File, format: SupportedFileFormat): Promise<DatasetPreview> {
  if (format !== 'csv' && format !== 'json') {
    return {
      filename: file.name,
      columns: [],
      rows: [],
      inferredTypes: {},
      totalRows: null,
      truncated: false,
      warnings: [
        format === 'xlsx'
          ? 'Workbook schema is confirmed by the backend during workflow execution. Enter a sheet name if the data is not on the first visible sheet.'
          : 'Parquet schema is confirmed by the backend during workflow execution.',
      ],
      sheets: [],
    }
  }
  const truncated = file.size > PREVIEW_BYTES
  const source = await file.slice(0, PREVIEW_BYTES).text()
  try {
    return format === 'csv' ? csvPreview(file.name, source, truncated) : jsonPreview(file.name, source, truncated)
  } catch {
    return {
      filename: file.name,
      columns: [],
      rows: [],
      inferredTypes: {},
      totalRows: null,
      truncated,
      warnings: ['A safe browser preview could not be created. The API will perform authoritative validation.'],
      sheets: [],
    }
  }
}
