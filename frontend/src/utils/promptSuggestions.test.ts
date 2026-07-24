import { describe, expect, it } from 'vitest'
import type { DatasetPreview } from '../types/workflow'
import { suggestedQuestions } from './promptSuggestions'

const farmPreview: DatasetPreview = {
  filename: 'farms.csv',
  columns: ['farm_id', 'region', 'soil_moisture_%', 'planting_date'],
  rows: [
    ['FARM0001', 'North', '35.95', '2024-01-01'],
    ['FARM0002', 'South', '19.74', '2024-01-02'],
    ['FARM0003', 'North', '29.32', '2024-01-03'],
    ['FARM0004', 'East', '30.1', '2024-01-04'],
    ['FARM0005', 'West', '28.2', '2024-01-05'],
  ],
  inferredTypes: {
    farm_id: 'text',
    region: 'text',
    'soil_moisture_%': 'number',
    planting_date: 'date',
  },
  totalRows: 5,
  truncated: false,
  warnings: [],
  sheets: [],
}

describe('suggestedQuestions', () => {
  it('uses numeric measures and excludes identifier columns from analytical roles', () => {
    const suggestions = suggestedQuestions(farmPreview)

    expect(suggestions).toContain('Compare average soil_moisture_% by region using a bar chart')
    expect(suggestions).toContain('Show the distribution of soil_moisture_% using a histogram')
    expect(suggestions.join(' ')).not.toContain('distribution of farm_id')
    expect(suggestions.join(' ')).not.toContain('by farm_id using a bar chart')
  })

  it('falls back to safe schema-neutral questions without a preview', () => {
    expect(suggestedQuestions()).toHaveLength(3)
  })
})
