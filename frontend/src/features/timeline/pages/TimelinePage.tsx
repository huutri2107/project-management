import { useEffect, useMemo, useRef, useState } from 'react'
import { Link } from 'react-router'

import { useHotkey } from '../../../shared/hooks/useHotkey'
import { fromDay, toDay } from '../../../shared/lib/dates'
import { useSubmissionLock } from '../../submissions/components/SubmissionLock'
import { EmptyState } from '../../../shared/components/EmptyState'
import { ErrorMessage } from '../../../shared/components/ErrorMessage'
import { Icon } from '../../../shared/components/Icon'
import { Loading } from '../../../shared/components/Loading'
import { ProjectFilter } from '../../projects'
import { useSubmissionWorkspace } from '../../submissions'
import { SubmissionActionContext } from '../../submissions/components/SubmissionAction'
import { useTimelineUndo } from '../components/useTimelineUndo'
import {
  EMPTY_SUBMISSION_FILTERS,
  filterSubmissions,
  SubmissionFilters,
  type SubmissionFilterValues,
} from '../../submissions/components/SubmissionFilters'
import {
  updateSubmissionDate,
  shiftSubmissions,
  updateSubmissionDuration,
  duplicateSubmission,
  deleteSubmission,
  markSubmissionDone,
  type Submission,
  type DurationAnchor,
} from '../../submissions/api/submissions'
import { Timeline } from '../components/Timeline'
import { TimelineTeamNames } from '../components/TeamLabel'
import { TimelineToolbar } from '../components/TimelineToolbar'
import type { TimelineHandle } from '../components/useTimelineScroll'
import { useTimelineVisibility } from '../components/useTimelineVisibility'
import { useZoomParam } from '../components/useZoomParam'

/** Ngăn kéo chi tiết che bên phải, nên đưa mốc đang mở về phía trái */
const BESIDE_DRAWER = 0.25

