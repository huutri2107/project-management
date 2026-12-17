import { Link } from 'react-router'

import { EmptyState } from '../shared/components/EmptyState'

export function NotFoundPage() {
  return (
    <EmptyState icon="search" title="Page not found">
      <p>There is nothing at this address.</p>
      <div className="actions">
        <Link className="btn" to="/timeline">
          Back to the timeline
        </Link>
      </div>
    </EmptyState>
  )
}
