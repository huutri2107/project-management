import type { ProjectDrawing } from '../../projects'
import type { DrawingTeams } from './useDrawingTeams'

interface Props {
  drawing: ProjectDrawing
  assignments: DrawingTeams
  order: number[]
  disabled?: boolean
}

export function DrawingTeamSelect({ drawing, assignments, order, disabled }: Props) {
  const id = drawing.drawing_id
  return (
    <select
      className="drawing-team"
      aria-label={`Team for ${drawing.drawing_code}`}
      title="Choose a team, then Shift+click to fill a range or Ctrl+click to copy to one drawing"
      value={assignments.data[id] ?? ''}
      disabled={disabled}
      required
      onMouseDown={event => {
        if (event.button !== 0) return
        // A native select opens on mouse down, before the click event.
        if ((event.shiftKey || event.ctrlKey || event.metaKey) &&
            assignments.copyTeam(id, order, event.shiftKey)) {
          event.preventDefault()
          event.currentTarget.focus({ preventScroll: true })
        } else {
          assignments.startAt(id)
        }
      }}
      onKeyDown={event => {
        if (event.shiftKey && event.key === 'Enter' && assignments.copyTeam(id, order, true)) {
          event.preventDefault()
          event.stopPropagation()
        }
      }}
      onChange={event => assignments.choose(Number(event.target.value), id)}
    >
      <option value="">Choose team</option>
      {assignments.options.map(team => (
        <option key={team.team_id} value={team.team_id}>{team.team_name}</option>
      ))}
    </select>
  )
}
