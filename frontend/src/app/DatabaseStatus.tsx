import { ApiError } from '../shared/api/client'
import { getHealth } from './health'
import { useAsync } from '../shared/hooks/useAsync'
import { ErrorMessage } from '../shared/components/ErrorMessage'
import { Loading } from '../shared/components/Loading'

export function DatabaseStatus() {
  const { error, loading, reload } = useAsync(getHealth)

  if (loading) return <Loading label="Checking the database…" />
  if (error) {
    const isDatabaseError = error instanceof ApiError && error.status === 503
    return (
      <ErrorMessage
        error={isDatabaseError ? 'Database connection failed.' : 'Cannot reach the server.'}
        onRetry={reload}
      />
    )
  }
  return (
    <p className="db-status" role="status">
      Database connected
    </p>
  )
}
