import { AppRoutes } from './routes/AppRoutes'
import { ErrorBoundary } from './components/feedback/ErrorBoundary'

export default function App() {
  return <ErrorBoundary title="VizMind Studio encountered an unexpected error"><AppRoutes /></ErrorBoundary>
}
