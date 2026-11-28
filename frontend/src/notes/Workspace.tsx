import { useEffect, useRef, useState } from 'react'
import { useQuery, useQueryClient } from '@tanstack/react-query'
import { Link, useLocation, useNavigate } from 'react-router'
import { ApiError } from '../api'
import { changeNote, createNote, deleteFolder, getNote, listFolders, listNotes, saveFolder, type Summary } from './api'
import type { DraftController, Envelope } from './draft'
import { ExportNote, NoteEditor } from './Editor'

function workspaceUrl(path: string, folder?: string, note?: string) {
  const params = new URLSearchParams()
  if (folder) params.set('folder', folder)
  if (note) params.set('note', note)
  return params.size ? path + '?' + params : path
}

export function NotesWorkspace({ owner, controller, sessionLost, locked }: Readonly<{ owner: string; controller: DraftController; sessionLost: () => void; locked: boolean }>) {
  const location = useLocation()
  const navigate = useNavigate()
  const cache = useQueryClient()
  const route = useRef<string | null>(location.key)
  const listStart = useRef<HTMLHeadingElement>(null)
  const editorStart = useRef<HTMLButtonElement>(null)
  const nextListNote = useRef<HTMLButtonElement>(null)
  const folderName = useRef<HTMLInputElement>(null)
  const folderOpener = useRef<HTMLButtonElement | null>(null)
  const focusRequest = useRef<{ url: string; from: string; pane: 'editor' | 'list'; trigger: Element | null; nextNoteId?: string } | null>(null)
  route.current = location.key
  useEffect(() => () => { route.current = null }, [])
  const path = location.pathname === '/workspace' ? '/workspace/notes' : location.pathname
  const params = new URLSearchParams(location.search)
  const id = params.get('note')
  const inTrash = path === '/workspace/trash'
  const inFavourites = path === '/workspace/favourites'
  const view = inTrash ? 'trash' : inFavourites ? 'favourites' : 'active'
  const folder = path === '/workspace/folders' ? params.get('folder') ?? 'none' : undefined
  const [search, setSearch] = useState('')
  const [query, setQuery] = useState('')
  const [pending, setPending] = useState<'action' | 'favourite' | null>(null)
  const [message, setMessage] = useState('')
  const [atQuota, setAtQuota] = useState(false)
  const [editorRevision, setEditorRevision] = useState(0)
  const [openedTarget, setOpenedTarget] = useState<string | null>(null)
  const [folderForm, setFolderForm] = useState<'create' | 'rename' | null>(null)
  const [name, setName] = useState('')
  const [moveDestination, setMoveDestination] = useState<string>()
  useEffect(() => { const timer = setTimeout(() => setQuery(search), 250); return () => clearTimeout(timer) }, [search])
  useEffect(() => { setMessage(''); setAtQuota(false); setFolderForm(null) }, [location.key])
  const listing = useQuery({
    queryKey: ['notes', owner, view, folder, query],
    queryFn: ({ signal }) => listNotes(query, view, folder, signal),
  })
  const folders = useQuery({ queryKey: ['folders', owner], queryFn: ({ signal }) => listFolders(signal) })
  const detail = useQuery({ queryKey: ['note', owner, id], queryFn: ({ signal }) => getNote(id!, signal), enabled: !!id })
  const target = id ? (inTrash ? 'trash:' : 'active:') + id : null
  const selectedFolder = folders.data?.find(item => item.id === folder)
  const currentNote = controller.getSnapshot().note
  const noteFolder = currentNote?.folder ?? ''
  const destination = moveDestination !== undefined &&
    (moveDestination === '' || folders.data?.some(item => item.id === moveDestination))
    ? moveDestination : noteFolder
  const opened = id && openedTarget === target && currentNote?.id === id
  const active = opened && inTrash === Boolean(currentNote.trashed_at) && (!inFavourites || currentNote.is_favourite)
  const busy = locked || pending !== null
  const canMove = !busy && !!folders.data && destination !== noteFolder
  useEffect(() => { setMoveDestination(undefined) }, [id, noteFolder])

  useEffect(() => {
    if (!target) {
      setOpenedTarget(null)
      return
    }
    if (target !== openedTarget && !controller.dirty && !detail.isFetching && detail.isSuccess && detail.data.note.id === id) {
      // Reopening the same note can cross a Trash transition made in another tab.
      // Once open, background reads only update the query cache.
      controller.receive(detail.data, true)
      setOpenedTarget(target)
    }
  }, [controller, detail.data, detail.isFetching, detail.isSuccess, id, openedTarget, target])
  useEffect(() => {
    if ([listing.error, detail.error, folders.error].some(error => error instanceof ApiError && error.status === 401)) sessionLost()
  }, [listing.error, detail.error, folders.error, sessionLost])
  useEffect(() => {
    const request = focusRequest.current
    if (!request) return
    if (request.url !== location.pathname + location.search) {
      if (request.from !== location.key) focusRequest.current = null
      return
    }
    const destination = request.pane === 'editor' ? editorStart.current : nextListNote.current ?? listStart.current
    if (!destination) return
    focusRequest.current = null
    if (document.activeElement === document.body || document.activeElement === request.trigger) destination.focus()
  }, [active, detail.isError, location.key, location.pathname, location.search])
  useEffect(() => {
    if (folderForm) folderName.current?.focus()
  }, [folderForm])

  const currentRoute = () => controller.owner === owner && route.current === location.key
  function openPane(url: string, pane: 'editor' | 'list', trigger = document.activeElement, nextNoteId?: string) {
    focusRequest.current = { url, from: location.key, pane, trigger, nextNoteId }
    navigate(url)
  }
  const back = () => openPane(workspaceUrl(path, folder), 'list')
  const refreshLists = () => void cache.invalidateQueries({ queryKey: ['notes', owner] })
  const cacheNote = (result: Envelope) => cache.setQueryData<Envelope>(['note', owner, result.note.id], previous =>
    previous && previous.note.version > result.note.version ? previous : result)

  async function run(action: (trigger: Element | null) => Promise<void>, kind: 'action' | 'favourite' = 'action') {
    if (busy) return
    const trigger = document.activeElement
    setPending(kind)
    setMessage('')
    setAtQuota(false)
    try {
      await action(trigger)
    } catch (error) {
      if (currentRoute()) {
        if (error instanceof ApiError && error.status === 401) sessionLost()
        else {
          setAtQuota(error instanceof ApiError && error.code === 'note_quota')
          const detail = error instanceof Error ? error.message : 'Unable to finish this action. Try again.'
          setMessage(kind === 'favourite' ? `Couldn't update favourite. ${detail}` : detail)
        }
      }
    } finally {
      setPending(null)
    }
  }

  async function flushOpenNote() {
    if (controller.getSnapshot().note?.id !== id || await controller.flush()) return currentRoute()
    if (currentRoute()) setMessage('Save or explicitly discard your current draft before continuing.')
    return false
  }

  async function create(trigger: Element | null) {
    if (!await flushOpenNote()) return
    const result = await createNote(selectedFolder?.id)
    if (controller.owner !== owner) return
    cacheNote(result)
    refreshLists()
    if (currentRoute()) openPane(workspaceUrl(path, folder, result.note.id), 'editor', trigger)
  }

  async function reload() {
    if (!id || !window.confirm('Discard your draft and reload the saved version? Copy your text first if you want to keep it.')) return
    const result = await getNote(id)
    if (!currentRoute() || controller.getSnapshot().note?.id !== id) return
    controller.open(result)
    setEditorRevision(value => value + 1)
    cacheNote(result)
  }

  async function updateNote(action: Parameters<typeof changeNote>[2], trigger: Element | null) {
    if (!id) return
    const result = await controller.change(id, etag => changeNote(id, etag, action))
    if (result === undefined || controller.owner !== owner) return
    const detailKey = ['note', owner, id]
    // A detail read begun before this action may still carry the previous lifecycle state.
    await cache.cancelQueries({ queryKey: detailKey, exact: true })
    if (controller.owner !== owner) return
    if (result) cacheNote(result)
    else cache.removeQueries({ queryKey: detailKey, exact: true })
    if (typeof action !== 'string' && 'is_favourite' in action) {
      if (result?.note.is_favourite === false) {
        const notes = listing.data ?? []
        const index = notes.findIndex(note => note.id === id)
        const next = notes[index + 1] ?? notes[index - 1]
        cache.setQueriesData<Summary[]>({ queryKey: ['notes', owner, 'favourites'] }, previous =>
          previous?.filter(note => note.id !== id))
        if (inFavourites && currentRoute()) openPane(workspaceUrl(path), 'list', trigger, next?.id)
      }
      refreshLists()
      return
    }
    refreshLists()
    if (!currentRoute()) return
    if (action === 'trash' || action === 'delete') openPane(workspaceUrl(path, folder), 'list', trigger)
    else if (action === 'restore') openPane(workspaceUrl('/workspace/folders', result?.note.folder ?? 'none', id), 'editor', trigger)
    else if (folder !== undefined) navigate(workspaceUrl(path, action.folder ?? 'none', id))
  }

  async function submitFolder(trigger: Element | null) {
    if (folderForm === 'rename' && !selectedFolder) return
    const result = await saveFolder(name, folderForm === 'rename' ? selectedFolder?.id : undefined)
    if (controller.owner !== owner) return
    void cache.invalidateQueries({ queryKey: ['folders', owner] })
    if (currentRoute()) {
      setFolderForm(null)
      openPane(workspaceUrl(path, result.id, folderForm === 'rename' ? id ?? undefined : undefined), 'list', trigger)
    }
  }

  async function removeFolder(trigger: Element | null) {
    if (!selectedFolder) return
    if (!await flushOpenNote()) return
    await deleteFolder(selectedFolder.id)
    if (controller.owner !== owner) return
    void cache.invalidateQueries({ queryKey: ['folders', owner] })
    void cache.invalidateQueries({ queryKey: ['note', owner] })
    refreshLists()
    if (currentRoute()) {
      if (controller.getSnapshot().note?.folder === selectedFolder.id) controller.clear()
      openPane(workspaceUrl(path, 'none'), 'list', trigger)
    }
  }

  const feedback = message && <div role="alert" className="form-error">
    <p>{message}</p>{atQuota && <Link to="/workspace/trash">Go to Trash</Link>}
  </div>
  const folderError = folders.isError && <div role="alert"><p>Couldn't load folders.</p><button type="button" onClick={() => void folders.refetch()}>Retry folders</button></div>
  const noteActions = currentNote && <div className="workspace-actions">
    <ExportNote controller={controller} />
    {currentNote.trashed_at ? <>
      <button type="button" disabled={busy} onClick={() => void run(trigger => updateNote('restore', trigger))}>Restore note</button>
      <button type="button" className="danger-button" disabled={busy} onClick={() => {
        if (window.confirm('Permanently delete this note? It cannot be restored.')) void run(trigger => updateNote('delete', trigger))
      }}>Delete permanently</button>
    </> : <>
      <button type="button" className="favourite-button" aria-pressed={currentNote.is_favourite} aria-disabled={busy}
        onClick={() => { if (!busy) void run(trigger => updateNote({ is_favourite: !currentNote.is_favourite }, trigger), 'favourite') }}>
        <span aria-hidden="true">{currentNote.is_favourite ? '★' : '☆'}</span> Favourite
      </button>
      {folderError}
      <label>Move to folder<select disabled={busy || !folders.data} value={destination} onChange={event => setMoveDestination(event.target.value)}>
        <option value="">No folder</option>
        {currentNote.folder && !folders.data?.some(item => item.id === currentNote.folder) && <option value={currentNote.folder}>Current folder</option>}
        {folders.data?.map(item => <option key={item.id} value={item.id}>{item.name}</option>)}
      </select></label>
      <button type="button" aria-disabled={!canMove}
        onClick={() => { if (canMove) void run(trigger => updateNote({ folder: destination || null }, trigger)) }}>Move note</button>
      <button type="button" disabled={busy} onClick={() => void run(trigger => updateNote('trash', trigger))}>Move to Trash</button>
      <span role="status" className={pending === 'favourite' ? 'favourite-pending' : 'visually-hidden'}>
        {pending === 'favourite' ? 'Updating favourite…' : ''}
      </span>
    </>}
    {!folderForm && feedback}
  </div>

  return <div className={`workspace-grid writing-workspace ${id ? 'note-open' : ''}`}>
    <section className="note-list" aria-labelledby="list-heading">
      <div className="list-heading"><h2 id="list-heading" ref={listStart} tabIndex={-1}>{inTrash ? 'Trashed notes' : inFavourites ? 'Favourite notes' : 'Your notes'}</h2><span className="count" aria-hidden="true">{listing.data?.length ?? '—'}</span></div>
      <p className="visually-hidden" role="status">{listing.isSuccess && search === query ? `${listing.data.length} ${listing.data.length === 1 ? 'note' : 'notes'}` : ''}</p>
      {folder !== undefined && <div className="workspace-actions">
        {folderError}
        <label>Folder<select value={folder} disabled={!folders.data || busy} onChange={event => navigate(workspaceUrl(path, event.target.value))}>
          <option value="none">No folder</option>
          {folder !== 'none' && !selectedFolder && <option value={folder}>Selected folder</option>}
          {folders.data?.map(item => <option key={item.id} value={item.id}>{item.name}</option>)}
        </select></label>
        <button type="button" disabled={busy} onClick={event => { folderOpener.current = event.currentTarget; setName(''); setFolderForm('create') }}>New folder</button>
        {selectedFolder && <>
          <button type="button" disabled={busy} onClick={event => { folderOpener.current = event.currentTarget; setName(selectedFolder.name); setFolderForm('rename') }}>Rename folder</button>
          <button type="button" disabled={busy} onClick={() => {
            if (window.confirm('Delete this folder? Its notes will move to No folder, including notes in Trash.')) void run(removeFolder)
          }}>Delete folder</button>
        </>}
        {folderForm && <form onSubmit={event => { event.preventDefault(); void run(submitFolder) }} onKeyDown={event => {
          if (event.key === 'Escape' && !busy) { event.preventDefault(); setFolderForm(null); folderOpener.current?.focus() }
        }}>
          <label>Folder name<input ref={folderName} value={name} onChange={event => setName(event.target.value)} required maxLength={60} disabled={busy} /></label>
          <button type="submit" disabled={busy}>{folderForm === 'rename' ? 'Save name' : 'Create folder'}</button>
          <button type="button" disabled={busy} onClick={() => { setFolderForm(null); folderOpener.current?.focus() }}>Cancel</button>
        </form>}
      </div>}
      <label className="search-label">Search notes<input type="search" placeholder="Search titles and text" maxLength={200} value={search} onChange={event => setSearch(event.target.value)} /></label>
      {!inTrash && !inFavourites && <button type="button" className="new-note" disabled={busy || (folder !== undefined && folder !== 'none' && !selectedFolder)} onClick={() => void run(create)}>+ New note</button>}
      {/* Keep list actions visible on desktop and note actions visible in the narrow editor. */}
      {(!active || folderForm) && feedback}
      {listing.isPending || search !== query ? <p role="status">Loading notes…</p> : listing.isError ? <div role="alert"><p>{listing.error.message}</p><button onClick={() => void listing.refetch()}>Retry notes</button></div> :
        listing.data.length ? <ul className="note-summaries">{listing.data.map(note => <li key={note.id}><button type="button" aria-current={note.id === id ? 'page' : undefined}
          ref={note.id === focusRequest.current?.nextNoteId ? nextListNote : undefined}
          onClick={() => openPane(workspaceUrl(path, folder, note.id), 'editor')}>
          <span className="note-summary-title"><strong>{note.title}</strong>{view === 'active' && note.is_favourite && <>
            <span className="favourite-indicator" aria-hidden="true">★</span><span className="visually-hidden">Favourite</span>
          </>}</span><span>{note.preview || 'Empty note'}</span><time dateTime={note.updated_at}>{new Date(note.updated_at).toLocaleDateString()}</time></button></li>)}</ul> :
          <div className="list-empty"><div className="paper-icon" aria-hidden="true">≡</div><h3>{query ? 'No matching notes' : inTrash ? 'Trash is empty' : inFavourites ? 'No favourites yet' : folder !== undefined ? 'No notes in this folder' : 'Room for your ideas'}</h3>
            <p>{query ? 'Try a different word or clear your search.' : inTrash ? 'Notes you move to Trash appear here.' : inFavourites ? 'Use Favourite on an open note to find it here.' : 'Create a note to start writing.'}</p></div>}
    </section>
    {active ? <NoteEditor key={id + ':' + editorRevision} controller={controller} reload={() => void run(reload)} back={back} backRef={editorStart} locked={busy} actions={noteActions} /> :
      <section className="editor live-editor"><div className="editor-empty">
        {id ? opened ? <div role="status"><h2>This note is in another view</h2><Link to={workspaceUrl(currentNote.trashed_at ? '/workspace/trash' : '/workspace/notes', undefined, id)}>Open {currentNote.trashed_at ? 'in Trash' : 'in All notes'}</Link></div> :
          detail.isError ? <div role="alert"><h2>Couldn't open this note</h2><p>{detail.error.message}</p><button onClick={() => void detail.refetch()}>Retry opening note</button><button ref={editorStart} onClick={back}>Back to notes</button></div> : <p role="status">Loading note…</p> :
          <><h2>{inTrash ? 'Recover a note' : 'A little space for your thoughts.'}</h2><p>{inTrash ? 'Open a trashed note to read, restore or permanently delete it.' : inFavourites ? 'Open one of your favourite notes.' : 'Open a note or create a new one.'}</p></>}
      </div></section>}
  </div>
}