/** Trang chủ: timeline chung cho mọi dự án. Trục ngày luôn hiện, ở mọi trạng thái. */
export function TimelinePage() {
  const { zoom, setZoom } = useZoomParam()
  const workspace = useSubmissionWorkspace()
  const teamNames = useMemo(
    () => new Map(workspace.teams?.map(team => [team.team_id, team.team_name])),
    [workspace.teams],
  )
  const { loaded, error, reload, projects, submissions, filter, selectedId, created } =
    workspace
  // Lần gửi trên link lúc mở trang: timeline cuộn tới đó
  const [linkedId] = useState(selectedId)
  const [durationError, setDurationError] = useState<string>()
  const [submissionFilters, setSubmissionFilters] = useState<SubmissionFilterValues>(EMPTY_SUBMISSION_FILTERS)
  const timeline = useRef<TimelineHandle>(null)
  const { today, isPast, setDone } = useSubmissionLock()
  const { remember, perform } = useTimelineUndo(reload, setDurationError)
  const visibility = useTimelineVisibility(submissions, remember, completeSubmission)
  const ready = projects.length > 0
  useHotkey('t', () => timeline.current?.goTo(today))

  const dates = useMemo(
    () =>
      submissions.flatMap((s) => [
        s.submission_date,
        fromDay(toDay(s.submission_date) - s.duration_days + 1),
      ]),
    [submissions],
  )
  // Mỗi dự án một hàng, theo mã dự án (thứ tự API trả về)
  const rows = useMemo(
    () => projects.filter((p) => filter.length === 0 || filter.includes(p.project_id)),
    [projects, filter.join('\n')],
  )
  const timelineSubmissions = useMemo(
    () => filterSubmissions(workspace.visible, submissionFilters),
    [workspace.visible, submissionFilters],
  )

  // Khi mốc mới đã có trong dữ liệu thì cuộn tới nó
  const createdShown =
    created !== undefined &&
    workspace.visible.some((s) => s.submission_id === created.submission_id)
  async function completeSubmission(submission: Submission) {
    setDurationError(undefined)
    // Include hidden and filtered bars when choosing the next number for this project.
    const group = submissions
      .filter(s => s.project_id === submission.project_id && s.submission_date === today)
      .sort((a, b) => a.versand_nr - b.versand_nr)
    const ids = group.map(s => s.submission_id)
    const done = group.filter(isPast).map(s => s.submission_id)
    try {
      // Undo the number change and Done together, even when old bars are locked.
      await perform(async headers => {
        const updated = await markSubmissionDone(submission.submission_id, ids, done, headers)
        workspace.refreshSubmissions(...updated)
        setDone(submission, true)
      }, () => setDone(submission, false))
    } catch (error) {
      setDurationError(error instanceof Error ? error.message : 'Could not mark the submission as done.')
      reload()
    }
  }

  async function resizeDuration(id: number, durationDays: number, anchor: DurationAnchor) {
    setDurationError(undefined)
    try {
      const updated = await perform(headers => updateSubmissionDuration(id, durationDays, anchor, headers))
      workspace.refreshSubmissions(updated)
    } catch (error) {
      const message = error instanceof Error ? error.message : 'Could not save submission duration.'
      setDurationError(message)
      throw error
    }
  }
  async function moveSubmissionDate(id: number, submissionDate: string, restorePositions: () => void) {
    setDurationError(undefined)
    try {
      const updated = await perform(headers => updateSubmissionDate(id, submissionDate, headers), restorePositions)
      workspace.refreshSubmissions(updated)
    } catch (error) {
      const message = error instanceof Error ? error.message : 'Could not move submission.'
      setDurationError(message)
      throw error
    }
  }
  async function moveGroup(items: Submission[], days: number, restore: () => void) {
    setDurationError(undefined)
    if (!days) {
      remember(restore, items)
      return
    }
    try {
      const updated = await perform(headers => shiftSubmissions(items, days, headers), restore)
      workspace.refreshSubmissions(...updated)
    } catch (error) {
      restore()
      setDurationError(error instanceof Error ? error.message : 'Could not move selected submissions.')
      reload()
    }
  }
  async function duplicateTimelineSubmission(id: number) {
    setDurationError(undefined)
    try {
      await perform(headers => duplicateSubmission(id, headers))
      reload()
    } catch (error) {
      setDurationError(error instanceof Error ? error.message : 'Could not duplicate submission.')
    }
  }
  async function deleteTimelineSubmission(id: number) {
    setDurationError(undefined)
    try {
      await perform(headers => deleteSubmission(id, headers))
      if (selectedId === id) workspace.select(undefined)
      reload()
    } catch (error) {
      setDurationError(error instanceof Error ? error.message : 'Could not delete submission.')
    }
  }
  useEffect(() => {
    if (createdShown) timeline.current?.goTo(created.submission_date, BESIDE_DRAWER)
  }, [createdShown, created])

  /** Thông báo đè lên lưới, không thay thế trục ngày */
  const notice = error ? (
    <ErrorMessage error={error} onRetry={reload} />
  ) : !loaded ? (
    <Loading label="Loading timeline…" />
  ) : !ready ? (
    <EmptyState icon="folder" title="No projects yet">
      <p>
        Add a project from its Planliste Excel file, then record what you send and print the PDF.
      </p>
      <div className="actions">
        <Link className="btn primary" to="/project-management/nap-file">
          <Icon name="plus" />
          Add project
        </Link>
      </div>
    </EmptyState>
  ) : submissions.length === 0 ? (
    <p>No submissions yet. Right-click a project row and choose New.</p>
  ) : undefined

  return (
    <div className="page-wide timeline-page">
      <TimelineToolbar
        zoom={zoom}
        onZoom={setZoom}
        timeline={timeline}
        today={today}
        filter={
          ready && (
            <ProjectFilter
              projects={projects}
              selected={filter}
              onChange={workspace.setFilter}
            />
          )
        }
      />
      {ready && (
        <SubmissionFilters
          teams={workspace.teams}
          filters={submissionFilters}
          onChange={setSubmissionFilters}
          className="timeline-submission-filters"
        />
      )}
      {durationError && <ErrorMessage error={durationError} />}
      <TimelineTeamNames.Provider value={teamNames}>
        <Timeline
          ref={timeline}
          zoom={zoom}
          today={today}
          dates={dates}
          projects={rows}
          submissions={timelineSubmissions}
          visibility={visibility}
          remember={remember}
          initialDate={submissions.find((s) => s.submission_id === linkedId)?.submission_date}
          selectedId={selectedId}
          // Nháy mốc mới khi ngăn kéo đã đóng, lúc người dùng nhìn thấy được
          highlightId={selectedId ? undefined : created?.submission_id}
          notice={notice}
          onOpen={workspace.select}
          onResizeDuration={resizeDuration}
          onMoveDate={moveSubmissionDate}
          onMoveGroup={moveGroup}
          onDuplicate={duplicateTimelineSubmission}
          onDelete={deleteTimelineSubmission}
          onPickDay={ready ? workspace.create : undefined}
        />
      </TimelineTeamNames.Provider>
      <SubmissionActionContext.Provider value={perform}>{workspace.panels}</SubmissionActionContext.Provider>
    </div>
  )
}
