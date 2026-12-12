import { useLayoutEffect, useRef, type ReactNode } from 'react'
import { Link } from 'react-router'

import type { ProjectDrawing } from '../../projects'
import type { Submission, SubmissionItem } from '../../submissions'
import { DrawingCode } from '../../../shared/components/DrawingCode'
import { CHANNEL, describeCode, FORMAT, STATUS, type Status } from '../../../shared/lib/codes'

interface Props {
  drawings: ProjectDrawing[]
  /** Theo Versand Nr tăng dần: mỗi lần gửi là một cột */
  submissions: Submission[]
  items: SubmissionItem[]
}

/** Các dòng đầu bảng, như dòng 6–17 của sheet trong Excel */
const HEADER_ROWS: { label: string; cell: (submission: Submission) => ReactNode }[] = [
  {
    label: 'Versand Nr',
    cell: (s) => (
      <Link to={`/lan-gui?lan-gui=${s.submission_id}`} title="Open to print the PDF">
        {twoDigits(s.versand_nr)}
      </Link>
    ),
  },
  { label: 'Day', cell: (s) => s.submission_date.slice(8, 10) },
  { label: 'Month', cell: (s) => s.submission_date.slice(5, 7) },
  { label: 'Year', cell: (s) => s.submission_date.slice(2, 4) },
  { label: 'Status', cell: (s) => <StatusLetter status={s.status} /> },
  { label: 'Format', cell: (s) => <abbr title={describeCode(s.format, FORMAT[s.format])}>{s.format}</abbr> },
  {
    label: 'Channel',
    cell: (s) => <abbr title={describeCode(s.channel, CHANNEL[s.channel])}>{s.channel}</abbr>,
  },
]

function twoDigits(value: number): string {
  return String(value).padStart(2, '0')
}

function StatusLetter({ status }: { status: Status }) {
  return (
    <abbr className={`status-${status.toLowerCase()}`} title={describeCode(status, STATUS[status])}>
      {status}
    </abbr>
  )
}

export function SheetTable({ drawings, submissions, items }: Props) {
  const scroller = useRef<HTMLDivElement>(null)
  const indexes = new Map(
    items.map((item) => [`${item.submission_id}:${item.drawing_id}`, item.revision_index]),
  )
  const statusOfSend = new Map(submissions.map((s) => [s.versand_nr, s.status]))
  const latest = submissions.at(-1)?.submission_id
  const columnClass = (submission: Submission) =>
    submission.submission_id === latest ? 'send latest' : 'send'

  // Mở ra là thấy ngay các lần gửi mới nhất, ở mép phải
  useLayoutEffect(() => {
    scroller.current!.scrollLeft = scroller.current!.scrollWidth
  }, [])

  return (
    <div className="table-panel panel" ref={scroller}>
      <table className="sheet">
        <thead>
          {HEADER_ROWS.map(({ label, cell }) => (
            <tr key={label}>
              <th className="sheet-label" colSpan={4} scope="row">
                {label}
              </th>
              {submissions.map((submission) => (
                <td key={submission.submission_id} className={columnClass(submission)}>
                  {cell(submission)}
                </td>
              ))}
            </tr>
          ))}
          <tr className="sheet-columns">
            <th className="sheet-name">Drawing name</th>
            <th className="sheet-code">Drawing code</th>
            <th className="sheet-index" title="Current index">
              Index
            </th>
            <th className="sheet-status" title="Current status">
              Status
            </th>
            {submissions.map((submission) => (
              <th key={submission.submission_id} className={columnClass(submission)} />
            ))}
          </tr>
        </thead>
        <tbody>
          {drawings.map((drawing, row) => {
            const status =
              drawing.last_versand_nr === null
                ? undefined
                : statusOfSend.get(drawing.last_versand_nr)
            return [
              drawing.section !== drawings[row - 1]?.section && (
                <tr key={`section-${drawing.drawing_id}`} className="sheet-section">
                  <th colSpan={4}>{drawing.section}</th>
                  {submissions.map((submission) => (
                    <td key={submission.submission_id} className={columnClass(submission)} />
                  ))}
                </tr>
              ),
              <tr key={drawing.drawing_id}>
                <td className="sheet-name">{drawing.drawing_name}</td>
                <td className="sheet-code">
                  <DrawingCode code={drawing.drawing_code} />
                </td>
                <td className="sheet-index">{drawing.current_index}</td>
                <td className="sheet-status">
                  {status ? <StatusLetter status={status} /> : '–'}
                </td>
                {submissions.map((submission) => (
                  <td key={submission.submission_id} className={columnClass(submission)}>
                    {indexes.get(`${submission.submission_id}:${drawing.drawing_id}`)}
                  </td>
                ))}
              </tr>,
            ]
          })}
        </tbody>
      </table>
    </div>
  )
}
