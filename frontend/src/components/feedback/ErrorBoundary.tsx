import { Component, type ErrorInfo, type ReactNode } from 'react'
import { TriangleAlert } from 'lucide-react'
import { Button } from '../ui/Button'

interface Props {
  children: ReactNode
  title?: string
  resetKey?: string
  compact?: boolean
}

interface State {
  error: Error | null
}

export class ErrorBoundary extends Component<Props, State> {
  state: State = { error: null }

  static getDerivedStateFromError(error: Error): State {
    return { error }
  }

  componentDidCatch(error: Error, info: ErrorInfo) {
    console.error('VizMind UI boundary captured an error', error, info.componentStack)
  }

  componentDidUpdate(previous: Props) {
    if (this.state.error && previous.resetKey !== this.props.resetKey) this.setState({ error: null })
  }

  render() {
    if (!this.state.error) return this.props.children
    return (
      <section className={`rounded-2xl border border-rose-200 bg-rose-50 text-rose-950 ${this.props.compact ? 'p-4' : 'mx-auto max-w-2xl p-6'}`} role="alert">
        <TriangleAlert aria-hidden="true" className="h-6 w-6" />
        <h2 className="mt-3 text-lg font-bold">{this.props.title ?? 'This part of VizMind could not load'}</h2>
        <p className="mt-2 text-sm text-rose-800">Your dataset and completed workflow history are still safe in this browser. Retry this view or return to the workspace.</p>
        <details className="mt-3 text-xs">
          <summary className="cursor-pointer font-semibold">Technical details</summary>
          <pre className="mt-2 overflow-auto whitespace-pre-wrap rounded-lg bg-white/70 p-3">{this.state.error.message}</pre>
        </details>
        <Button className="mt-4" onClick={() => this.setState({ error: null })}>Try this view again</Button>
      </section>
    )
  }
}
