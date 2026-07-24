import { describe, expect, it } from 'vitest'
import type { DatasetPayload } from '../types/workflow'
import { prepareVisualizationData } from './visualizationData'

function dataset(rows: unknown[][]): DatasetPayload {
  return { row_count: rows.length, raw_dataframe: { columns: ['Region', 'Revenue'], rows } } as DatasetPayload
}

describe('bounded visualization preparation', () => {
  it('aggregates records before sending data into Vega', () => {
    const result = prepareVisualizationData({ mark: { type: 'bar' }, encoding: { x: { field: 'Region', type: 'nominal' }, y: { field: 'Revenue', type: 'quantitative', aggregate: 'sum' } } }, dataset([['North', 10], ['North', 5], ['South', 8]]))
    expect(result.values).toEqual([{ Region: 'North', Revenue: 15 }, { Region: 'South', Revenue: 8 }])
    expect((result.specification.encoding as Record<string, Record<string, unknown>>).y.aggregate).toBeUndefined()
    expect(result.outputRows).toBe(2)
  })

  it('bounds unaggregated charts to ten thousand records', () => {
    const rows = Array.from({ length: 10_050 }, (_, index) => [index, index * 2])
    const result = prepareVisualizationData({ encoding: { x: { field: 'Region' }, y: { field: 'Revenue' } } }, dataset(rows))
    expect(result.values).toHaveLength(10_000)
    expect(result.sampled).toBe(true)
  })
})
