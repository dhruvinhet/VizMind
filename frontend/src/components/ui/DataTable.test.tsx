import { fireEvent, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { renderApp } from '../../test/render'
import { DataTable } from './DataTable'

describe('DataTable', () => {
  it('has an accessible caption and paginates bounded rows and columns', () => {
    renderApp(<DataTable caption="Sales preview" columnLimit={2} columns={['A', 'B', 'C']} limit={1} rows={[[1, 2, 3], [4, 5, 6]]} />)
    expect(screen.getByRole('table', { name: /Sales preview/i })).toBeInTheDocument()
    expect(screen.getByRole('columnheader', { name: 'A' })).toHaveAttribute('scope', 'col')
    fireEvent.click(screen.getByRole('button', { name: 'Next rows' }))
    expect(screen.getByText('4')).toBeInTheDocument()
    fireEvent.click(screen.getByRole('button', { name: 'Next columns' }))
    expect(screen.getByRole('columnheader', { name: 'C' })).toBeInTheDocument()
  })
})
