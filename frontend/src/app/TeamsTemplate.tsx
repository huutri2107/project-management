import { useRef, useState } from 'react'
import { apiFetch } from '../shared/api/client'
import { Icon } from '../shared/components/Icon'
import { useAsync } from '../shared/hooks/useAsync'
import { listTeams } from '../features/submissions/api/submissions'

interface Person {
  name: string
  upn: string
  team_ids: number[]
}

interface Settings {
  template: string
  default: string
  fields: string[]
  people: Person[]
}

const drawingFields: Record<string, string> = {
  drawings: 'Drawing count',
  drawing_codes: 'Drawing codes only, one per line',
  drawing_list: 'Drawing codes and names',
  indexes: 'Drawing codes and indexes for this submission',
  drawing_list_with_index: 'Drawing code, name and index together on each line',
}

function TeamMentions({ people, update, busy }: {
  people: Person[]
  update: (people: Person[]) => void
  busy: boolean
}) {
  const teams = useAsync(listTeams)
  function change(index: number, patch: Partial<Person>) {
    update(people.map((person, i) => i === index ? { ...person, ...patch } : person))
  }
  return (
    <div className="template-mentions">
      <strong>Auto-mention by team</strong>
      <small>Choose one or more teams for each group chat member. Each person appears once in {'{mentions}'}, even if several teams match.</small>
      {teams.loading && <small>Loading teams…</small>}
      {teams.error && <button type="button" onClick={teams.reload}>Retry loading teams</button>}
      {teams.data?.length === 0 && <small>Add a team in a submission first.</small>}
      {people.map((person, index) => (
        <div className="mention-person" key={index}>
          <input type="text" aria-label={'Display name ' + (index + 1)} placeholder="Display name"
            maxLength={80} value={person.name} disabled={busy}
            onChange={e => change(index, { name: e.target.value })} />
          <input type="email" aria-label={'Microsoft sign-in ' + (index + 1)} placeholder="Microsoft sign-in (name@company.com)"
            maxLength={254} value={person.upn} disabled={busy}
            onChange={e => change(index, { upn: e.target.value })} />
          <button type="button" className="small" disabled={busy}
            onClick={() => update(people.filter((_, i) => i !== index))}>Remove</button>
          <div className="mention-teams" role="group" aria-label={'Teams for ' + (person.name || 'person ' + (index + 1))}>
            {teams.data?.map(({ team_id, team_name }) => (
              <label key={team_id}>
                <input type="checkbox" checked={person.team_ids.includes(team_id)} disabled={busy}
                  onChange={e => change(index, { team_ids: e.target.checked
                    ? [...person.team_ids, team_id] : person.team_ids.filter(id => id !== team_id) })} />
                {team_name}
              </label>
            ))}
          </div>
        </div>
      ))}
      <button type="button" className="small" disabled={busy || !teams.data?.length || people.length >= 100}
        onClick={() => update([...people, { name: '', upn: '', team_ids: [] }])}>+ Add person</button>
    </div>
  )
}

