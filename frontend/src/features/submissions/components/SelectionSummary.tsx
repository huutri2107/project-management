import type { ProjectDrawing } from '../../projects'
import { DrawingCode } from '../../../shared/components/DrawingCode'
import { Icon } from '../../../shared/components/Icon'
import { plural } from '../../../shared/lib/text'
import { IndexChange } from './IndexChange'
import type { NextIndexMap } from './useNextIndex'
import type { DrawingTeams } from './useDrawingTeams'

interface Props {
  assignments: DrawingTeams
  drawings: ProjectDrawing[]
  selected: Set<number>
  revised: Set<number>
  nextIndex: NextIndexMap
  disabled: boolean
  onChange: (selected: Set<number>) => void
}

/** Những gì sắp được gửi, để soát lại trước khi lưu (lưu rồi chưa sửa được). */
export function SelectionSummary(props: Props) {
  const { drawings, selected, revised, nextIndex, disabled, onChange } = props
  if (selected.size === 0) return null
  const chosen = drawings.filter((drawing) => selected.has(drawing.drawing_id))
  const firstTime = chosen.filter((drawing) => drawing.current_index === null).length
  const { multiple, missing, options, data } = props.assignments
  const teamName = (id: number) => options.find(team => team.team_id === id)?.team_name

  function remove(id: number) {
    const next = new Set(selected)
    next.delete(id)
    onChange(next)
  }

  return (
    <section className="selection" aria-label="Selected drawings">
      <header>
        <h3>Sending {plural(chosen.length, 'drawing')}</h3>
        <button
          type="button"
          className="ghost small"
          disabled={disabled}
          onClick={() => onChange(new Set())}
        >
          Clear all
        </button>
      </header>
      <p className="selection-counts">
        <b>{revised.size} index increases</b> · {firstTime} first time ·{' '}
        {chosen.length - revised.size - firstTime} unchanged
      </p>
      {multiple && (
        <p className="selection-counts" role="status">{missing ? `${missing} unassigned` : 'All assigned'}</p>
      )}
      <ul>
        {chosen.map((drawing) => (
          <li key={drawing.drawing_id} title={drawing.drawing_name ?? undefined}>
            <DrawingCode code={drawing.drawing_code} />
            {multiple && (
              <span
                className={data[drawing.drawing_id] ? 'selection-team' : 'selection-team unassigned'}
                title={teamName(data[drawing.drawing_id] ?? 0)}
              >
                {teamName(data[drawing.drawing_id] ?? 0) ?? ''}
              </span>
            )}
            <span className="index-preview">
              <IndexChange
                drawing={drawing}
                selected
                revised={revised.has(drawing.drawing_id)}
                nextIndex={nextIndex}
              />
            </span>
            <button
              type="button"
              className="ghost icon-button"
              aria-label={`Remove ${drawing.drawing_code}`}
              disabled={disabled}
              onClick={() => remove(drawing.drawing_id)}
            >
              <Icon name="close" />
            </button>
          </li>
        ))}
      </ul>
    </section>
  )
}
