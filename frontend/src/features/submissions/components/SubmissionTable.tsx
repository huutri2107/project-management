import { formatDate, monthName, toDay, weekdayShort } from '../../../shared/lib/dates'
import { StatusBadge } from '../../../shared/components/StatusBadge'
import { plural } from '../../../shared/lib/text'
import type { Submission } from '../api/submissions'
import { displaySubject } from '../subjectTypes'
import { ExcelButton } from './ExcelButton'
import { PdfButton } from './PdfButton'
import { CollectingHoursActions } from './CollectingHoursActions'

interface Props {
  submissions: Submission[]
  emptyMessage?: string
  selectedId?: number
  onOpen: (id: number) => void
  onUploadComplete: () => void
}

/** Bảng lần gửi mới nhất trước, gom theo tháng; in được ngay từng dòng. */
export function SubmissionTable({ submissions, selectedId, onOpen, onUploadComplete, emptyMessage }: Props) {
  const newestFirst = [...submissions].sort(
    (a, b) => b.submission_date.localeCompare(a.submission_date) || b.versand_nr - a.versand_nr,
  )
  const months = [...Map.groupBy(newestFirst, (s) => s.submission_date.slice(0, 7))]

  return (
    <div className="table-panel panel">
      <table className="table submissions-table">
        <thead>
          <tr>
            <th>Date</th>
            <th>Project</th>
            <th>Versand Nr</th>
            <th>Subject</th>
            <th>Status</th>
            <th>ID Extra charges</th>
            <th>Overtime</th>
            <th className="num">Drawings</th>
            <th className="submission-actions-heading">
              <span>Planliste</span>
            </th>
          </tr>
        </thead>
        {months.map(([month, items]) => (
          <tbody key={month}>
            <tr className="group">
              <th colSpan={9} scope="rowgroup">
                {monthName(month)} · {plural(items.length, 'submission')}
              </th>
            </tr>
            {items.map((submission) => {
              const { submission_id, submission_date } = submission
              return (
                <tr
                  key={submission_id}
                  className={[
                    submission_id === selectedId && 'selected',
                    submission.additional_cost && 'has-extra-charges',
                  ]
                    .filter(Boolean)
                    .join(' ') || undefined}
                  onClick={() => onOpen(submission_id)}
                >
                  <td className="nowrap">
                    <span className="weekday">{weekdayShort(toDay(submission_date))}</span>
                    {formatDate(submission_date)}
                  </td>
                  <td className="nowrap">{submission.project_id}</td>
                  <td>
                    {/* Đường vào bằng bàn phím của cả dòng */}
                    <button type="button" className="row-open">
                      #{submission.versand_nr}
                    </button>
                  </td>
                  <td className="submission-table-subject">
                    {displaySubject(submission.subject).trim() || <span className="muted">—</span>}
                  </td>
                  <td className="nowrap">
                    <StatusBadge status={submission.status} />
                  </td>
                  <td>
                    {submission.additional_cost && (
                      <div className="charge-actions" onClick={(event) => event.stopPropagation()}>
                        <span className="charge-id">{submission.extra_charge_id || '--'}</span>
                        <CollectingHoursActions submission={submission} onUploadComplete={onUploadComplete} />
                      </div>
                    )}
                  </td>
                  <td>{submission.overtime ? (submission.overtime_hours ? `${submission.overtime_hours} h` : '--') : ''}</td>
                  <td className="num">{submission.drawing_count}</td>
                  <td className="num" onClick={(event) => event.stopPropagation()}>
                    <div className="submission-download-actions">
                      <ExcelButton target={submission} />
                      <PdfButton target={submission} />
                    </div>
                  </td>
                </tr>
              )
            })}
          </tbody>
        ))}
      </table>
      {submissions.length === 0 && (
        <p className="table-empty">
          {emptyMessage ?? <>No submissions yet. Press <kbd>N</kbd> to create one.</>}
        </p>
      )}
    </div>
  )
}
