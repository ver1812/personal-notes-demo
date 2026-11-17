import { useEffect, useState } from 'react'
import { useQuery, useQueryClient } from '@tanstack/react-query'
import { useLocation, useNavigate } from 'react-router'
import { ApiError } from '../api'
import { createNote, getNote, listNotes } from './api'
import type { DraftController } from './draft'
import { NoteEditor } from './Editor'

export function NotesWorkspace({ owner, controller, sessionLost, locked }: Readonly<{ owner: string; controller: DraftController; sessionLost: () => void; locked: boolean }>) {
  const location = useLocation()
  const navigate = useNavigate()
  const cache = useQueryClient()
  const id = new URLSearchParams(location.search).get('note')
  const [search, setSearch] = useState('')
  const [query, setQuery] = useState('')
  const [creating, setCreating] = useState(false)
  const [message, setMessage] = useState('')
  const [editorRevision, setEditorRevision] = useState(0)
  const [reloading, setReloading] = useState(false)
  useEffect(() => { const timer = setTimeout(() => setQuery(search), 250); return () => clearTimeout(timer) }, [search])
  const listing = useQuery({ queryKey: ['notes', owner, query], queryFn: ({ signal }) => listNotes(query, signal) })
  const detail = useQuery({ queryKey: ['note', owner, id], queryFn: ({ signal }) => getNote(id!, signal), enabled: !!id })
  useEffect(() => {
    if (detail.data && detail.data.note.id === id) controller.receive(detail.data)
  }, [controller, detail.data, id])
  useEffect(() => {
    if ([listing.error, detail.error].some(error => error instanceof ApiError && error.status === 401)) sessionLost()
  }, [listing.error, detail.error, sessionLost])
  async function create() {
    if (creating) return
    setCreating(true); setMessage('')
    try {
      if (!await controller.flush()) { setMessage('Save or explicitly discard your current draft before creating a note.'); return }
      const result = await createNote()
      if (controller.owner !== owner) return
      cache.setQueryData(['note', owner, result.note.id], result)
      void cache.invalidateQueries({ queryKey: ['notes', owner] })
      navigate(`/workspace/notes?note=${result.note.id}`)
    } catch (error) {
      if (error instanceof ApiError && error.status === 401) sessionLost()
      else setMessage(error instanceof ApiError && error.code === 'note_quota' ? 'All 25 note slots are in use. You can still edit existing notes. Trash and permanent deletion arrive in the next increment.' : error instanceof Error ? error.message : 'Unable to create a note.')
    } finally { setCreating(false) }
  }
  async function reload() {
    if (reloading || !id || !window.confirm('Discard your draft and reload the saved version? Copy your text first if you want to keep it.')) return
    setReloading(true)
    try {
      const result = await getNote(id)
      if (controller.owner !== owner || controller.getSnapshot().note?.id !== id) return
      controller.open(result); setEditorRevision(value => value + 1)
      cache.setQueryData(['note', owner, id], result)
    } catch (error) {
      if (error instanceof ApiError && error.status === 401) sessionLost()
      else setMessage('Unable to reload. Your draft is still here. Try again when connected.')
    } finally { setReloading(false) }
  }
  const active = id && controller.getSnapshot().note?.id === id
  return <div className={`workspace-grid writing-workspace ${id ? 'note-open' : ''}`}>
    <section className="note-list" aria-labelledby="list-heading">
      <div className="list-heading"><h2 id="list-heading">Your notes</h2><span className="count">{listing.data?.length ?? '—'}</span></div>
      <label className="search-label">Search notes<input type="search" placeholder="Search titles and text" maxLength={200} value={search} onChange={event => setSearch(event.target.value)} /></label>
      <button type="button" className="new-note" disabled={creating} onClick={() => void create()}>{creating ? 'Creating…' : '+ New note'}</button>
      {message && <p role="alert" className="form-error">{message}</p>}
      {listing.isPending || search !== query ? <p role="status">Loading notes…</p> : listing.isError ? <div role="alert"><p>Couldn't load notes. Check your connection.</p><button onClick={() => void listing.refetch()}>Retry notes</button></div> :
        listing.data.length ? <ul className="note-summaries">{listing.data.map(note => <li key={note.id}><button type="button" aria-current={note.id === id ? 'page' : undefined}
          onClick={() => navigate(`/workspace/notes?note=${note.id}`)}><strong>{note.title}</strong><span>{note.preview || 'Empty note'}</span><time dateTime={note.updated_at}>{new Date(note.updated_at).toLocaleDateString()}</time></button></li>)}</ul> :
          <div className="list-empty"><div className="paper-icon" aria-hidden="true">≡</div><h3>{query ? 'No matching notes' : 'Room for your ideas'}</h3>
            <p>{query ? 'Try a different word or clear your search.' : 'Create your first note to start writing.'}</p></div>}
    </section>
    {active ? <NoteEditor key={`${id}:${editorRevision}`} controller={controller} reload={() => void reload()} back={() => navigate('/workspace/notes')} locked={locked || reloading} /> :
      <section className="editor live-editor"><div className="editor-empty">
        {id ? detail.isError ? <div role="alert"><h2>Couldn't open this note</h2><p>{detail.error.message}</p><button onClick={() => void detail.refetch()}>Retry opening note</button><button onClick={() => navigate('/workspace/notes')}>Back to notes</button></div> : <p role="status">Loading note…</p> :
          <><p className="eyebrow">A CLEAR PAGE, A CLEAR MIND</p><h2>A little space<br />for your thoughts.</h2><p>Open a note or create a new one.<br />Your changes save as you write.</p></>}
      </div></section>}
  </div>
}
