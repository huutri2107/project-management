import { useRef, useState } from 'react'
import { apiFetch } from '../../../shared/api/client'
import { Drawer } from '../../../shared/components/Drawer'
import { ErrorMessage } from '../../../shared/components/ErrorMessage'
import { Icon } from '../../../shared/components/Icon'

type Drawing = {drawing_code: string; drawing_name: string | null; section: string | null}
type Old = Drawing & {id: number; sent: boolean}
type Change = Drawing & {excel_row: number; previous: Old | null; auto_new: boolean; matched_by_history: boolean}
type Preview = {
  latest: number | null
  file_number: number | null
  verified: boolean
  warnings: string[]
  version: string
  changes: Change[]
  missing: Old[]
  count: number
  reordered: boolean
  old_sections: string[]
  sections: string[]
}
type Matches = Record<number, number>
type Saved = {count: number; removed: number}
type Props = {projectId: string; latest?: number; onChanged: () => void}

export function UpdatePlanliste({projectId, latest, onChanged}: Props) {
  const [open, setOpen] = useState(false)
  return <>
    <button type="button" onClick={() => setOpen(true)}>
      <Icon name="upload" /> Update Planliste
    </button>
    {open && <UpdatePanel key={projectId} projectId={projectId} latest={latest} onChanged={onChanged} close={() => setOpen(false)} />}
  </>
}

