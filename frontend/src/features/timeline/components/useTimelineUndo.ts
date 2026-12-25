import { useCallback, useEffect, useLayoutEffect, useRef } from 'react'
import { useSubmissionLock, type DatedSubmission } from '../../submissions/components/SubmissionLock'
import { apiFetch } from '../../../shared/api/client'
import type { SubmissionAction } from '../../submissions/components/SubmissionAction'

type Undo = () => void | Promise<void>

/** Undo one gesture per keypress, including rapid presses while a save is pending. */
export function useTimelineUndo(reload: () => void, onError: (message?: string) => void) {
  const history = useRef<Undo[]>([])
  // An undo may run long after the action, under a different lock setting or on a new day.
  const { isLocked } = useSubmissionLock()
  const currentLock = useRef(isLocked)
  useLayoutEffect(() => { currentLock.current = isLocked }, [isLocked])
  const checkLock = useCallback((submission: DatedSubmission | DatedSubmission[] | void) => {
    if (submission && (Array.isArray(submission) ? submission.some(currentLock.current) : currentLock.current(submission))) {
      throw new Error('Uncheck “Lock old submissions” to undo this change.')
    }
  }, [])
  const requested = useRef(0)
  const saving = useRef(false)
  const undoing = useRef(false)
  const remember = useCallback((undo: Undo, submission?: DatedSubmission | DatedSubmission[]) => {
    if (undoing.current) requested.current = 1
    history.current.push(submission ? () => { checkLock(submission); return undo() } : undo)
    if (history.current.length > 50) history.current.shift()
  }, [checkLock])

  const perform: SubmissionAction = useCallback(async <T extends DatedSubmission | DatedSubmission[] | void>(
    save: (headers?: HeadersInit) => Promise<T>, restoreLayout?: () => void,
  ) => {
    if (saving.current || undoing.current) throw new Error('Please wait for the current change to finish.')
    const token = crypto.randomUUID()
    const request = save({ 'X-Timeline-Action': token })
    const reverse = async () => {
      const saved = await request
      if (!history.current.includes(reverse)) return
      checkLock(saved)
      await apiFetch<void>('/timeline/undo/' + token, { method: 'POST' })
      restoreLayout?.()
      reload()
    }
    saving.current = true
    remember(reverse)
    try {
      return await request
    } catch (error) {
      history.current = history.current.filter(step => step !== reverse)
      throw error
    } finally {
      saving.current = false
    }
  }, [reload, remember, checkLock])

  useEffect(() => {
    async function undo() {
      undoing.current = true
      try {
        onError(undefined)
        while (requested.current > 0 && history.current.length) {
          const entry = history.current.at(-1)!
          await entry()
          const index = history.current.lastIndexOf(entry)
          if (index >= 0) history.current.splice(index, 1)
          requested.current = Math.max(0, requested.current - 1)
        }
      } catch (error) {
        onError(error instanceof Error ? error.message : 'Could not undo the last action.')
      } finally {
        requested.current = 0
        undoing.current = false
      }
    }

    function onKeyDown(event: KeyboardEvent) {
      if (event.defaultPrevented || event.isComposing || event.repeat || event.altKey || event.shiftKey ||
          !(event.ctrlKey || event.metaKey) || event.key.toLowerCase() !== 'z') return
      if (event.target instanceof HTMLElement &&
          (event.target.isContentEditable || event.target.closest('input:not([type="checkbox"]), textarea, select, [role="textbox"]'))) return
      if (document.querySelector('dialog[open], [role="dialog"], .tl-context-menu, .tl-card[data-drag], .tl-marquee')) return
      if (!history.current.length) return
      event.preventDefault()
      if (requested.current < history.current.length) requested.current++
      if (!undoing.current) void undo()
    }

    window.addEventListener('keydown', onKeyDown)
    return () => {
      window.removeEventListener('keydown', onKeyDown)
      history.current = []
      requested.current = 0
    }
  }, [onError])

  return { remember, perform }
}
