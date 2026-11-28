import { Editor } from '@tiptap/core'
import { type ReactNode, type Ref, useEffect, useId, useRef, useState } from 'react'
import { editorOptions, isAllowedHref } from '../editor/schema'
import { copyText, type Draft, type DraftController } from './draft'
import { downloadNote } from './export'

export function CopyDraft({ draft }: Readonly<{ draft: Draft }>) {
  const [message, setMessage] = useState('')
  const [showText, setShowText] = useState(false)
  async function copy() {
    setShowText(true)
    try { await navigator.clipboard.writeText(copyText(draft)); setMessage('Copied to clipboard.') }
    catch { setMessage('Select and copy the text below.') }
  }
  return <div className="copy-draft"><button type="button" onClick={() => void copy()}>Copy my text</button>
    <span role="status">{message}</span>
    {showText && <label>My draft text<textarea readOnly value={copyText(draft)} onFocus={event => event.target.select()} /></label>}
  </div>
}

export function ExportNote({ controller }: Readonly<{ controller: DraftController }>) {
  const [error, setError] = useState('')
  function exportNote() {
    const { draft, status } = controller.getSnapshot()
    if (!draft || status === 'expired') return
    setError('')
    try { downloadNote(draft) }
    catch { setError("Couldn't start the text download. Try again.") }
  }
  return <>
    <button type="button" title="Download a copy of the current note" onClick={exportNote}>Export as text</button>
    {error && <p role="alert" className="form-error">{error}</p>}
  </>
}

export function NoteEditor({ controller, reload, back, backRef, locked, actions }: Readonly<{ controller: DraftController; reload: () => void; back: () => void; backRef: Ref<HTMLButtonElement>; locked: boolean; actions: ReactNode }>) {
  const state = controller.getSnapshot()
  const host = useRef<HTMLDivElement>(null)
  const instance = useRef<Editor | null>(null)
  const linkTrigger = useRef<HTMLButtonElement>(null)
  const linkFormId = useId()
  const [, render] = useState(0)
  const [linkUrl, setLinkUrl] = useState('')
  const [linkOpen, setLinkOpen] = useState(false)
  const [linkError, setLinkError] = useState('')
  const draft = state.draft!
  const readOnly = !!state.note?.trashed_at
  const editable = !locked && !readOnly
  // Keyed by note ID by the parent: acknowledgements/refetches cannot recreate this editor.
  useEffect(() => {
    const editor = new Editor({ ...editorOptions, element: host.current!, content: controller.getSnapshot().draft!.content,
      editable: !controller.getSnapshot().note?.trashed_at,
      editorProps: { attributes: { role: 'textbox', 'aria-label': 'Note body', 'aria-multiline': 'true',
        'aria-readonly': String(!!controller.getSnapshot().note?.trashed_at) } },
      onUpdate: ({ editor: current }) => {
        const currentDraft = controller.getSnapshot().draft
        if (currentDraft) controller.edit({ ...currentDraft, content: current.getJSON() })
      },
      onTransaction: () => render(value => value + 1),
    })
    instance.current = editor
    render(value => value + 1)
    return () => { instance.current = null; editor.destroy() }
  }, [controller])
  useEffect(() => { instance.current?.setEditable(editable, false) }, [editable])
  const editor = instance.current
  const tools = [
    ['Bold', 'bold', () => editor?.chain().focus().toggleBold().run()],
    ['Italic', 'italic', () => editor?.chain().focus().toggleItalic().run()],
    ['Heading 2', 'heading2', () => editor?.chain().focus().toggleHeading({ level: 2 }).run()],
    ['Heading 3', 'heading3', () => editor?.chain().focus().toggleHeading({ level: 3 }).run()],
    ['Bullet list', 'bulletList', () => editor?.chain().focus().toggleBulletList().run()],
    ['Numbered list', 'orderedList', () => editor?.chain().focus().toggleOrderedList().run()],
  ] as const
  function setLink() {
    if (locked) return
    if (!isAllowedHref(linkUrl)) { setLinkError('Enter an absolute http:// or https:// URL without credentials.'); return }
    editor?.chain().focus().extendMarkRange('link').setLink({ href: linkUrl }).run()
    setLinkOpen(false); setLinkError('')
  }
  function closeLink() {
    setLinkOpen(false)
    setLinkError('')
    linkTrigger.current?.focus()
  }
  const labels = { saved: 'Saved', unsaved: 'Unsaved', saving: 'Saving…', error: "Couldn't save", conflict: 'Save conflict', expired: 'Session ended' }
  return <section className="editor live-editor" aria-label="Note editor">
    <div className="editor-top"><button type="button" className="back-to-list" ref={backRef} onClick={back}>← Back to notes</button>
      <output aria-live="polite" data-testid="save-status" className={`save-status ${state.status}`}>{readOnly ? 'In Trash' : labels[state.status]}</output></div>
    {state.status === 'error' && <div role="alert" className="save-problem"><p><strong>Couldn't save.</strong> {state.message}</p>
      <button type="button" onClick={() => void controller.flush()}>Retry save</button><CopyDraft draft={draft} /></div>}
    {state.status === 'conflict' && <div role="alert" className="save-problem"><strong>Save conflict.</strong> {state.message}
      <p>Automatic saving is paused. Copy your text, or reload the saved version after confirming discard.</p>
      <CopyDraft draft={draft} /><button type="button" onClick={reload}>Reload saved version</button></div>}
    {readOnly ? <div className="title-label">Title<h2 className="note-title saved-title">{draft.title}</h2></div> :
      <label className="title-label">Title<input aria-label="Note title" className="note-title" maxLength={200} value={draft.title} disabled={locked}
        onChange={event => controller.edit({ ...controller.getSnapshot().draft!, title: event.target.value })} /></label>}
    {actions}
    {!readOnly && <fieldset className="toolbar" aria-label="Formatting" disabled={locked}>
      {tools.map(([label, type, action]) => <button key={type} type="button" aria-label={label}
        aria-pressed={type.startsWith('heading') ? editor?.isActive('heading', { level: type === 'heading2' ? 2 : 3 }) ?? false : editor?.isActive(type) ?? false}
        onMouseDown={event => event.preventDefault()} onClick={() => action()}>{label}</button>)}
      <button type="button" ref={linkTrigger} aria-expanded={linkOpen} aria-controls={linkOpen ? linkFormId : undefined} onClick={() => {
        if (linkOpen) closeLink()
        else { setLinkUrl(editor?.getAttributes('link').href ?? ''); setLinkOpen(true) }
      }}>Link</button>
      <button type="button" disabled={!editor?.isActive('link')} onClick={() => editor?.chain().focus().extendMarkRange('link').unsetLink().run()}>Remove link</button>
    </fieldset>}
    {!readOnly && linkOpen && <form id={linkFormId} className="link-form" onSubmit={event => { event.preventDefault(); setLink() }}
      onKeyDown={event => { if (event.key === 'Escape') { event.preventDefault(); closeLink() } }}>
      <label>Link URL<input autoFocus type="url" value={linkUrl} onChange={event => setLinkUrl(event.target.value)} required placeholder="https://example.com" disabled={locked} /></label>
      <button type="submit" disabled={locked}>Apply link</button><button type="button" disabled={locked} onClick={closeLink}>Cancel link</button>
      {linkError && <p role="alert">{linkError}</p>}</form>}
    <div ref={host} className="rich-text" />
    {!readOnly && <div className="editor-footer"><span>Changes save automatically · Sample data only</span><span>Up to 10,000 characters</span></div>}
  </section>
}
