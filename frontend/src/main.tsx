import { createRoot } from 'react-dom/client'
import { createBrowserRouter, RouterProvider, Link, NavLink, useBlocker, useLocation, useNavigate } from 'react-router'
import { useCallback, useEffect, useRef, useState, useSyncExternalStore } from 'react'
import { QueryClient, QueryClientProvider, useQueryClient } from '@tanstack/react-query'
import { AccountFrame, AuthForm, Entry, Settings, announceAccountChange, useSession } from './auth'
import { api, resetCsrf } from './api'
import { DraftController } from './notes/draft'
import { saveNote } from './notes/api'
import { CopyDraft } from './notes/Editor'
import { NotesWorkspace } from './notes/Workspace'
import './style.css'

const views = [['notes', 'All notes'], ['favourites', 'Favourites'], ['folders', 'Folders'], ['trash', 'Trash'], ['settings', 'Settings']]

function App() {
  const location = useLocation()
  const navigate = useNavigate()
  const cache = useQueryClient()
  const { session, setSession, error } = useSession()
  const guest = session?.user?.account_type === 'guest'
  const workspaceViews = guest ? views.slice(0, -1) : views
  const [controller] = useState(() => new DraftController(saveNote, () => { void cache.invalidateQueries({ queryKey: ['notes'] }) }))
  const draftState = useSyncExternalStore(controller.subscribe, controller.getSnapshot)
  const [signoutError, setSignoutError] = useState('')
  const [leaveAction, setLeaveAction] = useState<(() => Promise<void>) | null>(null)
  const [leaving, setLeaving] = useState(false)
  const signedOutRoute = useRef('/signin')
  const flushingRoute = useRef<string | null>(null)
  const navigationRevision = useRef(0)
  const accountChanged = !!controller.owner && !!session && (!session.authenticated || session.user?.username !== controller.owner)
  const recovering = !!draftState.draft && (draftState.status === 'expired' || (accountChanged && controller.dirty))
  const blocker = useBlocker(({ currentLocation, nextLocation }) => controller.dirty &&
    (currentLocation.pathname !== nextLocation.pathname || currentLocation.search !== nextLocation.search))
  const currentBlocker = useRef(blocker)
  currentBlocker.current = blocker
  const sessionLost = useCallback(() => {
    if (controller.getSnapshot().draft) controller.expire()
    else setSession({ authenticated: false })
  }, [controller, setSession])
  useEffect(() => {
    if (accountChanged) {
      resetCsrf(); cache.clear()
      setLeaveAction(null)
      if (controller.dirty) controller.expire()
      else { controller.clear(); controller.owner = session?.authenticated ? session.user!.username : null }
    } else if (session?.authenticated && !controller.owner) controller.owner = session.user!.username
  }, [accountChanged, controller, cache, session])
  useEffect(() => {
    if (session?.authenticated) signedOutRoute.current = guest ? '/' : '/signin'
    if (recovering) return
    if (session?.authenticated && !location.pathname.startsWith('/workspace')) navigate('/workspace/notes', { replace: true })
    if (guest && location.pathname === '/workspace/settings') navigate('/workspace/notes', { replace: true })
    if (session && !session.authenticated && location.pathname.startsWith('/workspace')) navigate(signedOutRoute.current, { replace: true })
  }, [session, recovering, guest, location.pathname, navigate])
  useEffect(() => {
    if (blocker.state !== 'blocked' || flushingRoute.current === blocker.location.key) return
    const key = blocker.location.key
    const attempt = ++navigationRevision.current
    flushingRoute.current = key
    void controller.flush().then(ok => {
      const current = currentBlocker.current
      if (ok && attempt === navigationRevision.current && current.state === 'blocked' && current.location.key === key) current.proceed()
    }).finally(() => { if (flushingRoute.current === key) flushingRoute.current = null })
  }, [blocker, controller])
  useEffect(() => {
    const warn = (event: BeforeUnloadEvent) => { if (controller.dirty) { event.preventDefault(); event.returnValue = '' } }
    window.addEventListener('beforeunload', warn)
    return () => window.removeEventListener('beforeunload', warn)
  }, [controller])
  function signedOut() {
    controller.clear(); controller.owner = null; cache.clear(); resetCsrf()
    setLeaveAction(null)
    setSession({ authenticated: false }); setSignoutError('')
  }
  async function signout() {
    if (leaving || (guest && !window.confirm('End this demo and permanently delete its notes and folders?'))) return
    const username = session?.user?.username
    setLeaveAction(null)
    setSignoutError('')
    setLeaving(true)
    const action = async () => {
      if (controller.owner !== username) return
      try {
        await api(guest ? 'demo/end' : 'logout', 'POST', guest ? { username } : {})
        if (controller.owner !== username) return
        announceAccountChange()
        signedOut()
      } catch (error_) {
        if (controller.owner !== username) return
        setSignoutError(error_ instanceof Error ? error_.message : 'Unable to end the session. Try again.')
      }
    }
    try {
      if (await controller.flush()) await action()
      else if (controller.owner === username && controller.getSnapshot().status !== 'expired') {
        setLeaveAction(() => action)
      }
    } finally { setLeaving(false) }
  }
  async function leave(discard: boolean) {
    if (leaving) return
    setLeaving(true)
    const attempt = ++navigationRevision.current
    try {
      if (discard) {
        if (!window.confirm('Discard your unsaved draft and leave?')) return
        controller.clear()
      } else if (!await controller.flush()) return
      if (attempt !== navigationRevision.current) return
      if (currentBlocker.current.state === 'blocked') currentBlocker.current.proceed()
      if (leaveAction) { const action = leaveAction; setLeaveAction(null); await action() }
    } finally { setLeaving(false) }
  }
  if (recovering) return <AccountFrame><h1>Keep your draft</h1><p role="alert">Your session changed or ended. Automatic saving has stopped. Copy your text before continuing; it will never be saved into another account.</p>
    <CopyDraft draft={draftState.draft!} /><button className="danger-button" onClick={() => {
      if (!window.confirm('Discard this in-memory draft and continue?')) return
      const ended = draftState.status === 'expired' && session?.user?.username === controller.owner
      controller.clear(); controller.owner = null; cache.clear(); resetCsrf()
      setLeaveAction(null); setSignoutError('')
      if (ended) setSession({ authenticated: false })
      if (blocker.state === 'blocked') blocker.reset()
      navigate(ended || !session?.authenticated ? signedOutRoute.current : '/workspace/notes', { replace: true })
    }}>Discard draft and continue</button></AccountFrame>
  if (accountChanged) return <AccountFrame><output>Updating your workspace…</output></AccountFrame>
  if (error && !session) return <AccountFrame><p role="alert">{error}</p><button onClick={() => window.location.reload()}>Retry</button></AccountFrame>
  if (!session) return <AccountFrame><output>Checking your session…</output></AccountFrame>
  if (!session.authenticated) return location.pathname === '/' ? <Entry onSession={setSession} /> : <AuthForm key={location.pathname} signup={location.pathname === '/signup'} onSession={setSession} />
  const section = views.find(([key]) => location.pathname === `/workspace/${key}`)?.[0] ?? 'notes'
  const view = views.find(([key]) => key === section)![1]
  return <div className="app">
    <a className="skip-link" href="#workspace-main">Skip to workspace</a>
    <header className="topbar"><Link className="brand" to="/workspace/notes"><span className="mark">n.</span>Personal Notes</Link><button className="signout-button" disabled={leaving} onClick={() => void signout()}>{guest ? 'End demo' : 'Sign out'}</button></header>
    <aside className="sidebar"><p className="eyebrow">YOUR WORKSPACE</p><nav aria-label="Workspace">{workspaceViews.map(([key, label]) => <NavLink key={key} to={`/workspace/${key}`}><span>{label}</span></NavLink>)}</nav>
      <div className="sidebar-footer"><span className="small-mark">n.</span><p>A little space<br />for your thoughts.</p></div></aside>
    <main id="workspace-main" tabIndex={-1} key={session.user?.username}><div className="heading"><div><p className="eyebrow">PERSONAL NOTES / WORKSPACE</p><h1>{view}</h1></div><span className="preview-badge">Private workspace</span></div>
      <div className="notice"><span className="notice-icon" aria-hidden="true">i</span>{guest ?
        <p><strong>Temporary demo workspace.</strong> Use fictional sample data only. Expires <time dateTime={session.user!.expires_at}>{new Date(session.user!.expires_at).toLocaleString()}</time>. End demo deletes this workspace.</p> :
        <p><strong>Welcome, {session.user?.username}.</strong> Your notes save automatically. Use fictional sample data only.</p>}</div>
      {error && <p role="alert" className="form-error">{error}</p>}{signoutError && <p role="alert" className="form-error">{signoutError}</p>}
      <label className="mobile-selector">Workspace view<select value={guest && section === 'settings' ? '/workspace/notes' : `/workspace/${section}`} onChange={event => navigate(event.target.value)}>{workspaceViews.map(([key, label]) => <option key={key} value={`/workspace/${key}`}>{label}</option>)}</select></label>
      {(blocker.state === 'blocked' || leaveAction) && <section className="leave-guard" role="alert" aria-label="Unsaved changes"><h2>Your draft has not been saved</h2><p>Stay here to keep editing, retry saving, or explicitly discard before leaving.</p>
        <button disabled={leaving} onClick={() => void leave(false)}>Retry save and leave</button><button disabled={leaving} onClick={() => { navigationRevision.current++; flushingRoute.current = null; if (blocker.state === 'blocked') { blocker.reset() } setLeaveAction(null) }}>Stay in editor</button><button disabled={leaving} onClick={() => void leave(true)}>Discard and leave</button></section>}
      {section === 'settings' ? (guest ? <Link to="/workspace/notes">Back to notes</Link> : <Settings session={session} onSignedOut={signedOut} />) :
        <NotesWorkspace owner={session.user!.username} controller={controller} sessionLost={sessionLost} locked={leaving} />}
      <footer className="page-footer">A little space for your thoughts.<span>Sample data only · Portfolio project</span></footer>
    </main></div>
}

const cache = new QueryClient({ defaultOptions: { queries: { retry: false, staleTime: 0 } } })
const router = createBrowserRouter([{ path: '*', element: <App /> }])
createRoot(document.getElementById('root')!).render(<QueryClientProvider client={cache}><RouterProvider router={router} /></QueryClientProvider>)
