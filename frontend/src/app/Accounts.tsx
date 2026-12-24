import { createContext, useContext, useEffect, useId, useRef, useState, type FormEvent, type ReactNode } from 'react'
import { Navigate, useLocation } from 'react-router'

import { apiFetch, bindSession } from '../shared/api/client'
import { ErrorMessage } from '../shared/components/ErrorMessage'
import { Icon, type IconName } from '../shared/components/Icon'
import { Loading } from '../shared/components/Loading'
import { ProjectSiteIcon } from '../shared/components/ProjectSiteIcon'
import { useAsync } from '../shared/hooks/useAsync'
import { WorkspacePrefix } from '../shared/hooks/useWorkspaceKey'
import './accounts.css'
import { TeamsTemplate } from './TeamsTemplate'

interface User {
  username: string
  user_id: string
  is_admin: boolean
  session_id: string
  expires_at: number
}
interface Session { user: User | null; setup: boolean; local_setup: boolean }
interface Member { user_id: string; username: string; active: boolean }

const SignedIn = createContext<User | null>(null)

export function useSignedInUser() {
  const user = useContext(SignedIn)
  if (!user) throw new Error('A signed-in account is required.')
  return user
}

const getSession = (signal?: AbortSignal) => apiFetch<Session>('/auth/session', { signal })

function finishSessionChange() {
  if ('BroadcastChannel' in window) {
    const channel = new BroadcastChannel('pm-session')
    channel.postMessage('changed')
    channel.close()
  }
  window.location.replace('/login')
}

export function AccountGate({ children }: { children: ReactNode }) {
  const { pathname } = useLocation()
  const { data, error, reload } = useAsync(async signal => {
    const result = await getSession(signal)
    if (!signal.aborted) bindSession(result.user?.session_id)
    return result
  })
  const user = data?.user
  useEffect(() => {
    const redirect = () => window.location.replace('/login')
    const channel = 'BroadcastChannel' in window ? new BroadcastChannel('pm-session') : null
    if (channel) channel.onmessage = redirect
    const timeout = user ? window.setTimeout(redirect, Math.max(1000, user.expires_at * 1000 - Date.now() + 1000)) : undefined
    const refresh = () => {
      if (document.hidden) return
      getSession().then(result => {
        if (result.user?.session_id !== user?.session_id || result.setup !== data?.setup) redirect()
      }).catch(() => {})
    }
    if (data) window.addEventListener('focus', refresh)
    return () => {
      channel?.close()
      window.clearTimeout(timeout)
      window.removeEventListener('focus', refresh)
    }
  }, [data, user])

  if (error) return <main className="login-page"><ErrorMessage error={error} onRetry={reload} /></main>
  if (!data) return <main className="login-page"><Loading /></main>
  if (!user) return pathname === '/login' ? <Login setup={data.setup} localSetup={data.local_setup} /> : <Navigate to="/login" replace />
  return (
    <SignedIn.Provider value={user}>
      <WorkspacePrefix.Provider value={user.is_admin ? '' : `user:${user.user_id}:`}>
        {children}
      </WorkspacePrefix.Provider>
    </SignedIn.Provider>
  )
}

function Username({ placeholder }: { placeholder: string }) {
  return (
    <label className="field">
      <span>Username</span>
      <span className="account-input">
        <Icon name="account" />
        <input name="username" required autoComplete="username" minLength={3} maxLength={80}
          placeholder={placeholder} pattern={'[A-Za-z0-9_.@\\-]{3,80}'} title="3–80 letters, numbers, or . _ @ -" />
      </span>
    </label>
  )
}

const MIN_SECRET_LENGTH = 8

function Password({ label, current = false, placeholder }: { label: string; current?: boolean; placeholder: string }) {
  return (
    <SecretField label={label} name={current ? 'current' : 'password'} placeholder={placeholder}
      icon="lock"
      autoComplete={current ? 'current-password' : 'new-password'}>
      {!current && <small>Use at least {MIN_SECRET_LENGTH} characters.</small>}
    </SecretField>
  )
}

interface SecretFieldProps {
  label: string
  icon: IconName
  placeholder?: string
  name: string
  autoComplete: string
  children?: ReactNode
}

function SecretField({ label, children, icon, ...inputProps }: SecretFieldProps) {
  const id = useId()
  const [visible, setVisible] = useState(false)
  const action = `${visible ? 'Hide' : 'Show'} ${label.toLowerCase()}`
  return (
    <div className="field">
      <span><label htmlFor={id}>{label}</label></span>
      <div className="account-input password-input">
        <Icon name={icon} />
        <input id={id} type={visible ? 'text' : 'password'} {...inputProps} required
          minLength={MIN_SECRET_LENGTH} maxLength={128}
          spellCheck={false} autoCapitalize="none" autoCorrect="off" />
        <button type="button" className="ghost icon-button" title={action} aria-label={action}
          aria-controls={id} onMouseDown={event => event.preventDefault()} onClick={() => setVisible(value => !value)}>
          <Icon name={visible ? 'eyeOff' : 'eye'} />
        </button>
      </div>
      {children}
    </div>
  )
}