export function TeamsTemplate() {
  const settings = useAsync(signal => apiFetch<Settings>('/teams-template', { signal }))
  const editor = useRef<HTMLTextAreaElement>(null)
  const [draft, setDraft] = useState<string>()
  const [people, setPeople] = useState<Person[]>([])
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [saved, setSaved] = useState(false)
  const data = settings.data
  const everyone = (draft?.split('{everyone}').length ?? 1) - 1
  const byTeam = draft?.includes('{mentions}')
  const invalidAudience = everyone > 1 || (everyone === 1 && (draft?.split('{mentions}').length ?? 1) > 2)

  function insert(field: string) {
    const input = editor.current!
    const token = '{' + field + '}'
    input.setRangeText(token, input.selectionStart, input.selectionEnd, 'end')
    setDraft(input.value)
    input.focus()
  }

  async function save() {
    if (!data || !draft?.trim() || busy || invalidAudience) return
    const unknown = draft.replace(/\{([a-z_]+)\}/g, (token, name) => data.fields.includes(name) ? '' : token)
    if (/[{}]/.test(unknown)) {
      setError('Use the field buttons to insert valid placeholders.')
      return
    }
    const contacts = draft.includes('{mentions}') ? people.map(p => ({
      ...p, name: p.name.trim(), upn: p.upn.trim().toLowerCase(),
    })) : data.people
    if (contacts.some(p => !p.name || !/^[\p{L}\p{M}\p{N} ._'’()-]+$/u.test(p.name)
      || !/^[a-z0-9._'#+-]+@[a-z0-9-]+(\.[a-z0-9-]+)+$/.test(p.upn) || !p.team_ids.length)) {
      setError('Enter a display name, Microsoft sign-in and at least one team for each person.')
      return
    }
    if (new Set(contacts.map(p => p.upn)).size !== contacts.length
      || new Set(contacts.map(p => p.name.toLowerCase())).size !== contacts.length) {
      setError('Use different names and sign-ins. For a person on several teams, select all their teams in one row.')
      return
    }
    setBusy(true)
    setError('')
    try {
      const result = await apiFetch<Pick<Settings, 'template' | 'people'>>('/teams-template', {
        method: 'PUT', json: { template: draft, people: contacts },
      })
      settings.updateData(previous => ({ ...previous, ...result }))
      setDraft(undefined)
      setSaved(true)
    } catch {
      setError('Could not save the template. Check the fields and try again.')
    } finally {
      setBusy(false)
    }
  }

  return (
    <section className="account-card teams-template">
      <header>
        <span className="account-symbol"><Icon name="send" /></span>
        <div>
          <h2>Teams Notification Template</h2>
          <p>One template for all your projects. Existing messages stay unchanged.</p>
        </div>
        {data && draft === undefined && (
          <button type="button" onClick={() => { setDraft(data.template); setPeople(data.people); setSaved(false) }}>Edit Template</button>
        )}
      </header>
      {settings.error && <button type="button" onClick={settings.reload}>Retry loading template</button>}
      {saved && <p role="status">Template saved for all your projects.</p>}
      {draft !== undefined && data && (
        <div className="template-editor">
          <small>First line is the title. Select a field to insert it at the cursor.</small>
          {['Submission', 'Drawings'].map(group => (
            <div key={group} className="template-fields" role="group" aria-label={group}>
              <strong>{group}</strong>
              {data.fields.filter(field => Boolean(drawingFields[field]) === (group === 'Drawings')).map(field => (
                <button type="button" key={field} className="small" disabled={busy}
                  title={field === 'everyone' ? 'Tag the entire group chat, including assigned people'
                    : field === 'mentions' ? 'Automatically tag people by assigned team'
                    : drawingFields[field] ?? (field === 'extra_charge_id' ? 'ID Extra charges' : undefined)}
                  onClick={() => insert(field)}>{'{' + field + '}'}</button>
              ))}
            </div>
          ))}
          <textarea ref={editor} value={draft} disabled={busy} maxLength={3000} rows={8}
            aria-label="Teams message template" onChange={event => setDraft(event.target.value)} />
          {byTeam && <TeamMentions people={people} update={setPeople} busy={busy} />}
          {invalidAudience ? (
            <div role="alert">Use each audience field only once when tagging the whole chat.</div>
          ) : everyone === 1 && (
            <div className="template-mentions">
              <strong>@Everyone</strong>
              <span>{byTeam
                ? 'The message shows the assigned names under {mentions} and one Everyone tag for the entire chat under {everyone}.'
                : 'Teams Notify sends one Everyone tag for the entire group chat without listing member names.'}</span>
              <small>Requires a createEveryone step in Power Automate using Microsoft Graph. The default Teams webhook cannot send this tag.</small>
              {byTeam && <small>For individual tags, include email or userPrincipalName in the members step to match the saved Microsoft sign-ins.</small>}
              <details>
                <summary>Workflow setup</summary>
                <p>In createEveryone, send graphMessage to the fixed group chat with the Teams action “Send a Microsoft Graph HTTP request”. Use this expression for the request body.</p>
                <code style={{ overflowWrap: 'anywhere' }}>{"json(replace(string(triggerBody()?['graphMessage']), '<GROUP_ID>', variables('GroupId')))"}</code>
                <p>Return the Graph response with id, chatId and mentions. Keep the signed URL private.</p>
              </details>
            </div>
          )}
          {(draft.includes('{note}') || draft.includes('{extra_charge_id}')) && (
            <div className="callout warning">
              This template shares {[
                draft.includes('{note}') && 'submission notes',
                draft.includes('{extra_charge_id}') && 'extra charge IDs',
              ].filter(Boolean).join(' and ')} with each project's Teams group.
            </div>
          )}
          {error && <span role="alert">{error}</span>}
          <div className="actions">
            <button type="button" disabled={busy} onClick={() => setDraft(data.default)}>Use default</button>
            <button type="button" disabled={busy} onClick={() => { setDraft(undefined); setError('') }}>Cancel</button>
            <button type="button" className="primary" disabled={busy || invalidAudience || !draft.trim() || draft.length > 3000}
              onClick={save}>Save template</button>
          </div>
        </div>
      )}
    </section>
  )
}
