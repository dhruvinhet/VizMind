import { describe, expect, it } from 'vitest'
import { inspectDataset } from './datasetPreview'

describe('bounded browser dataset preview', () => {
  it('profiles CSV columns and sample types before AI execution', async () => {
    const preview = await inspectDataset(new File(['Region,Revenue,Active\nNorth,1200,yes\nSouth,900,no'], 'sales.csv'), 'csv')
    expect(preview.columns).toEqual(['Region', 'Revenue', 'Active'])
    expect(preview.inferredTypes).toMatchObject({ Region: 'text', Revenue: 'number', Active: 'boolean' })
    expect(preview.rows).toHaveLength(2)
  })

  it('profiles flat JSON records and explains binary preview limits', async () => {
    const json = await inspectDataset(new File(['[{"region":"North","sales":5}]'], 'sales.json'), 'json')
    const workbook = await inspectDataset(new File(['PK'], 'sales.xlsx'), 'xlsx')
    expect(json.columns).toEqual(['region', 'sales'])
    expect(workbook.warnings[0]).toMatch(/backend/i)
  })
})
