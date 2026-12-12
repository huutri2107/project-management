import { useRef, useState } from 'react'
import { Link } from 'react-router'

import {
  confirmImport,
  previewImport,
  type ImportPreview,
  type ImportSummary,
} from '../api/imports'
import { ErrorMessage } from '../../../shared/components/ErrorMessage'
import { Icon } from '../../../shared/components/Icon'
import { Loading } from '../../../shared/components/Loading'
import { plural } from '../../../shared/lib/text'
import { DropZone } from '../components/DropZone'
import { Notes } from '../components/Notes'
import { Preview } from '../components/Preview'

type Step =
  | { name: 'choose' }
  | { name: 'reading'; fileName: string }
  | { name: 'preview'; file: File; preview: ImportPreview; saving: boolean }
  | { name: 'done'; result: ImportSummary }

const STEPS = ['Choose file', 'Check', 'Done']
const STEP_NUMBER: Record<Step['name'], number> = { choose: 0, reading: 0, preview: 1, done: 2 }

/** Thêm dự án từ file Planliste: chọn file → xem trước → Confirm hoặc Cancel. */
export function ImportPage() {
  const [step, setStep] = useState<Step>({ name: 'choose' })
  const [error, setError] = useState<Error>()
  const request = useRef<AbortController>(null)
  const current = STEP_NUMBER[step.name]

  function reset() {
    request.current?.abort()
    setError(undefined)
    setStep({ name: 'choose' })
  }

  async function read(selected: File) {
    request.current?.abort()
    const controller = new AbortController()
    request.current = controller
    setError(undefined)
    setStep({ name: 'reading', fileName: selected.name })
    try {
      // Giữ nội dung trong bộ nhớ: lúc xác nhận gửi đúng file đã xem trước,
      // kể cả khi file trên máy vừa bị sửa
      const file = new File([await selected.arrayBuffer()], selected.name)
      const preview = await previewImport(file, controller.signal)
      if (!controller.signal.aborted) setStep({ name: 'preview', file, preview, saving: false })
    } catch (caught) {
      if (controller.signal.aborted) return
      reset()
      setError(caught as Error)
    }
  }

  async function confirm(file: File, preview: ImportPreview) {
    setError(undefined)
    setStep({ name: 'preview', file, preview, saving: true })
    try {
      setStep({ name: 'done', result: await confirmImport(file) })
      window.scrollTo(0, 0)
    } catch (caught) {
      setError(caught as Error)
      setStep({ name: 'preview', file, preview, saving: false })
    }
  }

  return (
    <div className="import-page">
      <header>
        <Link className="back" to="/du-an">
          <Icon name="left" />
          Projects
        </Link>
        <h1>Add project</h1>
        <ol className="steps">
          {STEPS.map((label, position) => (
            <li
              key={label}
              className={position < current ? 'done' : undefined}
              aria-current={position === current ? 'step' : undefined}
            >
              <b>{position < current ? <Icon name="check" /> : position + 1}</b>
              {label}
            </li>
          ))}
        </ol>
      </header>

      {error && <ErrorMessage error={error} />}

      {step.name === 'choose' && (
        <>
          <DropZone onFile={read} onReject={(message) => setError(new Error(message))} />
          <p className="import-help">
            The app reads the <b>DOCUMENTLIST</b> sheet: Projekt ID, the drawing list and the
            submissions already recorded. You can check everything before it is saved.
          </p>
        </>
      )}

      {step.name === 'reading' && (
        <div className="reading panel">
          <Loading label={`Reading ${step.fileName}…`} />
          <button type="button" onClick={reset}>
            Cancel
          </button>
        </div>
      )}

      {step.name === 'preview' && (
        <Preview
          preview={step.preview}
          saving={step.saving}
          onConfirm={() => confirm(step.file, step.preview)}
          onCancel={reset}
        />
      )}

      {step.name === 'done' && <Done result={step.result} onAgain={reset} />}
    </div>
  )
}

function Done({ result, onAgain }: { result: ImportSummary; onAgain: () => void }) {
  const query = `du-an=${encodeURIComponent(result.project_id)}`
  return (
    <>
      <section className="done-panel panel" role="status">
        <Icon name="check" />
        <h2>Project {result.project_id} added</h2>
        <p>
          {plural(result.drawing_count, 'drawing')}, {plural(result.submission_count, 'submission')} (
          {result.item_count} drawing entries sent).
        </p>
        <div className="actions">
          <Link className="btn primary" to={`/?${query}`}>
            Open timeline
          </Link>
          <Link className="btn" to={`/lan-gui?${query}`}>
            View submissions
          </Link>
          <Link className="btn" to={`/ban-ve?${query}`}>
            View drawings
          </Link>
          <button type="button" className="ghost" onClick={onAgain}>
            Add another project
          </button>
        </div>
      </section>
      <Notes summary={result} />
    </>
  )
}