function useAction() {
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [message, setMessage] = useState('')
  async function run(action: () => Promise<string | void>) {
    if (busy) return
    setBusy(true)
    setError('')
    setMessage('')
    try {
      setMessage(await action() || '')
    } catch (err) {
      setError((err as Error).message)
    } finally {
      setBusy(false)
    }
  }
  const feedback = error ? <ErrorMessage error={error} /> : message ? <p role="status">{message}</p> : null
  return { busy, feedback, run }
}

function Login({ setup, localSetup }: { setup: boolean; localSetup: boolean }) {
  const { busy, feedback, run } = useAction()
  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const form = new FormData(event.currentTarget)
    void run(async () => {
      await apiFetch(setup ? '/auth/setup' : '/auth/login', {
        method: 'POST',
        json: {
          username: form.get('username'),
          password: form.get(setup ? 'password' : 'current'),
          setup_key: setup ? form.get('setup_key') : undefined,
        },
      })
      finishSessionChange()
    })
  }
  return (
    <main className="login-page">
      <div className="login-panel">
        <div className="login-art">
          <div className="account-brand"><ProjectSiteIcon className="account-logo" /> Project Management</div>
        </div>
        <form className="login-form" onSubmit={submit}>
          <header>
            <h1>{setup ? 'Set up administrator' : 'Welcome back'}</h1>
            <p>{setup ? 'Your existing projects will belong to this account.' : 'Sign in to your project workspace.'}</p>
          </header>
          {setup && (
            <SecretField label="Setup code" name="setup_key" autoComplete="off"
              icon="key" placeholder={localSetup ? 'Create a setup code' : 'Enter your setup code'}>
              {localSetup && <small>Choose at least {MIN_SECRET_LENGTH} characters. Used only for setup.</small>}
            </SecretField>
          )}
          <Username placeholder={setup ? 'Choose a username' : 'Enter your username'} />
          <Password label="Password" current={!setup} placeholder={setup ? 'Create a password' : 'Enter your password'} />
          {feedback}
          <button className="primary" disabled={busy}>
            {setup ? 'Create administrator' : 'Sign in'}
            {busy ? <span className="spinner" /> : <Icon name="arrowRight" />}
          </button>
        </form>
      </div>
    </main>
  )
}

function SignOut() {
  const { busy, feedback, run } = useAction()
  return (
    <>
      <button type="button" className="account-signout"
        disabled={busy} onClick={() => run(async () => {
          await apiFetch('/auth/logout', { method: 'POST' })
          finishSessionChange()
        })}>
        {busy ? <span className="spinner" /> : <Icon name="logout" />} Sign out
      </button>
      {feedback}
    </>
  )
}

function Avatar({ username }: { username: string }) {
  const parts = username.split(/[._@-]+/).filter(Boolean)
  const initials = parts.length > 1 ? parts[0][0] + parts[1][0] : username.slice(0, 2)
  return <span className="account-avatar" aria-hidden="true">{initials.toUpperCase()}</span>
}

function DeleteMemberDialog({ member, onClose, onDeleted }: {
  member: Member
  onClose: () => void
  onDeleted: (filesDeleted: boolean) => void
}) {
  const dialog = useRef<HTMLDialogElement>(null)
  const [typed, setTyped] = useState('')
  const { busy, feedback, run } = useAction()

  useEffect(() => {
    const element = dialog.current!
    element.showModal()
    return () => element.close()
  }, [])

  function remove(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (typed !== member.username) return
    void run(async () => {
      const result = await apiFetch<{ files_deleted: boolean }>(`/auth/users/${member.user_id}`, {
        method: 'DELETE', json: { username: typed },
      })
      onDeleted(result.files_deleted)
    })
  }

  return (
    <dialog ref={dialog} className="delete-member" aria-labelledby="delete-member-title"
      aria-describedby="delete-member-details" onCancel={event => {
        event.preventDefault()
        if (!busy) onClose()
      }}>
      <form onSubmit={remove}>
        <h2 id="delete-member-title">Delete {member.username}?</h2>
        <p id="delete-member-details">
          This permanently deletes the account and all its projects, drawings, submissions and uploaded files.
          The user will be signed out on every device. This cannot be undone.
        </p>
        <label className="field">
          <span>Type <b>{member.username}</b> to confirm</span>
          <input autoFocus required autoComplete="off" autoCapitalize="none" spellCheck={false}
            value={typed} onChange={event => setTyped(event.target.value)} disabled={busy} />
        </label>
        {feedback}
        <footer>
          <button type="button" disabled={busy} onClick={onClose}>Cancel</button>
          <button type="submit" className="danger" disabled={busy || typed !== member.username}>
            {busy ? <span className="spinner" /> : <Icon name="trash" />} Delete permanently
          </button>
        </footer>
      </form>
    </dialog>
  )
}

