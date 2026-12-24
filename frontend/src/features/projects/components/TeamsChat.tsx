import { useRef, useState, type FormEvent } from 'react'

import { Icon } from '../../../shared/components/Icon'
import { getProjectChat, setProjectChat, type ProjectChat } from '../api/projects'

export function TeamsChat({ projectId }: { projectId: string }) {
  const dialog = useRef<HTMLDialogElement>(null)
  const [group, setGroup] = useState<ProjectChat | null>()
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [replacing, setReplacing] = useState(false)

  async function open() {
    setGroup(undefined)
    setError('')
    setReplacing(false)
    dialog.current?.showModal()
    setBusy(true)
    try {
      setGroup(await getProjectChat(projectId))
    } catch {
      setError('Could not load Teams settings. Close and try again.')
    } finally {
      setBusy(false)
    }
  }

  async function save(e: FormEvent<HTMLFormElement>) {
    e.preventDefault()
    if (busy) return
    const form = e.currentTarget
    const values = new FormData(form)
    const disconnect = group && !replacing
    setBusy(true)
    setError('')
    try {
      const updated = await setProjectChat(projectId, disconnect ? null : {
        name: String(values.get('name')).trim(), webhook: String(values.get('webhook')).trim(),
      })
      form.reset()
      setGroup(updated || null)
      setReplacing(false)
      if (!updated) dialog.current?.close()
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Could not save Teams settings.')
    } finally {
      setBusy(false)
    }
  }

  return (
    <>
      <button type="button" className="small" onClick={open} title={`Microsoft Teams group chat for ${projectId}`} disabled={busy}>
        <Icon name="users" /> Microsoft Teams
      </button>
      <dialog ref={dialog} className="estimate-dialog teams-dialog" aria-label="Teams group chat"
        onCancel={e => { if (busy) e.preventDefault() }}
        onClose={() => dialog.current?.querySelector('form')?.reset()}>
        <form onSubmit={save} autoComplete="off">
          <header>
            <h2>Teams group chat</h2>
            <p>{projectId}</p>
          </header>
          {group === undefined ? (busy && <p role="status">Loading…</p>) : group && !replacing ? (
            <>
              <div className="chat-summary" role="status">
                <strong>Connected · {group.chat_name}</strong>
                {group.last_attempt ? (
                  <small className={group.accepted ? '' : 'failed'}>
                    {group.accepted ? 'Last request accepted by Workflows' : 'Last request failed. Check the workflow.'}
                    {' · '}{new Date(group.last_attempt).toLocaleString()}
                  </small>
                ) : <small>No notifications attempted yet.</small>}
              </div>
              <p>Teams Notify posts to this group. Change the shared template in Account. Saving a submission alone is silent.</p>
            </>
          ) : (
            <>
              <p>In Microsoft Teams, open Workflows and choose <b>Send webhook alerts to a chat</b>. Select the shared group for all teams on this project, save and copy the webhook URL.</p>
              <label className="field">
                <span>Group chat name</span>
                <input name="name" required maxLength={100} placeholder="Display name in this app" />
              </label>
              <label className="field">
                <span>Workflow webhook URL</span>
                <input name="webhook" type="password" autoComplete="new-password" spellCheck={false}
                  placeholder="https://…environment.api.powerplatform.com/…" required maxLength={4096} />
                <small>The URL determines where messages go. Keep it private.</small>
              </label>
              <p className="chat-summary">Teams Notify uses your template in Account. Notes are shared only if you add the note field. Changing the group resets notification history for this project.</p>
            </>
          )}
          {error && <p role="alert">{error}</p>}
          <div className="actions">
            <button type="button" disabled={busy} onClick={() => dialog.current?.close()}>Close</button>
            {group && !replacing && (
              <button type="button" disabled={busy} onClick={() => { setReplacing(true); setError('') }}>
                Change chat
              </button>
            )}
            {group !== undefined && (
              <button type="submit" disabled={busy} className={group && !replacing ? 'danger' : 'primary'}>
                {busy ? 'Saving…' : group && !replacing ? 'Disconnect' : 'Save and enable'}
              </button>
            )}
          </div>
        </form>
      </dialog>
    </>
  )
}
