import { createBrowserRouter, Navigate, useLocation } from 'react-router'

import { ImportPage } from '../features/import'
import { ProjectsPage } from '../features/projects'
import { SheetPage } from '../features/sheet'
import { SubmissionsPage } from '../features/submissions'
import { TimelinePage } from '../features/timeline'
import { Layout } from './Layout'
import { AccountGate, AccountPage } from './Accounts'
import { NotFoundPage } from './NotFoundPage'

function LegacyProjectRedirect() {
  const { pathname, search, hash } = useLocation()
  const target = pathname.replace(/^\/du-an/i, '/project-management')
  return <Navigate to={{ pathname: target, search, hash }} replace />
}

export const router = createBrowserRouter([
  {
    element: <AccountGate><Layout /></AccountGate>,
    children: [
      { path: '/login', element: <Navigate to="/project-management" replace /> },
      { path: '/account', element: <AccountPage /> },
      { path: '/', element: <Navigate to="/project-management" replace /> },
      { path: '/du-an/*', element: <LegacyProjectRedirect /> },
      { path: '/timeline', element: <TimelinePage /> },
      { path: '/lan-gui', element: <SubmissionsPage /> },
      { path: '/project-management', element: <ProjectsPage /> },
      { path: '/project-management/:projectId/bang', element: <SheetPage /> },
      { path: '/ban-ve', element: <Navigate to="/project-management" replace /> },
      { path: '/project-management/nap-file', element: <ImportPage /> },
      { path: '*', element: <NotFoundPage /> },
    ],
  },
])
