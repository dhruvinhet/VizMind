import { fireEvent, screen } from '@testing-library/react'
import { describe, expect, it, vi } from 'vitest'
import { renderApp } from '../../test/render'
import { QueryEditor } from './QueryEditor'

describe('QueryEditor', () => {
  it('normalizes and submits a user query', () => {
    const onSubmit = vi.fn()
    renderApp(<QueryEditor onSubmit={onSubmit} />)
    fireEvent.change(screen.getByLabelText('What do you want to understand?'), { target: { value: '  Compare revenue by region  ' } })
    fireEvent.click(screen.getByRole('button', { name: /generate insight/i }))
    expect(onSubmit).toHaveBeenCalledWith('Compare revenue by region')
  })

  it('disables submission while the workflow is pending', () => {
    renderApp(<QueryEditor onSubmit={vi.fn()} pending />)
    fireEvent.change(screen.getByLabelText('What do you want to understand?'), { target: { value: 'Show trend' } })
    expect(screen.getByRole('button', { name: /running workflow/i })).toBeDisabled()
  })
})
