import { useRef, useState } from 'react'

import { deleteDrawing, listDrawings, listProjects, type DrawingListItem } from '../api/projects'
import { ErrorMessage } from '../../../shared/components/ErrorMessage'
import { DrawingCode } from '../../../shared/components/DrawingCode'
import { highlighter } from '../../../shared/components/highlight'
import { Skeleton } from '../../../shared/components/Loading'
import { PageHeader } from '../../../shared/components/PageHeader'
import { Icon } from '../../../shared/components/Icon'
import { SearchInput } from '../../../shared/components/SearchInput'
import { useAsync } from '../../../shared/hooks/useAsync'
import { useHotkey } from '../../../shared/hooks/useHotkey'
import { plural } from '../../../shared/lib/text'
import { useProjectFilter } from '../components/projectFilterParams'
import { ProjectFilter } from '../components/ProjectFilter'
import { Welcome } from '../components/Welcome'
import { DrawingEditorDialog } from '../components/DrawingEditorDialog'

/** Mọi bản vẽ của các dự án, chỉ để tra cứu. */
export function DrawingsPage() {
  const { data, error, reload } = useAsync((signal) =>
    Promise.all([listProjects(signal), listDrawings(signal)]),
  )
  const [projects, drawings] = data ?? [[], []]
  const { filter, setFilter } = useProjectFilter(projects)
  const [search, setSearch] = useState('')
  const [editing, setEditing] = useState<DrawingListItem>()
  const [adding, setAdding] = useState(false)
  const [actionError, setActionError] = useState<Error>()
  const searchBox = useRef<HTMLInputElement>(null)
  useHotkey('/', () => searchBox.current?.focus())
  const terms = search.toLowerCase().split(/\s+/).filter(Boolean)
  const mark = highlighter(terms)
  const matches = drawings.filter((drawing) => {
    if (filter.length > 0 && !filter.includes(drawing.project_id)) return false
    const text = `${drawing.drawing_code} ${drawing.drawing_name ?? ''}`.toLowerCase()
    return terms.every((term) => text.includes(term))
  })

  async function removeDrawing(drawing: DrawingListItem) {
    if (!window.confirm(`Delete drawing ${drawing.drawing_code}? This cannot be undone.`)) return
    setActionError(undefined)
    try {
      await deleteDrawing(drawing.drawing_id)
      reload()
    } catch (caught) {
      setActionError(caught instanceof Error ? caught : new Error('Could not delete drawing.'))
    }
  }

  return (
    <div className="page-wide list-page">
      <PageHeader
        title="Drawings"
        description="Every drawing of every project, with its current index."
        actions={projects.length > 0 && (
          <button type="button" className="primary" onClick={() => setAdding(true)}>
            <Icon name="plus" /> Add drawing
          </button>
        )}
      />
      {error && <ErrorMessage error={error} onRetry={reload} />}
      {actionError && <ErrorMessage error={actionError} />}
      {!data && !error && <Skeleton label="Loading drawings…" rows={8} />}
      {data && projects.length === 0 && <Welcome />}

      {projects.length > 0 && (
        <>
          <div className="list-toolbar">
            <SearchInput
              ref={searchBox}
              value={search}
              label="Search drawings"
              placeholder="Search by drawing code or name…"
              onChange={setSearch}
            />
            <ProjectFilter
              projects={projects}
              selected={filter}
              onChange={setFilter}
              countOf={(project) => project.drawing_count}
            />
            <span role="status">
              {matches.length === drawings.length
                ? plural(drawings.length, 'drawing')
                : `${matches.length} of ${plural(drawings.length, 'drawing')}`}
            </span>
          </div>

          <div className="table-panel panel">
            <table className="table drawings-table">
              <thead>
                <tr>
                  <th>Drawing code</th>
                  <th>Drawing name</th>
                  <th>Project</th>
                  <th>Block</th>
                  <th>Current index</th>
                  <th>Last Versand Nr</th>
                  <th aria-label="Drawing actions"></th>
                </tr>
              </thead>
              <tbody>
                {matches.map((drawing) => (
                  <tr key={drawing.drawing_id}>
                    <td className="nowrap">
                      <DrawingCode code={drawing.drawing_code} mark={mark} />
                    </td>
                    <td>{mark(drawing.drawing_name ?? '')}</td>
                    <td className="nowrap">{drawing.project_id}</td>
                    <td className="nowrap">{drawing.section}</td>
                    <td>
                      {drawing.current_index === null ? (
                        <span className="muted">not sent</span>
                      ) : (
                        <span className="index">{drawing.current_index}</span>
                      )}
                    </td>
                    <td className="nowrap">
                      {drawing.last_versand_nr === null ? (
                        <span className="muted">—</span>
                      ) : (
                        `#${drawing.last_versand_nr}`
                      )}
                    </td>
                    <td className="drawing-actions">
                      <button
                        type="button"
                        className="ghost icon-button"
                        aria-label={`Rename drawing ${drawing.drawing_code}`}
                        title="Rename drawing"
                        onClick={() => setEditing(drawing)}
                      >
                        <Icon name="pencil" />
                      </button>
                      <button
                        type="button"
                        className="ghost icon-button danger"
                        aria-label={`Delete drawing ${drawing.drawing_code}`}
                        title="Delete drawing"
                        onClick={() => void removeDrawing(drawing)}
                      >
                        <Icon name="trash" />
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
            {matches.length === 0 && (
              <p className="table-empty">
                {drawings.length === 0
                  ? 'These projects have no drawings yet.'
                  : `No drawings match “${search}”.`}
              </p>
            )}
          </div>
        </>
      )}
      {(adding || editing) && (
        <DrawingEditorDialog
          projects={projects}
          drawing={editing}
          initialProjectId={filter.length === 1 ? filter[0] : undefined}
          onClose={() => {
            setAdding(false)
            setEditing(undefined)
          }}
          onSaved={() => {
            setAdding(false)
            setEditing(undefined)
            reload()
          }}
        />
      )}
    </div>
  )
}
