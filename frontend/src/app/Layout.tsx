import { useState } from 'react'
import { NavLink, Outlet } from 'react-router'

import { useSignedInUser } from './Accounts'
import { DatabaseStatus } from './DatabaseStatus'
import { SubmissionLockProvider } from '../features/submissions/components/SubmissionLock'
import { Icon } from '../shared/components/Icon'
import { ResizeHandle } from '../shared/components/ResizeHandle'

export function Layout() {
  const { username } = useSignedInUser()
  const [compact, setCompact] = useState(false)
  const toggleLabel = compact ? 'Expand sidebar' : 'Collapse sidebar'

  return (
    <div className="app">
      <header className={compact ? 'sidebar compact' : 'sidebar'}>
        <div className="sidebar-heading">
          <span className="sidebar-profile" title={username}>{username}</span>
          <button
            type="button"
            className="ghost icon-button"
            aria-label={toggleLabel}
            title={toggleLabel}
            aria-expanded={!compact}
            onClick={() => setCompact(!compact)}
          >
            <Icon name="sidebar" />
          </button>
        </div>
        <nav aria-label="Main">
          <NavLink to="/project-management" aria-label="Project Dashboard" title="Project Dashboard">
            <Icon name="dashboard" />
            <span>Project Dashboard</span>
          </NavLink>
          <NavLink to="/lan-gui" aria-label="Submissions" title="Submissions">
            <Icon name="send" />
            <span>Submissions</span>
          </NavLink>
          <NavLink to="/timeline" state={{ resetTimeline: true }} aria-label="Timeline" title="Timeline">
            <Icon name="timeline" />
            <span>Timeline</span>
          </NavLink>
          <NavLink to="/account" className="sidebar-account" aria-label="Account" title="Account">
            <Icon name="account" />
            <span>Account</span>
          </NavLink>
        </nav>
        <div className="sidebar-footer">
          <DatabaseStatus />
        </div>
        <ResizeHandle
          label="Resize sidebar"
          variable="--sidebar-width"
          edge="right"
          min={184}
          max={360}
        />
      </header>
      <main className="app-main">
        <SubmissionLockProvider>
          <Outlet />
        </SubmissionLockProvider>
      </main>
    </div>
  )
}
