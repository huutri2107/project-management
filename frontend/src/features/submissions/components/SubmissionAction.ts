import { createContext } from 'react'
import type { DatedSubmission } from './SubmissionLock'

export type SubmissionAction = <T extends DatedSubmission | DatedSubmission[] | void>(
  save: (headers?: HeadersInit) => Promise<T>, restoreLayout?: () => void,
) => Promise<T>

// Only the Timeline supplies an undoable action. Other screens save normally.
export const SubmissionActionContext = createContext<SubmissionAction>(save => save())
