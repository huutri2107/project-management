import { createBrowserRouter } from 'react-router'

import { ImportPage } from '../features/import'
import { DrawingsPage, ProjectsPage } from '../features/projects'
import { SheetPage } from '../features/sheet'
import { SubmissionsPage } from '../features/submissions'
import { TimelinePage } from '../features/timeline'
import { Layout } from './Layout'
import { NotFoundPage } from './NotFoundPage'

export const router = createBrowserRouter([
  {
    element: <Layout />,
    children: [
      { path: '/', element: <TimelinePage /> },
      { path: '/lan-gui', element: <SubmissionsPage /> },
      { path: '/du-an', element: <ProjectsPage /> },
      { path: '/du-an/:projectId/bang', element: <SheetPage /> },
      { path: '/ban-ve', element: <DrawingsPage /> },
      { path: '/du-an/nap-file', element: <ImportPage /> },
      { path: '*', element: <NotFoundPage /> },
    ],
  },
])