function UpdatePanel({projectId, latest, onChanged, close}: Props & {close: () => void}) {
  const path = '/projects/' + encodeURIComponent(projectId)
  const picker = useRef<HTMLInputElement>(null)
  const [busy, setBusy] = useState('')
  const [error, setError] = useState<Error>()
  const [review, setReview] = useState<{file: File; preview: Preview}>()
  const [choices, setChoices] = useState<Matches>({})
  const [start, setStart] = useState(0)
  const [accept, setAccept] = useState(false)
  const [confirmRemoval, setConfirmRemoval] = useState(false)
  const [done, setDone] = useState<Saved>()
  const preview = review?.preview
  const needsReview = !!preview?.warnings.length && !accept
  const unknown = preview?.changes.filter(d => !d.previous && !d.auto_new) ?? []
  const pending = unknown.filter(d => choices[d.excel_row] === undefined)
  const submitted = preview?.missing.filter(d => d.sent) ?? []
  const used = new Set(Object.values(choices))
  const missing = preview?.missing.filter(d => !used.has(d.id)) ?? []
  const unresolved = missing.filter(d => d.sent)
  const removals = missing.filter(d => !d.sent)
  const additions = preview?.changes.filter(d => d.auto_new && choices[d.excel_row] == null) ?? []
  const blocked = needsReview || pending.length > 0 || unresolved.length > 0 || (removals.length > 0 && !confirmRemoval)
  const oldById = new Map(preview?.missing.map(d => [d.id, d]))
  const pageSize = 10
  const sectionsChanged = preview && JSON.stringify(preview.sections) !== JSON.stringify(preview.old_sections)
  const changed = preview && (preview.changes.length > 0 || preview.missing.length > 0 || preview.reordered || sectionsChanged)
  const added = additions.length

  function match(next: Matches) {
    setConfirmRemoval(false)
    setChoices(next)
  }

  async function run(label: string, action: () => Promise<void>) {
    if (busy) return
    setBusy(label)
    setError(undefined)
    try { await action() }
    catch (err) { setError(err as Error) }
    finally { setBusy('') }
  }

  async function check(file: File) {
    setReview(undefined)
    setAccept(false)
    const body = new FormData()
    body.append('file', file)
    const data = await apiFetch<Preview>(path + '/drawing-update/preview', {method: 'POST', body})
    match({})
    setStart(0)
    setReview({file, preview: data})
  }

  async function apply() {
    if (!review || blocked) return
    const body = new FormData()
    body.append('file', review.file)
    body.append('version', review.preview.version)
    body.append('matches', JSON.stringify(choices))
    body.append('remove', JSON.stringify(removals.map(d => d.id)))
    body.append('accept', String(accept))
    const saved = await apiFetch<Saved>(path + '/drawing-update/confirm', {method: 'POST', body})
    setDone(saved)
    onChanged()
  }

  return (
    <Drawer title="Update Planliste" eyebrow={projectId} onClose={() => { if (!busy) close() }}
      closeOnBackdrop={!review} footer={<>
        {busy && <span role="status">{busy}</span>}
        <button type="button" disabled={!!busy} onClick={close}>{done ? 'Done' : 'Cancel'}</button>
        {!done && preview && <button type="button" className="primary" onClick={() => run('Saving…', apply)}
          disabled={!!busy || !changed || blocked}>Apply changes</button>}
      </>}>
      {done ? <div className="callout success" role="status">
        Updated · {done.count} drawings · {done.removed} removed. All submissions preserved.
      </div> : <div className="register-update">
        <section>
          <h3>{latest ? 'Latest submission #' + latest : 'Project Planliste'}</h3>
          {latest && <strong>{projectId}_Planliste_{String(latest).padStart(3, '0')}</strong>}
          <p>Choose your edited {latest ? 'submission' : 'project'} Excel file. On DOCUMENTLIST, edit names in A and codes in C. Move entire rows and insert blank rows for new drawings.</p>
          <p>Renaming a drawing updates its code and name in all past submissions. Keep the full drawing list in Excel.</p>
          <input type="file" ref={picker} hidden accept=".xlsx,.xlsm" onChange={e => {
            const file = e.target.files?.[0]
            e.target.value = ''
            if (file) void run('Checking Excel…', () => check(file))
          }} />
          <button className="primary" type="button" disabled={!!busy} onClick={() => picker.current?.click()}>
            <Icon name="upload" /> {review ? 'Choose another file' : 'Choose edited Excel'}
          </button>
          {review && <small>{review.file.name}</small>}
        </section>
        {error && <ErrorMessage error={error} />}
        {preview && <section aria-live="polite">
          <h3>{preview.latest ? 'Compared with submission #' + preview.latest : 'Review changes'}</h3>
          {preview.verified
            ? <p>Verified export · #{preview.file_number}. Unedited fields keep their current app values.</p>
            : <p>Excel · {preview.file_number ? 'Submission #' + preview.file_number : 'No submission number'}</p>}
          {preview.warnings.length > 0 && <div className="register-conflict">
            {preview.warnings.map(message => <p key={message}>{message}</p>)}
            {changed && <label><input type="checkbox" checked={accept} onChange={e => setAccept(e.target.checked)} />
              Use the reviewed Excel changes for these conflicts
            </label>}
          </div>}
          <p>{preview.count} drawings in Excel · {added} new · {preview.changes.length - added - pending.length} updated · {removals.length} to remove
            {unresolved.length > 0 && <> · {unresolved.length} awaiting replacement</>}</p>
          {!changed && <p>No changes to apply.</p>}
          {preview.reordered && <p>Drawing order will follow Excel.</p>}
          {sectionsChanged && <details><summary>Group changes</summary>
            <p>App · {preview.old_sections.join(' / ') || '—'}</p>
            <p>Excel · {preview.sections.join(' / ') || '—'}</p>
          </details>}
          {unknown.length > 0 && <>
            <p>{unknown.length > submitted.length
              ? 'More rows have submission history than available drawings. Check for copied submission marks or missing codes in Excel.'
              : 'Submission history could not uniquely identify these drawings. Select the previous drawing for each row.'}</p>
            {unknown.length > pageSize && <div className="actions">
              <button type="button" disabled={!start} onClick={() => setStart(start - pageSize)}>Previous</button>
              <span>{start + 1}–{Math.min(start + pageSize, unknown.length)} of {unknown.length}</span>
              <button type="button" disabled={start + pageSize >= unknown.length} onClick={() => setStart(start + pageSize)}>Next</button>
            </div>}
            {unknown.slice(start, start + pageSize).map(d => <label className="field" key={d.excel_row}>
              <span>Row {d.excel_row} · {d.drawing_code} · {d.drawing_name}</span>
              {submitted.length > 0 && <select value={choices[d.excel_row] ?? ''}
                onChange={e => {
                  const next = {...choices}
                  if (e.target.value) next[d.excel_row] = Number(e.target.value)
                  else delete next[d.excel_row]
                  match(next)
                }}>
                <option value="">Match previous drawing…</option>
                {submitted.map(old => <option value={old.id} key={old.id}
                  disabled={used.has(old.id) && choices[d.excel_row] !== old.id}>
                  {old.drawing_code} · {old.drawing_name}
                </option>)}
              </select>}
            </label>)}
          </>}
          {unresolved.length > 0 && <div className="register-conflict">
            <strong>Submitted drawings missing from Excel</strong>
            <p>{additions.length || unknown.length
              ? 'Match each drawing to its replacement to keep its submissions, or restore the original row in Excel.'
              : 'No unmatched Excel rows are available. Restore the missing rows in Excel before applying changes.'}</p>
            {unresolved.map(old => <label key={old.id} className="field">
              <span>{old.drawing_code} · {old.drawing_name}</span>
              {additions.length > 0 && <select value="" onChange={e => match({...choices, [Number(e.target.value)]: old.id})}>
                <option disabled value="">Choose a replacement from new rows…</option>
                {additions.map(d => <option key={d.excel_row} value={d.excel_row}>
                  Row {d.excel_row} · {d.drawing_code} · {d.drawing_name}
                </option>)}
              </select>}
            </label>)}
          </div>}
          {removals.length > 0 && <div className="register-conflict">
            <strong>Not submitted · missing from Excel ({removals.length})</strong>
            {removals.map(d => <p key={d.id}>{d.drawing_code} · {d.drawing_name}</p>)}
            <label><input type="checkbox" checked={confirmRemoval} onChange={e => setConfirmRemoval(e.target.checked)} />
              Remove these drawings from the project
            </label>
          </div>}
          {preview.changes.map(d => {
            const old = d.previous ?? oldById.get(choices[d.excel_row] ?? -1)
            if (!old && !d.auto_new && choices[d.excel_row] === undefined) return null
            return <div className="register-diff" key={d.excel_row}>
              <small>Row {d.excel_row} · {old ? old.sent ? 'Update · Submitted' : 'Update' : 'New drawing'}
                {d.matched_by_history && ' · Matched by submission history'}</small>
              {old && <span>{old.drawing_code} · {old.drawing_name} · {old.section}</span>}
              <strong>{d.drawing_code} · {d.drawing_name} · {d.section}</strong>
              {d.auto_new && old && <button type="button" className="small" onClick={() => {
                const next = {...choices}
                delete next[d.excel_row]
                match(next)
              }}>Undo replacement</button>}
            </div>
          })}
        </section>}
      </div>}
    </Drawer>
  )
}
