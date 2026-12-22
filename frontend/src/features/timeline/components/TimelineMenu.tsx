import { useLayoutEffect, useRef, type MouseEvent } from 'react'
import { createPortal } from 'react-dom'

import { Icon } from '../../../shared/components/Icon'
import { useSubmissionLock } from '../../submissions/components/SubmissionLock'
import type { Submission } from '../../submissions'
import type { TimelineVisibility } from './useTimelineVisibility'

export type OpenTimelineMenu = (event: MouseEvent, submission?: Submission) => void

export interface MenuTarget {
  x: number
  y: number
  submission?: Submission
  onNew?: () => void
}

interface Props {
  target: MenuTarget
  visibility: TimelineVisibility
  onClose: () => void
  onDuplicate: (id: number) => Promise<void>
  onDelete: (id: number) => Promise<void>
}

export function TimelineMenu({ target, visibility, onClose, onDuplicate, onDelete }: Props) {
  const menu = useRef<HTMLDivElement>(null)
  const { x, y, submission } = target
  const { isLocked } = useSubmissionLock()
  const canHide = submission && visibility.canHide(submission.submission_id)
  const canMarkDone = submission && visibility.canMarkDone(submission)
  const canUnhide = visibility.hidden.size > 0 && !canMarkDone

  useLayoutEffect(() => {
    const el = menu.current!
    el.style.left = `${Math.max(4, Math.min(x, window.innerWidth - el.offsetWidth - 4))}px`
    el.style.top = `${Math.max(4, Math.min(y, window.innerHeight - el.offsetHeight - 4))}px`
    el.querySelector('button')?.focus({ preventScroll: true })
  }, [x, y])

  function action(run: () => void) {
    return () => {
      onClose()
      run()
    }
  }

  return createPortal(
    <>
      <button
        type="button"
        className="tl-context-dismiss"
        aria-label="Close submission menu"
        tabIndex={-1}
        onClick={onClose}
        onContextMenu={(event) => {
          event.preventDefault()
          onClose()
        }}
      />
      <div
        ref={menu}
        className="tl-context-menu"
        role="menu"
        aria-label="Timeline actions"
        onContextMenu={(event) => event.preventDefault()}
        onKeyDown={(event) => {
          if (event.key === 'Escape' || event.key === 'Tab') onClose()
          if (event.key === 'ArrowDown' || event.key === 'ArrowUp') {
            event.preventDefault()
            const items = [...event.currentTarget.querySelectorAll('button:enabled')]
            const index = items.indexOf(event.target as Element)
            const step = event.key === 'ArrowDown' ? 1 : -1
            const next = items[(index + step + items.length) % items.length]
            if (next instanceof HTMLButtonElement) next.focus()
          }
        }}
      >
        {target.onNew && (
          <button type="button" role="menuitem" onClick={action(target.onNew)}>
            <Icon name="plus" />
            New
          </button>
        )}
        {canMarkDone && (
          <button type="button" role="menuitem" onClick={action(() => visibility.markDone(submission))}>
            <Icon name="check" />
            Done
          </button>
        )}
        {submission && (
          <button
            type="button"
            role="menuitem"
            onClick={action(() => onDuplicate(submission.submission_id))}
          >
            <Icon name="copy" />
            Duplicate
          </button>
        )}
        {submission && canHide && (
          <button
            type="button"
            role="menuitem"
            onClick={action(() => visibility.hide(submission.submission_id))}
          >
            <Icon name="eyeOff" />
            Hide
          </button>
        )}
        {canHide && (
          <button
            type="button"
            role="menuitem"
            title="Hide only submissions before today on Timeline"
            onClick={action(visibility.hideAll)}
          >
            <Icon name="timeline" />
            Hide all
          </button>
        )}
        {(canHide || canUnhide) && (
          <button
            type="button"
            role="menuitem"
            disabled={!canUnhide}
            title="Show all hidden submissions"
            onClick={action(visibility.unhide)}
          >
            <Icon name="eye" />
            Unhide
          </button>
        )}
        {submission && !isLocked(submission) && (
          <button
            type="button"
            role="menuitem"
            className="danger"
            onClick={action(() => {
              if (window.confirm(`Delete submission #${submission.versand_nr}? Later submissions will be renumbered.`)) {
                void onDelete(submission.submission_id)
              }
            })}
          >
            <Icon name="trash" />
            Delete
          </button>
        )}
      </div>
    </>,
    document.body,
  )
}
