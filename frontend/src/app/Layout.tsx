import { NavLink, Outlet } from 'react-router'

import { DatabaseStatus } from './DatabaseStatus'
import { Icon } from '../shared/components/Icon'
import { ResizeHandle } from '../shared/components/ResizeHandle'

export function Layout() {
  return (
    <div className="app">
      <header className="sidebar">
        <nav aria-label="Main">
          <NavLink to="/du-an">
            <Icon name="folder" />
            Project Dashboard
          </NavLink>
          <NavLink to="/lan-gui">
            <Icon name="send" />
            Submissions
          </NavLink>
          <NavLink to="/" end>
            <Icon name="timeline" />
            Timeline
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
        <Outlet />
      </main>
    </div>
  )
}
