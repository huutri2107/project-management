import { Icon } from './Icon'

export function ErrorMessage({ error, onRetry }: { error: Error | string; onRetry?: () => void }) {
  return (
    <div className="callout danger" role="alert">
      <Icon name="alert" />
      <span>{typeof error === 'string' ? error : error.message}</span>
      {onRetry && (
        <button type="button" className="small" onClick={onRetry}>
          Retry
        </button>
      )}
    </div>
  )
}
