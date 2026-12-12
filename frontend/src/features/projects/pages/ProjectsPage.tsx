import { Link } from 'react-router'

import { listProjects } from '../api/projects'
import { ErrorMessage } from '../../../shared/components/ErrorMessage'
import { Icon } from '../../../shared/components/Icon'
import { Skeleton } from '../../../shared/components/Loading'
import { PageHeader } from '../../../shared/components/PageHeader'
import { useAsync } from '../../../shared/hooks/useAsync'
import { ProjectList } from '../components/ProjectList'
import { Welcome } from '../components/Welcome'

/** Danh sách dự án đã nạp; thêm dự án mới từ đây. */
export function ProjectsPage() {
  const { data, error, reload } = useAsync(listProjects)

  return (
    <>
      <PageHeader
        title="Projects"
        description="Each project is created from one Planliste file."
        // Khi chưa có dự án, nút nằm trong khung chào mừng
        actions={
          data &&
          data.length > 0 && (
            <Link className="btn primary" to="/du-an/nap-file">
              <Icon name="plus" />
              Add project
            </Link>
          )
        }
      />
      {error && <ErrorMessage error={error} onRetry={reload} />}
      {!data && !error && <Skeleton label="Loading projects…" rows={4} />}
      {data?.length === 0 && <Welcome />}
      {data && data.length > 0 && <ProjectList projects={data} onDeleted={reload} />}
    </>
  )
}
