import type { DatasetPayload } from '../types/workflow'

type VegaSpec = Record<string, unknown>
type RecordValue = Record<string, unknown>

export interface PreparedVisualization {
  specification: VegaSpec
  values: RecordValue[]
  sourceRows: number
  outputRows: number
  sampled: boolean
}

function objectValue(value: unknown): value is RecordValue {
  return typeof value === 'object' && value !== null && !Array.isArray(value)
}

function fieldValue(row: unknown[], field: string, indexes: Map<string, number>): unknown {
  const index = indexes.get(field)
  return index === undefined ? undefined : row[index]
}

function matchesPredicate(row: unknown[], predicate: unknown, indexes: Map<string, number>): boolean {
  if (!objectValue(predicate)) return true
  if (objectValue(predicate.not)) return !matchesPredicate(row, predicate.not, indexes)
  const field = typeof predicate.field === 'string' ? predicate.field : null
  if (!field) return true
  const value = fieldValue(row, field, indexes)
  if ('equal' in predicate) return value === predicate.equal || String(value) === String(predicate.equal)
  if (Array.isArray(predicate.oneOf)) return predicate.oneOf.some((candidate) => candidate === value || String(candidate) === String(value))
  if (Array.isArray(predicate.range) && predicate.range.length === 2) return Number(value) >= Number(predicate.range[0]) && Number(value) <= Number(predicate.range[1])
  if ('gt' in predicate) return Number(value) > Number(predicate.gt)
  if ('gte' in predicate) return Number(value) >= Number(predicate.gte)
  if ('lt' in predicate) return Number(value) < Number(predicate.lt)
  if ('lte' in predicate) return Number(value) <= Number(predicate.lte)
  return true
}

function filteredRows(dataset: DatasetPayload, specification: VegaSpec): unknown[][] {
  const indexes = new Map(dataset.raw_dataframe.columns.map((column, index) => [column, index]))
  const transforms = Array.isArray(specification.transform) ? specification.transform : []
  const predicates = transforms.filter(objectValue).map((transform) => transform.filter).filter(Boolean)
  if (!predicates.length) return dataset.raw_dataframe.rows
  return dataset.raw_dataframe.rows.filter((row) => predicates.every((predicate) => matchesPredicate(row, predicate, indexes)))
}

function encodedChannels(specification: VegaSpec): Array<[string, RecordValue]> {
  if (!objectValue(specification.encoding)) return []
  return Object.entries(specification.encoding).filter((entry): entry is [string, RecordValue] => objectValue(entry[1]))
}

function aggregateValue(values: unknown[], aggregate: string): number {
  if (aggregate === 'count') return values.length
  if (aggregate === 'distinct') return new Set(values.map((value) => JSON.stringify(value))).size
  const numeric = values.map(Number).filter(Number.isFinite)
  if (!numeric.length) return 0
  if (aggregate === 'sum') return numeric.reduce((total, value) => total + value, 0)
  if (aggregate === 'min') return Math.min(...numeric)
  if (aggregate === 'max') return Math.max(...numeric)
  if (aggregate === 'median') {
    numeric.sort((left, right) => left - right)
    const middle = Math.floor(numeric.length / 2)
    return numeric.length % 2 ? numeric[middle] : (numeric[middle - 1] + numeric[middle]) / 2
  }
  return numeric.reduce((total, value) => total + value, 0) / numeric.length
}

function histogram(specification: VegaSpec, rows: unknown[][], indexes: Map<string, number>): PreparedVisualization | null {
  const channels = encodedChannels(specification)
  const x = channels.find(([channel]) => channel === 'x')?.[1]
  if (!x || x.bin !== true || typeof x.field !== 'string') return null
  const numbers = rows.map((row) => Number(fieldValue(row, x.field as string, indexes))).filter(Number.isFinite)
  if (!numbers.length) return { specification, values: [], sourceRows: rows.length, outputRows: 0, sampled: false }
  const minimum = numbers.reduce((current, value) => Math.min(current, value), Number.POSITIVE_INFINITY)
  const maximum = numbers.reduce((current, value) => Math.max(current, value), Number.NEGATIVE_INFINITY)
  const count = Math.min(30, Math.max(5, Math.ceil(Math.sqrt(numbers.length))))
  const width = maximum === minimum ? 1 : (maximum - minimum) / count
  const bins = Array.from({ length: count }, (_, index) => ({ __bin_start: minimum + index * width, __bin_end: minimum + (index + 1) * width, __count: 0 }))
  numbers.forEach((value) => { bins[Math.min(count - 1, Math.floor((value - minimum) / width))].__count += 1 })
  const encoding = { ...(specification.encoding as RecordValue), x: { field: '__bin_start', type: 'quantitative', bin: { binned: true }, title: x.field }, x2: { field: '__bin_end' }, y: { field: '__count', type: 'quantitative', title: 'Count' } }
  const next = { ...specification, encoding, transform: undefined }
  return { specification: next, values: bins, sourceRows: rows.length, outputRows: bins.length, sampled: false }
}

export function prepareVisualizationData(specification: VegaSpec, dataset: DatasetPayload): PreparedVisualization {
  const indexes = new Map(dataset.raw_dataframe.columns.map((column, index) => [column, index]))
  const rows = filteredRows(dataset, specification)
  const histogramResult = histogram(specification, rows, indexes)
  if (histogramResult) return histogramResult
  const channels = encodedChannels(specification)
  const aggregates = channels.filter(([, channel]) => typeof channel.aggregate === 'string')
  const dimensions = channels.filter(([, channel]) => typeof channel.field === 'string' && typeof channel.aggregate !== 'string')
  if (aggregates.length > 0) {
    const groups = new Map<string, unknown[][]>()
    rows.forEach((row) => {
      const keyValues = dimensions.map(([, channel]) => fieldValue(row, channel.field as string, indexes))
      const key = JSON.stringify(keyValues)
      const current = groups.get(key)
      if (current) current.push(row)
      else groups.set(key, [row])
    })
    const values = [...groups.values()].map((group) => {
      const record: RecordValue = {}
      dimensions.forEach(([, channel]) => { record[channel.field as string] = fieldValue(group[0], channel.field as string, indexes) })
      aggregates.forEach(([, channel]) => {
        const aggregate = channel.aggregate as string
        const field = typeof channel.field === 'string' ? channel.field : '__count'
        record[field] = aggregateValue(group.map((row) => typeof channel.field === 'string' ? fieldValue(row, channel.field, indexes) : 1), aggregate)
      })
      return record
    })
    const encoding = Object.fromEntries(channels.map(([name, channel]) => {
      if (typeof channel.aggregate !== 'string') return [name, channel]
      const resolved = { ...channel }
      delete resolved.aggregate
      return [name, { ...resolved, field: typeof channel.field === 'string' ? channel.field : '__count' }]
    }))
    return { specification: { ...specification, encoding, transform: undefined }, values, sourceRows: rows.length, outputRows: values.length, sampled: false }
  }
  const fields = [...new Set(channels.map(([, channel]) => channel.field).filter((field): field is string => typeof field === 'string'))]
  const maximum = 10_000
  const sampled = rows.length > maximum
  const selected = sampled ? Array.from({ length: maximum }, (_, index) => rows[Math.floor(index * rows.length / maximum)]) : rows
  const values = selected.map((row) => Object.fromEntries(fields.map((field) => [field, fieldValue(row, field, indexes)])))
  return { specification: { ...specification, transform: undefined }, values, sourceRows: rows.length, outputRows: values.length, sampled }
}
