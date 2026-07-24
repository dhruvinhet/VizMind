import type { DatasetPreview } from '../types/workflow'

const IDENTIFIER_NAME = /(^|[_\s-])(id|uuid|guid|key|code|number|no)($|[_\s-])/iu

function isLikelyIdentifier(preview: DatasetPreview, column: string): boolean {
  if (IDENTIFIER_NAME.test(column)) return true
  const index = preview.columns.indexOf(column)
  const values = preview.rows
    .map((row) => row[index])
    .filter((value) => value !== null && value !== undefined && value !== '')
    .map(String)
  return values.length >= 5 && new Set(values).size === values.length
}

/** Build prompts that respect the lightweight browser schema preview. */
export function suggestedQuestions(preview?: DatasetPreview): string[] {
  if (!preview?.columns.length) {
    return [
      'Summarize the most important pattern in this dataset',
      'Show the strongest comparison using an appropriate chart',
      'Create a table of the most relevant fields',
    ]
  }

  const numeric = preview.columns.filter((column) => preview.inferredTypes[column] === 'number')
  const temporal = preview.columns.filter((column) => preview.inferredTypes[column] === 'date')
  const categorical = preview.columns.filter((column) => {
    const type = preview.inferredTypes[column]
    return (type === 'text' || type === 'boolean') && !isLikelyIdentifier(preview, column)
  })
  const identifiers = preview.columns.filter((column) => isLikelyIdentifier(preview, column))
  const suggestions: string[] = []

  if (numeric[0] && categorical[0]) {
    suggestions.push(`Compare average ${numeric[0]} by ${categorical[0]} using a bar chart`)
  }
  if (numeric[0]) {
    suggestions.push(`Show the distribution of ${numeric[0]} using a histogram`)
  }
  if (temporal[0] && numeric[0]) {
    suggestions.push(`Show how ${numeric[0]} changes over ${temporal[0]} using a line chart`)
  }
  if (categorical[0]) {
    suggestions.push(`Show the count of rows by ${categorical[0]} using a bar chart`)
  }
  if (identifiers[0]) {
    suggestions.push(`Show ${identifiers[0]} in a table`)
  }

  return [...new Set(suggestions)].slice(0, 3)
}
