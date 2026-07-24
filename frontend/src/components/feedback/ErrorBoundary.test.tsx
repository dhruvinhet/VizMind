import { fireEvent, screen } from '@testing-library/react'
import { useState } from 'react'
import { describe, expect, it, vi } from 'vitest'
import { renderApp } from '../../test/render'
import { ErrorBoundary } from './ErrorBoundary'

function Fragile({ fail }: { fail: boolean }) {
  if (fail) throw new Error('renderer exploded')
  return <p>Recovered content</p>
}

function Harness() {
  const [fail, setFail] = useState(true)
  return <><button onClick={() => setFail(false)}>Repair</button><ErrorBoundary resetKey={String(fail)}><Fragile fail={fail} /></ErrorBoundary></>
}

describe('ErrorBoundary', () => {
  it('contains component failures and resets when the resource changes', () => {
    vi.spyOn(console, 'error').mockImplementation(() => undefined)
    const suppressExpectedBrowserError = (event: ErrorEvent) => event.preventDefault()
    window.addEventListener('error', suppressExpectedBrowserError)
    try {
      renderApp(<Harness />)
      expect(screen.getByRole('alert')).toHaveTextContent(/could not load/i)
      fireEvent.click(screen.getByRole('button', { name: 'Repair' }))
      expect(screen.getByText('Recovered content')).toBeInTheDocument()
    } finally {
      window.removeEventListener('error', suppressExpectedBrowserError)
    }
  })
})
