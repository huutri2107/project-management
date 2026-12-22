import {
  useEffect,
  useLayoutEffect,
  useMemo,
  useRef,
  useState,
  type FormEvent,
  type ReactNode,
} from 'react'
import { Link } from 'react-router'

import {
  createDrawing,
  createSection,
  deleteDrawing,
  deleteSection,
  moveDrawing,
  updateDrawing,
  updateSection,
  type DrawingFields,
  type ProjectDrawing,
  type ProjectSection,
} from '../../projects'
import { updateSubmissionItem, type Submission, type SubmissionItem } from '../../submissions'
import { useSubmissionLock } from '../../submissions/components/SubmissionLock'
import { DrawingCode } from '../../../shared/components/DrawingCode'
import { ErrorMessage } from '../../../shared/components/ErrorMessage'
import { Icon } from '../../../shared/components/Icon'
import { CHANNEL, describeCode, FORMAT, STATUS, type Status } from '../../../shared/lib/codes'

interface Props {
  projectId: string
  drawings: ProjectDrawing[]
  /** Dòng tiêu đề nhóm, xen giữa các bản vẽ theo sort_order */
  sections: ProjectSection[]
  /** Theo Versand Nr tăng dần: mỗi lần gửi là một cột */
  submissions: Submission[]
  items: SubmissionItem[]
  /** Đang mở dòng nhập bản vẽ mới, điều khiển từ nút trên đầu trang */
  adding: boolean
  onAddingChange: (adding: boolean) => void
  /** Bảng đã đổi dữ liệu, cần tải lại */
  onChanged: () => void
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

function columnClass(submission: Submission, latest: number | undefined): string {
  return submission.submission_id === latest ? 'send latest' : 'send'
}

interface Draft {
  code: string
  name: string
}

/** Dòng đang mở ô nhập bản vẽ mới: ngay dưới một bản vẽ hoặc ngay dưới một tiêu đề nhóm. */
interface Inserting {
  after: { kind: 'drawing' | 'section'; id: number }
  draft: Draft
}

function fieldsOf(draft: Draft): DrawingFields {
  return {
    drawing_code: draft.code.trim(),
    drawing_name: draft.name.trim() || null,
  }
}

function asError(value: unknown, fallback: string): Error {
  return value instanceof Error ? value : new Error(fallback)
}

type SheetRow =
  | { kind: 'drawing'; drawing: ProjectDrawing }
  | { kind: 'section'; section: ProjectSection }

/** Trộn bản vẽ và tiêu đề theo đúng thứ tự trong file (hai bên đã sắp theo sort_order) */
function mergeSheetRows(drawings: ProjectDrawing[], sections: ProjectSection[]): SheetRow[] {
  const rows: SheetRow[] = []
  let d = 0
  let s = 0
  while (d < drawings.length || s < sections.length) {
    if (
      s >= sections.length ||
      (d < drawings.length && drawings[d].sort_order < sections[s].sort_order)
    ) {
      rows.push({ kind: 'drawing', drawing: drawings[d++] })
    } else {
      rows.push({ kind: 'section', section: sections[s++] })
    }
  }
  return rows
}

interface EditorRowProps {
  draft: Draft
  saving: boolean
  submitLabel: string
  submissions: Submission[]
  latest: number | undefined
  onChange: (draft: Draft) => void
  onSubmit: (event: FormEvent) => void
  onCancel: () => void
}

/** Một dòng bản vẽ đang sửa/thêm: tên, mã nằm gọn trong 4 cột bên trái. */
function DrawingEditorRow({
  draft,
  saving,
  submitLabel,
  submissions,
  latest,
  onChange,
  onSubmit,
  onCancel,
}: EditorRowProps) {
  return (
    <tr className="sheet-editor-row">
      <td className="sheet-editor" colSpan={4}>
        <form
          className="sheet-editor-form"
          onSubmit={onSubmit}
          onKeyDown={(event) => {
            if (event.key === 'Escape') {
              event.preventDefault()
              onCancel()
            }
          }}
        >
          <input
            autoFocus
            aria-label="Drawing name"
            placeholder="Drawing name"
            value={draft.name}
            maxLength={500}
            onChange={(event) => onChange({ ...draft, name: event.target.value })}
          />
          <input
            aria-label="Drawing code"
            placeholder="Drawing code"
            value={draft.code}
            maxLength={200}
            required
            onChange={(event) => onChange({ ...draft, code: event.target.value })}
          />
          <div className="sheet-editor-actions">
            <button
              type="submit"
              className="primary icon-button"
              title={submitLabel}
              aria-label={submitLabel}
              disabled={saving || !draft.code.trim()}
            >
              {saving ? <span className="spinner" /> : <Icon name="check" />}
            </button>
            <button
              type="button"
              className="ghost icon-button"
              title="Cancel"
              aria-label="Cancel"
              disabled={saving}
              onClick={onCancel}
            >
              <Icon name="close" />
            </button>
          </div>
        </form>
      </td>
      {submissions.map((submission) => (
        <td key={submission.submission_id} className={columnClass(submission, latest)} />
      ))}
    </tr>
  )
}

interface SectionEditorRowProps {
  name: string
  saving: boolean
  submitLabel: string
  submissions: Submission[]
  latest: number | undefined
  onChange: (name: string) => void
  onSubmit: (event: FormEvent) => void
  onCancel: () => void
}

/** Dòng nhập tên tiêu đề nhóm (đang sửa tiêu đề có sẵn hoặc thêm tiêu đề mới). */
function SectionEditorRow({
  name,
  saving,
  submitLabel,
  submissions,
  latest,
  onChange,
  onSubmit,
  onCancel,
}: SectionEditorRowProps) {
  return (
    <tr className="sheet-editor-row">
      <td className="sheet-editor" colSpan={4}>
        <form
          className="sheet-editor-form sheet-section-form"
          onSubmit={onSubmit}
          onKeyDown={(event) => {
            if (event.key === 'Escape') {
              event.preventDefault()
              onCancel()
            }
          }}
        >
          <input
            autoFocus
            aria-label="Section name"
            placeholder="Section name"
            value={name}
            maxLength={200}
            required
            onChange={(event) => onChange(event.target.value)}
          />
          <div className="sheet-editor-actions">
            <button
              type="submit"
              className="primary icon-button"
              title={submitLabel}
              aria-label={submitLabel}
              disabled={saving || !name.trim()}
            >
              {saving ? <span className="spinner" /> : <Icon name="check" />}
            </button>
            <button
              type="button"
              className="ghost icon-button"
              title="Cancel"
              aria-label="Cancel"
              disabled={saving}
              onClick={onCancel}
            >
              <Icon name="close" />
            </button>
          </div>
        </form>
      </td>
      {submissions.map((submission) => (
        <td key={submission.submission_id} className={columnClass(submission, latest)} />
      ))}
    </tr>
  )
}

export function SheetTable({
  projectId,
  drawings,
  sections,
  submissions,
  items,
  adding,
  onAddingChange,
  onChanged,
}: Props) {
  const scroller = useRef<HTMLDivElement>(null)
  const { isLocked } = useSubmissionLock()
  const [editing, setEditing] = useState<{ id: number; draft: Draft }>()
  const [inserting, setInserting] = useState<Inserting>()
  const [indexEdit, setIndexEdit] = useState<{
    submissionId: number
    drawingId: number
    value: string
  }>()
  const [sectionEdit, setSectionEdit] = useState<{ id: number; name: string }>()
  const [sectionAfter, setSectionAfter] = useState<{ afterId: number; name: string }>()
  const [newDraft, setNewDraft] = useState<Draft>({ code: '', name: '' })
  const [saving, setSaving] = useState(false)
  const [actionError, setActionError] = useState<Error>()
  const rows = useMemo(() => mergeSheetRows(drawings, sections), [drawings, sections])
  const indexes = new Map(
    items.map((item) => [`${item.submission_id}:${item.drawing_id}`, item.revision_index]),
  )
  const statusOfSend = new Map(submissions.map((s) => [s.versand_nr, s.status]))
  const latest = submissions.at(-1)?.submission_id

  // Mở ra là thấy ngay các lần gửi mới nhất, ở mép phải
  useLayoutEffect(() => {
    scroller.current!.scrollLeft = scroller.current!.scrollWidth
  }, [projectId])

  // Vừa bấm "Add drawing": chuẩn bị dòng trống ở cuối bảng.
  useEffect(() => {
    if (!adding) return
    setEditing(undefined)
    setInserting(undefined)
    setIndexEdit(undefined)
    setSectionEdit(undefined)
    setSectionAfter(undefined)
    setActionError(undefined)
    setNewDraft({ code: '', name: '' })
    const panel = scroller.current
    if (panel) panel.scrollTop = panel.scrollHeight
  }, [adding, drawings])

  /** Đóng mọi dòng đang sửa/thêm khác trước khi mở dòng mới */
  function closeOtherEditors() {
    onAddingChange(false)
    setEditing(undefined)
    setInserting(undefined)
    setIndexEdit(undefined)
    setSectionEdit(undefined)
    setSectionAfter(undefined)
    setActionError(undefined)
  }

  function startEdit(drawing: ProjectDrawing) {
    closeOtherEditors()
    setEditing({
      id: drawing.drawing_id,
      draft: {
        code: drawing.drawing_code,
        name: drawing.drawing_name ?? '',
      },
    })
  }

  /** Mở dòng trống ngay dưới một bản vẽ. */
  function startInsert(after: ProjectDrawing) {
    closeOtherEditors()
    setInserting({
      after: { kind: 'drawing', id: after.drawing_id },
      draft: { code: '', name: '' },
    })
  }

  /** Mở dòng trống ngay dưới một tiêu đề nhóm, để nhập bản vẽ vào nhóm đó. */
  function startSectionDrawingInsert(after: ProjectSection) {
    closeOtherEditors()
    setInserting({
      after: { kind: 'section', id: after.section_id },
      draft: { code: '', name: '' },
    })
  }

  function startIndexEdit(submission: Submission, drawing: ProjectDrawing) {
    const value = indexes.get(`${submission.submission_id}:${drawing.drawing_id}`)
    if (value === undefined) return
    closeOtherEditors()
    setIndexEdit({
      submissionId: submission.submission_id,
      drawingId: drawing.drawing_id,
      value,
    })
  }

  function startSectionEdit(section: ProjectSection) {
    closeOtherEditors()
    setSectionEdit({ id: section.section_id, name: section.name })
  }

  /** Mở dòng nhập tiêu đề mới ngay dưới một tiêu đề có sẵn. */
  function startSectionInsert(after: ProjectSection) {
    closeOtherEditors()
    setSectionAfter({ afterId: after.section_id, name: '' })
  }

  async function saveEdit(event: FormEvent) {
    event.preventDefault()
    if (!editing || saving) return
    const fields = fieldsOf(editing.draft)
    if (!fields.drawing_code) {
      setActionError(new Error('Drawing code is required.'))
      return
    }
    setSaving(true)
    setActionError(undefined)
    try {
      await updateDrawing(editing.id, fields)
      setEditing(undefined)
      onChanged()
    } catch (caught) {
      setActionError(asError(caught, 'Could not save the drawing.'))
    } finally {
      setSaving(false)
    }
  }

  async function saveNew(event: FormEvent) {
    event.preventDefault()
    if (saving) return
    const fields = fieldsOf(newDraft)
    if (!fields.drawing_code) {
      setActionError(new Error('Drawing code is required.'))
      return
    }
    setSaving(true)
    setActionError(undefined)
    try {
      await createDrawing(projectId, fields)
      onAddingChange(false)
      onChanged()
    } catch (caught) {
      setActionError(asError(caught, 'Could not add the drawing.'))
    } finally {
      setSaving(false)
    }
  }

  async function saveInsert(event: FormEvent) {
    event.preventDefault()
    if (!inserting || saving) return
    const fields = fieldsOf(inserting.draft)
    if (!fields.drawing_code) {
      setActionError(new Error('Drawing code is required.'))
      return
    }
    setSaving(true)
    setActionError(undefined)
    try {
      await createDrawing(projectId, {
        ...fields,
        ...(inserting.after.kind === 'section'
          ? { after_section_id: inserting.after.id }
          : { after_drawing_id: inserting.after.id }),
      })
      setInserting(undefined)
      onChanged()
    } catch (caught) {
      setActionError(asError(caught, 'Could not add the drawing.'))
    } finally {
      setSaving(false)
    }
  }

  async function saveSectionEdit(event: FormEvent) {
    event.preventDefault()
    if (!sectionEdit || saving) return
    const name = sectionEdit.name.trim()
    if (!name) {
      setActionError(new Error('Section name is required.'))
      return
    }
    setSaving(true)
    setActionError(undefined)
    try {
      await updateSection(sectionEdit.id, name)
      setSectionEdit(undefined)
      onChanged()
    } catch (caught) {
      setActionError(asError(caught, 'Could not save the section.'))
    } finally {
      setSaving(false)
    }
  }

  async function saveSectionInsert(event: FormEvent) {
    event.preventDefault()
    if (!sectionAfter || saving) return
    const name = sectionAfter.name.trim()
    if (!name) {
      setActionError(new Error('Section name is required.'))
      return
    }
    setSaving(true)
    setActionError(undefined)
    try {
      await createSection(projectId, { name, after_section_id: sectionAfter.afterId })
      setSectionAfter(undefined)
      onChanged()
    } catch (caught) {
      setActionError(asError(caught, 'Could not add the section.'))
    } finally {
      setSaving(false)
    }
  }

  async function saveIndexEdit(event: FormEvent) {
    event.preventDefault()
    if (!indexEdit || saving) return
    const value = indexEdit.value.trim().toLowerCase()
    if (!/^(0|[1-9][0-9]*|[a-z]+)$/.test(value)) {
      setActionError(
        new Error('Index must be 0, a number without leading zeros, or letters a-z.'),
      )
      return
    }
    setSaving(true)
    setActionError(undefined)
    try {
      await updateSubmissionItem(indexEdit.submissionId, indexEdit.drawingId, value)
      setIndexEdit(undefined)
      onChanged()
    } catch (caught) {
      setActionError(asError(caught, 'Could not change the index.'))
    } finally {
      setSaving(false)
    }
  }

  async function moveRow(drawing: ProjectDrawing, direction: 'up' | 'down') {
    if (saving) return
    setSaving(true)
    setActionError(undefined)
    try {
      await moveDrawing(drawing.drawing_id, direction)
      onChanged()
    } catch (caught) {
      setActionError(asError(caught, 'Could not move the drawing.'))
    } finally {
      setSaving(false)
    }
  }

  async function removeDrawing(drawing: ProjectDrawing) {
    if (saving) return
    if (!window.confirm(`Delete drawing ${drawing.drawing_code}? This cannot be undone.`)) return
    setSaving(true)
    setActionError(undefined)
    try {
      await deleteDrawing(drawing.drawing_id)
      onChanged()
    } catch (caught) {
      setActionError(asError(caught, 'Could not delete the drawing.'))
    } finally {
      setSaving(false)
    }
  }

  async function removeSection(section: ProjectSection) {
    if (saving) return
    if (
      !window.confirm(
        `Delete section ${section.name}? The drawings below move up to the previous section.`,
      )
    ) {
      return
    }
    setSaving(true)
    setActionError(undefined)
    try {
      await deleteSection(section.section_id)
      if (sectionEdit?.id === section.section_id) setSectionEdit(undefined)
      if (sectionAfter?.afterId === section.section_id) setSectionAfter(undefined)
      onChanged()
    } catch (caught) {
      setActionError(asError(caught, 'Could not delete the section.'))
    } finally {
      setSaving(false)
    }
  }

  return (
    <>
      {actionError && <ErrorMessage error={actionError} />}
      <div className="table-panel panel" ref={scroller}>
        <table className="sheet">
          <thead>
            {HEADER_ROWS.map(({ label, cell }) => (
              <tr key={label}>
                <th className="sheet-label" colSpan={4} scope="row">
                  {label}
                </th>
                {submissions.map((submission) => (
                  <td key={submission.submission_id} className={columnClass(submission, latest)}>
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
                <th key={submission.submission_id} className={columnClass(submission, latest)} />
              ))}
            </tr>
          </thead>
          <tbody>
            {rows.map((row, position) => {
              if (row.kind === 'section') {
                const { section } = row
                const nodes: ReactNode[] = [
                  sectionEdit?.id === section.section_id ? (
                    <SectionEditorRow
                      key={`section-edit-${section.section_id}`}
                      name={sectionEdit.name}
                      saving={saving}
                      submitLabel="Save section"
                      submissions={submissions}
                      latest={latest}
                      onChange={(name) => setSectionEdit({ id: section.section_id, name })}
                      onSubmit={saveSectionEdit}
                      onCancel={() => setSectionEdit(undefined)}
                    />
                  ) : (
                    <tr key={`section-${section.section_id}`} className="sheet-section">
                      <th colSpan={4}>
                        <button
                          type="button"
                          className="sheet-section-name"
                          title="Click to rename this section"
                          onClick={() => startSectionEdit(section)}
                        >
                          {section.name}
                        </button>
                        <span className="sheet-row-actions">
                          <button
                            type="button"
                            className="ghost icon-button"
                            title="Insert drawing below"
                            aria-label={`Insert drawing below ${section.name}`}
                            disabled={saving}
                            onClick={() => startSectionDrawingInsert(section)}
                          >
                            <Icon name="drawing" />
                          </button>
                          <button
                            type="button"
                            className="ghost icon-button"
                            title="Insert section below"
                            aria-label={`Insert section below ${section.name}`}
                            disabled={saving}
                            onClick={() => startSectionInsert(section)}
                          >
                            <Icon name="plus" />
                          </button>
                          <button
                            type="button"
                            className="ghost icon-button"
                            title="Rename section"
                            aria-label={`Rename section ${section.name}`}
                            disabled={saving}
                            onClick={() => startSectionEdit(section)}
                          >
                            <Icon name="pencil" />
                          </button>
                          <button
                            type="button"
                            className="ghost icon-button danger"
                            title="Delete section"
                            aria-label={`Delete section ${section.name}`}
                            disabled={saving}
                            onClick={() => void removeSection(section)}
                          >
                            <Icon name="trash" />
                          </button>
                        </span>
                      </th>
                      {submissions.map((submission) => (
                        <td
                          key={submission.submission_id}
                          className={columnClass(submission, latest)}
                        />
                      ))}
                    </tr>
                  ),
                ]
                if (sectionAfter?.afterId === section.section_id) {
                  nodes.push(
                    <SectionEditorRow
                      key={`section-insert-${section.section_id}`}
                      name={sectionAfter.name}
                      saving={saving}
                      submitLabel="Insert section"
                      submissions={submissions}
                      latest={latest}
                      onChange={(name) => setSectionAfter({ afterId: section.section_id, name })}
                      onSubmit={saveSectionInsert}
                      onCancel={() => setSectionAfter(undefined)}
                    />,
                  )
                }
                if (
                  inserting?.after.kind === 'section' &&
                  inserting.after.id === section.section_id
                ) {
                  nodes.push(
                    <DrawingEditorRow
                      key={`section-drawing-insert-${section.section_id}`}
                      draft={inserting.draft}
                      saving={saving}
                      submitLabel="Insert drawing"
                      submissions={submissions}
                      latest={latest}
                      onChange={(draft) =>
                        setInserting({ after: inserting.after, draft })
                      }
                      onSubmit={saveInsert}
                      onCancel={() => setInserting(undefined)}
                    />,
                  )
                }
                return nodes
              }

              const { drawing } = row
              const status =
                drawing.last_versand_nr === null
                  ? undefined
                  : statusOfSend.get(drawing.last_versand_nr)
              const previous = rows[position - 1]
              const next = rows[position + 1]
              const firstInSection =
                previous?.kind !== 'drawing' ||
                previous.drawing.section !== drawing.section
              const lastInSection =
                next?.kind !== 'drawing' || next.drawing.section !== drawing.section
              const nodes: ReactNode[] = [
                editing?.id === drawing.drawing_id ? (
                  <DrawingEditorRow
                    key={`edit-${drawing.drawing_id}`}
                    draft={editing.draft}
                    saving={saving}
                    submitLabel="Save drawing"
                    submissions={submissions}
                    latest={latest}
                    onChange={(draft) => setEditing({ id: drawing.drawing_id, draft })}
                    onSubmit={saveEdit}
                    onCancel={() => setEditing(undefined)}
                  />
                ) : (
                  <tr key={drawing.drawing_id}>
                    <td className="sheet-name">
                      <span className="sheet-name-text">
                        {drawing.drawing_name || <span className="muted">—</span>}
                      </span>
                      <span className="sheet-row-actions">
                        <button
                          type="button"
                          className="ghost icon-button"
                          title="Move up (inside the block)"
                          aria-label={`Move ${drawing.drawing_code} up`}
                          disabled={saving || firstInSection}
                          onClick={() => void moveRow(drawing, 'up')}
                        >
                          <Icon name="up" />
                        </button>
                        <button
                          type="button"
                          className="ghost icon-button"
                          title="Move down (inside the block)"
                          aria-label={`Move ${drawing.drawing_code} down`}
                          disabled={saving || lastInSection}
                          onClick={() => void moveRow(drawing, 'down')}
                        >
                          <Icon name="down" />
                        </button>
                        <button
                          type="button"
                          className="ghost icon-button"
                          title="Insert drawing below"
                          aria-label={`Insert drawing below ${drawing.drawing_code}`}
                          disabled={saving}
                          onClick={() => startInsert(drawing)}
                        >
                          <Icon name="plus" />
                        </button>
                        <button
                          type="button"
                          className="ghost icon-button"
                          title="Edit drawing"
                          aria-label={`Edit drawing ${drawing.drawing_code}`}
                          onClick={() => startEdit(drawing)}
                        >
                          <Icon name="pencil" />
                        </button>
                        <button
                          type="button"
                          className="ghost icon-button danger"
                          title={
                            drawing.last_versand_nr === null
                              ? 'Delete drawing'
                              : 'Drawings that were already sent cannot be deleted'
                          }
                          aria-label={`Delete drawing ${drawing.drawing_code}`}
                          disabled={saving || drawing.last_versand_nr !== null}
                          onClick={() => void removeDrawing(drawing)}
                        >
                          <Icon name="trash" />
                        </button>
                      </span>
                    </td>
                    <td className="sheet-code">
                      <DrawingCode code={drawing.drawing_code} />
                    </td>
                    <td className="sheet-index">{drawing.current_index}</td>
                    <td className="sheet-status">
                      {status ? <StatusLetter status={status} /> : '–'}
                    </td>
                    {submissions.map((submission) => {
                      const activeIndex =
                        indexEdit?.submissionId === submission.submission_id &&
                        indexEdit.drawingId === drawing.drawing_id
                          ? indexEdit
                          : undefined
                      const value = indexes.get(
                        `${submission.submission_id}:${drawing.drawing_id}`,
                      )
                      return (
                        <td
                          key={submission.submission_id}
                          className={columnClass(submission, latest)}
                        >
                          {value !== undefined && isLocked(submission) ? (
                            <strong title="Locked. Uncheck “Lock old submissions” on Timeline to edit.">{value}</strong>
                          ) : activeIndex ? (
                            <form className="sheet-index-form" onSubmit={saveIndexEdit}>
                              <input
                                autoFocus
                                className="sheet-index-input"
                                aria-label={`Index of ${drawing.drawing_code} in Versand ${submission.versand_nr}`}
                                value={activeIndex.value}
                                maxLength={20}
                                onChange={(event) =>
                                  setIndexEdit({ ...activeIndex, value: event.target.value })
                                }
                                onKeyDown={(event) => {
                                  if (event.key === 'Escape') {
                                    event.preventDefault()
                                    setIndexEdit(undefined)
                                  }
                                }}
                              />
                            </form>
                          ) : value === undefined ? null : (
                            <button
                              type="button"
                              className="sheet-index-button"
                              title="Click to change this index"
                              aria-label={`Change index of ${drawing.drawing_code} in Versand ${submission.versand_nr}`}
                              onClick={() => startIndexEdit(submission, drawing)}
                            >
                              {value}
                            </button>
                          )}
                        </td>
                      )
                    })}
                  </tr>
                ),
              ]
              if (
                inserting?.after.kind === 'drawing' &&
                inserting.after.id === drawing.drawing_id
              ) {
                nodes.push(
                  <DrawingEditorRow
                    key={`insert-${drawing.drawing_id}`}
                    draft={inserting.draft}
                    saving={saving}
                    submitLabel="Insert drawing"
                    submissions={submissions}
                    latest={latest}
                    onChange={(draft) => setInserting({ after: inserting.after, draft })}
                    onSubmit={saveInsert}
                    onCancel={() => setInserting(undefined)}
                  />
                )
              }
              return nodes
            })}
            {adding && (
              <DrawingEditorRow
                draft={newDraft}
                saving={saving}
                submitLabel="Add drawing"
                submissions={submissions}
                latest={latest}
                onChange={setNewDraft}
                onSubmit={saveNew}
                onCancel={() => onAddingChange(false)}
              />
            )}
          </tbody>
        </table>
      </div>
    </>
  )
}