function Members() {
  const users = useAsync(signal => apiFetch<Member[]>('/auth/users', { signal }))
  const { busy, feedback, run } = useAction()
  const access = useAction()
  const [deleting, setDeleting] = useState<Member | null>(null)
  const [cleanupPending, setCleanupPending] = useState(false)
  const actionsDisabled = busy || access.busy || users.loading
  function create(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const form = event.currentTarget
    const json = Object.fromEntries(new FormData(form))
    void run(async () => {
      const result = await apiFetch<Member>('/auth/users', { method: 'POST', json })
      form.reset()
      users.reload()
      return `Account created for ${result.username}.`
    })
  }
  return (
    <>
      <form className="account-card account-create" onSubmit={create}>
        <header>
          <span className="account-symbol"><Icon name="userPlus" /></span>
          <div>
            <h2>New user</h2>
            <p>Each user starts with a private workspace.</p>
          </div>
        </header>
        <Username placeholder="Choose a username" />
        <Password label="Initial password" placeholder="Set an initial password" />
        {feedback}
        <button className="primary" disabled={busy || access.busy}><Icon name="plus" /> Create user</button>
      </form>
      <section className="account-card account-directory" aria-labelledby="manage-users">
        <header>
          <Icon name="users" />
          <h2 id="manage-users">Manage users</h2>
          {users.data && <span className="account-count">{users.data.length}</span>}
        </header>
        {access.feedback}
        {cleanupPending && <ErrorMessage error="The account and its projects were deleted, but some files remain. File removal will retry when the server restarts." />}
        {users.error && <ErrorMessage error={users.error} onRetry={users.reload} />}
        {users.loading && !users.data && <Loading />}
        {users.data?.length === 0 && <p>No users yet. Create a user above to get started.</p>}
        <ul aria-busy={users.loading}>
          {users.data?.map(member => (
            <li key={member.user_id} className="account-member">
              <Avatar username={member.username} />
              <strong>{member.username}</strong>
              <span className={member.active ? 'member-status active' : 'member-status'}>
                {member.active ? 'Active' : 'Disabled'}
              </span>
              <div className="member-actions">
                <button type="button" className="small" disabled={actionsDisabled}
                  aria-label={`${member.active ? 'Disable' : 'Enable'} ${member.username}`}
                  onClick={() => access.run(async () => {
                    await apiFetch(`/auth/users/${member.user_id}`, {
                      method: 'PATCH', json: { active: !member.active },
                    })
                    users.reload()
                  })}>
                  {member.active ? 'Disable' : 'Enable'}
                </button>
                <button type="button" className="small danger" disabled={actionsDisabled}
                  aria-label={`Delete ${member.username}`} onClick={() => setDeleting(member)}>
                  <Icon name="trash" /> Delete
                </button>
              </div>
            </li>
          ))}
        </ul>
        {deleting && <DeleteMemberDialog member={deleting} onClose={() => setDeleting(null)}
          onDeleted={filesDeleted => {
            users.updateData(list => list.filter(member => member.user_id !== deleting.user_id))
            if (!filesDeleted) setCleanupPending(true)
            setDeleting(null)
          }} />}
      </section>
    </>
  )
}

export function AccountPage() {
  const user = useSignedInUser()
  const { busy, feedback, run } = useAction()
  function change(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const json = Object.fromEntries(new FormData(event.currentTarget))
    void run(async () => {
      await apiFetch('/auth/password', { method: 'POST', json })
      finishSessionChange()
    })
  }
  return (
    <div className={user.is_admin ? 'account-page' : 'account-page personal'}>
      <h1>Account</h1>
      <header className="account-profile">
        <Avatar username={user.username} />
        <div className="account-identity">
          <h2>{user.username}</h2>
          <span><Icon name={user.is_admin ? 'shield' : 'account'} /> {user.is_admin ? 'Administrator' : 'Member'}</span>
        </div>
        <SignOut />
      </header>
      <div className="account-columns">
        <form className="account-card" onSubmit={change}>
          <header>
            <span className="account-symbol"><Icon name="key" /></span>
            <div>
              <h2>Password &amp; security</h2>
              <p>Changing your password signs you out on other devices.</p>
            </div>
          </header>
          <Password label="Current password" current placeholder="Enter your current password" />
          <Password label="New password" placeholder="Choose a new password" />
          {feedback}
          <button disabled={busy}><Icon name="lock" /> Change password</button>
        </form>
        {user.is_admin && <Members />}
        <TeamsTemplate />
      </div>
    </div>
  )
}
