export const MAX_UPLOAD_BYTES = 25 * 1024 * 1024
export const MAX_UPLOAD_FILES = 10

const FORMAT_BY_EXTENSION = {
  csv: 'csv',
  json: 'json',
  xlsx: 'xlsx',
  parquet: 'parquet',
  pq: 'parquet',
} as const

export type SupportedFileFormat = (typeof FORMAT_BY_EXTENSION)[keyof typeof FORMAT_BY_EXTENSION]

export interface FileValidationResult {
  format: SupportedFileFormat | null
  errors: string[]
  warnings: string[]
}

function extensionOf(name: string): string {
  return name.split('.').pop()?.toLocaleLowerCase() ?? ''
}

function startsWith(bytes: Uint8Array, signature: number[]): boolean {
  return signature.every((value, index) => bytes[index] === value)
}

export async function validateDatasetFile(file: File): Promise<FileValidationResult> {
  const extension = extensionOf(file.name)
  const format = FORMAT_BY_EXTENSION[extension as keyof typeof FORMAT_BY_EXTENSION] ?? null
  const errors: string[] = []
  const warnings: string[] = []

  if (!format) errors.push('Choose CSV, JSON, XLSX, Parquet, or PQ data.')
  if (file.size === 0) errors.push('The selected file is empty.')
  if (file.size > MAX_UPLOAD_BYTES) errors.push('The file exceeds the 25 MB upload limit.')
  if (/[\u0000-\u001f]/u.test(file.name)) errors.push('The filename contains unsupported control characters.')
  if (file.name.length > 255) errors.push('The filename exceeds 255 characters.')
  if (!format || errors.length > 0 || file.size === 0) return { format, errors, warnings }

  const head = new Uint8Array(await file.slice(0, 12).arrayBuffer())
  if (format === 'xlsx' && !startsWith(head, [0x50, 0x4b, 0x03, 0x04])) {
    errors.push('The file extension says XLSX, but the content is not an Excel workbook.')
  }
  if (format === 'parquet') {
    const tail = new Uint8Array(await file.slice(Math.max(0, file.size - 4)).arrayBuffer())
    const parquet = [0x50, 0x41, 0x52, 0x31]
    if (!startsWith(head, parquet) || !startsWith(tail, parquet)) {
      errors.push('The file extension says Parquet, but the PAR1 signature is missing.')
    }
  }
  if (format === 'json') {
    const prefix = await file.slice(0, Math.min(file.size, 512)).text()
    if (!['[', '{'].includes(prefix.replace(/^\uFEFF/u, '').trimStart()[0] ?? '')) {
      errors.push('JSON datasets must start with an array or object.')
    }
  }
  if (format === 'csv' && head.includes(0)) {
    errors.push('The CSV appears to contain binary data.')
  }
  if (format === 'xlsx') warnings.push('Encrypted, macro-enabled, and oversized workbook archives are rejected by the API.')
  return { format, errors, warnings }
}
