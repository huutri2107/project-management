import { NavLink, Outlet } from 'react-router'

import { DatabaseStatus } from './DatabaseStatus'
import logo from './maczt-logo.png'
import { Icon } from '../shared/components/Icon'
import { ResizeHandle } from '../shared/components/ResizeHandle'

export function Layout() {
  return (
    <div className="app">
      <header className="sidebar">
        <div className="brand">
          <img src={logo} alt="MACZT" width="724" height="153" />
          Project Management
        </div>
        <nav aria-label="Main">
          <NavLink to="/lan-gui">
            <Icon name="send" />
            Submissions
          </NavLink>
          <NavLink to="/du-an">
            <Icon name="folder" />
            Project Dashboard
          </NavLink>
          <NavLink to="/ban-ve">
            <Icon name="drawing" />
            Drawings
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
