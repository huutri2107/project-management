import { useEffect, useRef, type ReactNode } from 'react'

import type { ProjectDrawing } from '../../projects'
import { DrawingCode } from '../../../shared/components/DrawingCode'
import { Icon } from '../../../shared/components/Icon'
import { plural } from '../../../shared/lib/text'
import { canRevise, IndexChange } from './IndexChange'
import type { NextIndexMap } from './useNextIndex'

interface Props {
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
  onRevise: (ids: number[], revised: boolean) => void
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
    <section className="picker-group">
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
          <span className="picker-column">Revised · Index</span>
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
                <label
                  className={`drawing-row${checked ? ' checked' : ''}${props.target === id ? ' target' : ''}`}
                >
                  <input
                    type="checkbox"
                    data-row
                    checked={checked}
                    onChange={(event) =>
                      props.onToggle(drawing, (event.nativeEvent as MouseEvent).shiftKey)
                    }
                  />
                  <DrawingCode code={drawing.drawing_code} mark={mark} />
                  <span className="drawing-name">{mark(drawing.drawing_name ?? '')}</span>
                  <span className="index-preview">
                    {checked && drawing.current_index !== null && (
                      <button
                        type="button"
                        className="revise small"
                        aria-pressed={revised}
                        aria-label={`Revised: ${drawing.drawing_code}`}
                        disabled={!canRevise(drawing, nextIndex)}
                        title={
                          canRevise(drawing, nextIndex)
                            ? 'The drawing was changed: send the next index'
                            : 'No index left after z'
                        }
                        onClick={() => props.onRevise([id], !revised)}
                      >
                        {revised && <Icon name="check" />}
                        Revised
                      </button>
                    )}
                    <IndexChange
                      drawing={drawing}
                      selected={checked}
                      revised={revised}
                      nextIndex={nextIndex}
                    />
                  </span>
                </label>
              </li>
            )
          })}
        </ul>
      )}
    </section>
  )
}
