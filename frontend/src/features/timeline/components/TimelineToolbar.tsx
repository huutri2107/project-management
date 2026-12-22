import type { ReactNode, RefObject } from 'react'

import { Icon } from '../../../shared/components/Icon'
import { useSubmissionLock } from '../../submissions/components/SubmissionLock'
import { ZOOMS, type Zoom } from './layout'
import type { TimelineHandle } from './useTimelineScroll'

interface Props {
  zoom: Zoom
  onZoom: (zoom: Zoom) => void
  timeline: RefObject<TimelineHandle | null>
  today: string
  /** Bộ lọc dự án */
  filter: ReactNode
}

export function TimelineToolbar(props: Props) {
  const { zoom, onZoom, timeline, today, filter } = props
  const lock = useSubmissionLock()
  return (
    <header className="tl-toolbar">
      <h1>Timeline</h1>
      <label className="tl-lock" title="Prevent changes to submissions dated before today">
        <input type="checkbox" checked={lock.enabled} onChange={event => lock.setEnabled(event.target.checked)} />
        Lock old submissions
      </label>
      <div className="segmented" role="group" aria-label="View">
        {(Object.keys(ZOOMS) as Zoom[]).map((value) => (
          <button type="button" key={value} aria-pressed={zoom === value} onClick={() => onZoom(value)}>
            {ZOOMS[value].label}
          </button>
        ))}
      </div>

      <div className="tl-nav">
        <button
          type="button"
          className="ghost icon-button"
          aria-label="Scroll back"
          onClick={() => timeline.current?.page(-1)}
        >
          <Icon name="left" />
        </button>
        <button
          type="button"
          className="small"
          title="Shortcut: T"
          onClick={() => timeline.current?.goTo(today)}
        >
          Today
        </button>
        <button
          type="button"
          className="ghost icon-button"
          aria-label="Scroll forward"
          onClick={() => timeline.current?.page(1)}
        >
          <Icon name="right" />
        </button>
      </div>

      {filter}
    </header>
  )
}
