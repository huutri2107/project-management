import { useState, type FormEvent } from 'react'

import {
  createDrawing,
  updateDrawing,
  type DrawingFields,
  type DrawingListItem,
  type Project,
} from '../api/projects'
import { Drawer } from '../../../shared/components/Drawer'
import { ErrorMessage } from '../../../shared/components/ErrorMessage'

interface Props {
  projects: Project[]
  drawing?: DrawingListItem
  initialProjectId?: string
  onClose: () => void
  onSaved: () => void
}

export function DrawingEditorDialog({ projects, drawing, initialProjectId, onClose, onSaved }: Props) {
  const [projectId, setProjectId] = useState(drawing?.project_id ?? initialProjectId ?? '')
  const [code, setCode] = useState(drawing?.drawing_code ?? '')
  const [name, setName] = useState(drawing?.drawing_name ?? '')
  const [section, setSection] = useState(drawing?.section ?? '')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<Error>()

  async function save(event: FormEvent) {
    event.preventDefault()
    if (busy) return
    setBusy(true)
    setError(undefined)
    const fields: DrawingFields = {
      drawing_code: code.trim(),
      drawing_name: name.trim() || null,
      section: section.trim() || null,
    }
    try {
      if (drawing) await updateDrawing(drawing.drawing_id, fields)
      else await createDrawing(projectId, fields)
      onSaved()
    } catch (caught) {
      setError(caught instanceof Error ? caught : new Error('Could not save drawing.'))
      setBusy(false)
    }
  }

  return (
    <Drawer
      title={drawing ? 'Rename drawing' : 'Add drawing'}
      subtitle={drawing ? drawing.project_id : 'Add a drawing to a project'}
      onClose={onClose}
      closeOnBackdrop={!busy}
      footer={
        <div className="actions">
          <button type="button" disabled={busy} onClick={onClose}>Cancel</button>
          <button type="submit" form="drawing-editor-form" className="primary" disabled={busy || !code.trim() || (!drawing && !projectId)}>
            {busy ? <span className="spinner" /> : null}
            {drawing ? 'Save changes' : 'Add drawing'}
          </button>
        </div>
      }
    >
      <form id="drawing-editor-form" className="drawing-editor-form" onSubmit={save}>
        {!drawing && (
          <label className="field">
            <span>Project</span>
            <select value={projectId} onChange={(event) => setProjectId(event.target.value)} required>
              <option value="" disabled>Select a project</option>
              {projects.map((project) => (
                <option key={project.project_id} value={project.project_id}>{project.project_id}</option>
              ))}
            </select>
          </label>
        )}
        <label className="field">
          <span>Drawing code</span>
          <input autoFocus value={code} onChange={(event) => setCode(event.target.value)} required maxLength={200} />
        </label>
        <label className="field">
          <span>Drawing name</span>
          <input value={name} onChange={(event) => setName(event.target.value)} maxLength={500} />
        </label>
        <label className="field">
          <span>Block</span>
          <input value={section} onChange={(event) => setSection(event.target.value)} maxLength={200} />
        </label>
        {error && <ErrorMessage error={error} />}
      </form>
    </Drawer>
  )
}
