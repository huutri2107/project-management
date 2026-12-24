import { useRef, useState } from 'react'

import { ApiError } from '../../../shared/api/client'
import { Icon } from '../../../shared/components/Icon'
import { useAsync } from '../../../shared/hooks/useAsync'
import { getProjectChat } from '../../projects'
import { getTeamsMessage, notifyTeams, type Submission, type TeamsAction } from '../api/submissions'

type Attempt = {
  chatId: string
  state: 'sending' | 'accepted' | 'failed'
  operation: TeamsAction['operation'] | 'create'
  error?: string
}

export function useTeamsNotify() {
  const [attempts, setAttempts] = useState<Record<number, Attempt>>({})
  const pending = useRef(new Set<number>())

  async function send(id: number, chatId: string, change?: TeamsAction) {
    if (pending.current.has(id)) return false
    pending.current.add(id)
    const operation = change?.operation ?? 'create'
    const record = (state: Attempt['state'], error?: string) =>
      setAttempts(previous => ({ ...previous, [id]: { chatId, operation, state, error } }))
    record('sending')
    try {
      await notifyTeams(id, chatId, change)
      record('accepted')
      return true
    } catch (error) {
      record('failed', error instanceof ApiError && error.status
        ? error.message : 'Delivery unconfirmed. Check the Teams chat before retrying.')
      return false
    } finally {
      pending.current.delete(id)
    }
  }

  return { attempts, send }
}

interface Props {
  submission: Submission
  notifications: ReturnType<typeof useTeamsNotify>
}

const results = {
  create: 'Accepted by Workflows',
  update: 'Update accepted by Workflows as a new message', track: 'Tracking future changes. No message sent.',
}

export function TeamsNotify({ submission, notifications }: Props) {
  const { project_id, submission_id } = submission
  const chat = useAsync(signal => getProjectChat(project_id, signal), [project_id])
  if (chat.error) return (
    <div className="teams-message">
      <div className="chat-notify">Teams settings unavailable.
        <button type="button" onClick={chat.reload}>Retry</button>
      </div>
    </div>
  )
  if (!chat.data) return (
    <div className="teams-message">
      <div className="chat-notify" title={chat.loading ? 'Checking Teams…' : 'Connect a group in Project Dashboard → Teams.'}>
        <button type="button" disabled><Icon name="send" /> Teams Notify</button>
      </div>
    </div>
  )
  return <MessageControls key={[chat.data.chat_id, submission_id, ...submission.team_ids].join(':')} id={submission_id} notifications={notifications}
    chatId={chat.data.chat_id} name={chat.data.chat_name} />
}

function MessageControls({ id, notifications, chatId, name }: {
  id: number; notifications: Props['notifications']; chatId: string; name: string
}) {
  const last = notifications.attempts[id]
  const attempt = last?.chatId === chatId ? last : undefined
  const sending = attempt?.state === 'sending'
  const message = useAsync(async signal => sending ? undefined : getTeamsMessage(id, chatId, signal),
    [id, chatId, sending, attempt?.state])
  const [expanded, setExpanded] = useState(false)
  const [copyStatus, setCopyStatus] = useState('')
  const data = message.data
  const busy = sending || message.loading
  const sent = Boolean(data?.version)
  const tooLong = (data?.changes?.length ?? 0) > 5000
  const updateHint = data?.changes === null ? 'Start tracking in message options'
    : !data?.changes ? 'No changes since the last notification'
    : tooLong ? 'Update exceeds 5,000 characters. Copy the update from message options.'
    : 'Post a new Teams message. New and changed values appear in red.'

  function update() {
    if (busy || !data?.version || !data.changes || tooLong) return
    setExpanded(false)
    void notifications.send(id, chatId, { operation: 'update', version: data.version, text: data.changes })
  }

  async function copyUpdate() {
    if (!data?.changes) return
    try {
      if (typeof ClipboardItem === 'undefined') {
        await navigator.clipboard.writeText(data.changes)
      } else {
        const html = data.update_parts.map(part => {
          const span = document.createElement('span')
          span.textContent = part.text
          if (part.changed) span.style.color = 'red'
          return span.outerHTML.replaceAll('\n', '<br>')
        }).join('')
        await navigator.clipboard.write([new ClipboardItem({
          'text/plain': new Blob([data.changes], { type: 'text/plain' }),
          'text/html': new Blob([html], { type: 'text/html' }),
        })])
      }
      setCopyStatus('Update copied. No message sent. Add any Teams tags manually.')
    } catch {
      setCopyStatus('Select the update above to copy it manually.')
    }
  }

  return (
    <section className="teams-message" aria-label="Teams notification">
      <div className="chat-notify">
        {sending ? <span role="status">Working…</span> : message.error ? (
          <button type="button" onClick={message.reload}>Reload Teams message</button>
        ) : (sent ? (
          <div className="teams-update" title={updateHint}>
            <button type="button" disabled={busy || !data?.changes || tooLong} onClick={update}>
              Update Message
            </button>
            {data?.changes !== '' && <button type="button" title="Message options" aria-label="Message options" aria-expanded={expanded}
              disabled={busy} onClick={() => { setCopyStatus(''); setExpanded(!expanded) }}>▾</button>}
          </div>
        ) : (
          <button type="button" title={`Notify ${name}`} disabled={busy || !data} onClick={() => notifications.send(id, chatId)}>
            <Icon name="send" /> Teams Notify
          </button>
        ))}
        <strong title={name}>{name}</strong>
        {!sent && data?.mentions && <span className="teams-tags">{data.mentions}</span>}
        {sent && data?.changes && data.update_mentions && <span className="teams-tags">{data.update_mentions}</span>}
      </div>
      {attempt?.error && <p role="alert">{attempt.error}</p>}
      {attempt?.state === 'accepted' && !data?.changes && <p role="status">{results[attempt.operation]}</p>}
      {sent && data?.changes === null && !busy &&
        <small>Earlier message. Choose ▾ → Track from now before your next edit.</small>}
      {sent && tooLong && <small>{updateHint}</small>}
      {expanded && data && data.changes !== '' && (
        <div className="teams-options">
          {data.version && data.changes === null && (
            <div className="teams-change-summary">
              <span>Use this saved submission as the starting point. Only later changes will be tracked.</span>
              <button type="button" disabled={busy} onClick={() => {
                if (!data.version) return
                setExpanded(false)
                void notifications.send(id, chatId, { operation: 'track', version: data.version })
              }}>Track from now</button>
            </div>
          )}
          {data.changes && (
            <div className="teams-change-summary">
              <strong>New Teams message · Changes in red</strong>
              <div>{data.update_parts.map((part, i) => (
                <span key={i} className={part.changed ? 'teams-changed' : undefined}>{part.text}</span>
              ))}</div>
              <button type="button" className="small" onClick={copyUpdate}><Icon name="copy" /> Copy update</button>
              {copyStatus && <small role="status">{copyStatus}</small>}
            </div>
          )}
          {!data.share_note && <small>This message template does not share notes.</small>}
        </div>
      )}
    </section>
  )
}
