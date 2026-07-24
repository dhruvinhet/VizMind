import { describe, expect, it } from 'vitest'
import { validateDatasetFile } from './fileValidation'

describe('dataset file validation', () => {
  it('accepts a text CSV and rejects unsupported extensions', async () => {
    await expect(validateDatasetFile(new File(['region,revenue\nNorth,12'], 'sales.csv', { type: 'text/csv' }))).resolves.toMatchObject({ format: 'csv', errors: [] })
    const result = await validateDatasetFile(new File(['data'], 'sales.xls'))
    expect(result.errors[0]).toMatch(/CSV, JSON, XLSX/i)
  })

  it('rejects extension spoofing for Excel and Parquet', async () => {
    const workbook = await validateDatasetFile(new File(['not a zip'], 'sales.xlsx'))
    const parquet = await validateDatasetFile(new File(['PAR1missing footer'], 'sales.parquet'))
    expect(workbook.errors.join(' ')).toMatch(/not an Excel workbook/i)
    expect(parquet.errors.join(' ')).toMatch(/PAR1 signature/i)
  })
})
