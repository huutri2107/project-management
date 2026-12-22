import { useContext, useRef, useState } from 'react'
import { SubmissionActionContext } from './SubmissionAction'

import { ApiError } from '../../../shared/api/client'
import { getProject, type ProjectDetail } from '../../projects'
import { createSubmission, type NewSubmission, type SubmissionDetail } from '../api/submissions'

interface Options {
  onCreated: (submission: SubmissionDetail) => void
  /** Lỗi mà không chắc máy chủ đã ghi hay chưa: nên tải lại timeline */
  onUncertain: () => void
}

/**
 * Lưu lần gửi mà không tạo trùng: chặn bấm đúp, và khi lần trước
 * không rõ kết quả thì hỏi lại máy chủ trước khi gửi lần nữa.
 */
export function useSaveSubmission({ onCreated, onUncertain }: Options) {
  const perform = useContext(SubmissionActionContext)
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState<Error>()
  const inFlight = useRef(false)
  /** Dự án có lần lưu không rõ kết quả */
  const unsure = useRef<string>(undefined)

  async function save(project: ProjectDetail, data: NewSubmission) {
    if (inFlight.current) return
    inFlight.current = true
    setSaving(true)
    setError(undefined)
    const { project_id } = project
    try {
      if (unsure.current === project_id) {
        const before = project.last_submission?.versand_nr ?? 0
        const latest = (await getProject(project_id)).last_submission?.versand_nr ?? 0
        if (latest > before) {
          onUncertain()
          throw new ApiError(
            `The project now has submission #${latest}, which may be the one you just saved. Close this form and check the timeline.`,
            409,
          )
        }
      }
      onCreated(await perform(headers => createSubmission(project_id, data, headers)))
    } catch (caught) {
      let failure = caught as Error
      // Mất kết nối hoặc lỗi máy chủ (trừ 503: chưa vào được database): có thể đã lưu rồi
      const status = failure instanceof ApiError ? failure.status : 0
      if (status === 0 || (status >= 500 && status !== 503)) {
        unsure.current = project_id
        failure = new Error(
          `${failure.message}\nThe submission may or may not have been saved. Close this form and check the timeline before saving again.`,
        )
        onUncertain()
      }
      setError(failure)
      setSaving(false)
      inFlight.current = false
    }
  }

  return { save, saving, error, clearError: () => setError(undefined) }
}
