import { useEffect, useRef, type ReactNode } from 'react'

import type { ProjectDrawing } from '../../projects'
import { DrawingCode } from '../../../shared/components/DrawingCode'
import { Icon } from '../../../shared/components/Icon'
import { plural } from '../../../shared/lib/text'
import { canRevise, IndexChange } from './IndexChange'
import type { NextIndexMap } from './useNextIndex'
import type { DrawingTeams } from './useDrawingTeams'
import { DrawingTeamSelect } from './DrawingTeamSelect'

interface Props {
  assignments: DrawingTeams
  teamRows: number[]
  section: string
  drawings: ProjectDrawing[]
  selected: Set<number>
  revised: Set<number>
  nextIndex: NextIndexMap
  mark: (text: string) => ReactNode
  /** Bản vẽ sẽ được chọn khi nhấn Enter ở ô tìm */
  target?: number
  open: boolean
  onToggleOpen: () => void
  onToggle: (drawing: ProjectDrawing, range: boolean) => void
  onSelectAll: (drawings: ProjectDrawing[], checked: boolean) => void
  onRevise: (ids: number[], revised: boolean, range?: boolean) => void
}

/** Một nhóm bản vẽ: chọn cả nhóm, thu gọn, và từng dòng bản vẽ. */
export function DrawingGroup(props: Props) {
  const { section, drawings, selected, nextIndex, mark, open } = props
  const chosen = drawings.filter((drawing) => selected.has(drawing.drawing_id)).length
  const checkbox = useRef<HTMLInputElement>(null)
  useEffect(() => {
    checkbox.current!.indeterminate = chosen > 0 && chosen < drawings.length
  }, [chosen, drawings.length])

  return (
    <section className={props.assignments.multiple ? 'picker-group with-teams' : 'picker-group'}>
      <header>
        <input
          ref={checkbox}
          type="checkbox"
          aria-label={`Select all in ${section}`}
          title={`Select all in ${section}`}
          checked={chosen === drawings.length}
          onChange={(event) => props.onSelectAll(drawings, event.target.checked)}
        />
        <button
          type="button"
          className={open ? 'picker-section open' : 'picker-section'}
          aria-expanded={open}
          onClick={props.onToggleOpen}
        >
          <Icon name="down" />
          <strong>{section}</strong>
          <span>
            {chosen > 0 ? `${chosen} of ${drawings.length} selected` : plural(drawings.length, 'drawing')}
          </span>
          {props.assignments.multiple && <span className="team-column">Team</span>}
          <span className="picker-column">Increase · Index</span>
        </button>
      </header>
      {open && (
        <ul>
          {drawings.map((drawing) => {
            const id = drawing.drawing_id
            const checked = selected.has(id)
            const revised = props.revised.has(id)
            return (
              <li key={id}>
                <div
                  className={`drawing-row${checked ? ' checked' : ''}${props.target === id ? ' target' : ''}`}
                >
                  <input
                    id={`drawing-${id}`}
                    type="checkbox"
                    data-row
                    aria-label={`Select ${drawing.drawing_code}`}
                    checked={checked}
                    onChange={(event) =>
                      props.onToggle(drawing, (event.nativeEvent as MouseEvent).shiftKey)
                    }
                  />
                  <label className="drawing-main" htmlFor={`drawing-${id}`}>
                    <DrawingCode code={drawing.drawing_code} mark={mark} />
                    <span className="drawing-name">{mark(drawing.drawing_name ?? '')}</span>
                  </label>
                  {checked && props.assignments.multiple && (
                    <DrawingTeamSelect drawing={drawing} assignments={props.assignments} order={props.teamRows} />
                  )}
                  <span className="index-preview">
                    {checked && drawing.current_index !== null && (
                      <label className="revise-option" title="Increase this drawing's index">
                        <input
                          type="checkbox"
                          className="revise"
                          checked={revised}
                          aria-label={`Increase index for ${drawing.drawing_code}`}
                          disabled={!canRevise(drawing)}
                          title={
                            canRevise(drawing)
                              ? 'Increase this drawing to the next index'
                              : 'A first-time drawing already starts at index 0'
                          }
                          onChange={(event) =>
                            props.onRevise(
                              [id],
                              event.target.checked,
                              (event.nativeEvent as MouseEvent).shiftKey,
                            )
                          }
                        />
                        <span className="sr-only">Increase index</span>
                      </label>
                    )}
                    <IndexChange
                      drawing={drawing}
                      selected={checked}
                      revised={revised}
                      nextIndex={nextIndex}
                    />
                  </span>
                </div>
              </li>
            )
          })}
        </ul>
      )}
    </section>
  )
}
