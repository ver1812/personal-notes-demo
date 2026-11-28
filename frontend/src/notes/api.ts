import { ApiError, mutationHeaders, resetCsrf } from '../api'
import { validateDocument } from '../editor/schema'
import type { Draft, Envelope, Note } from './draft'

export type Summary = Omit<Note, 'content'> & { preview: string }
export type Folder = { id: string; name: string }
export type NoteView = 'active' | 'favourites' | 'trash'

async function request(path: string, method: string, data?: Partial<Draft> & { folder?: string | null; is_favourite?: boolean; name?: string }, etag?: string, signal?: AbortSignal) {
  const headers: Record<string, string> = method === 'GET' ? {} : await mutationHeaders()
  if (etag) headers['If-Match'] = etag
  const response = await fetch(`/api/${path}`, { method, headers, signal, credentials: 'same-origin', cache: 'no-store', body: data === undefined ? undefined : JSON.stringify(data) })
  const body = response.status === 204 ? undefined : await response.json()
  if (!response.ok) {
    if (body.code === 'csrf_failed') resetCsrf()
    const fields = Object.entries(body.fields ?? {}).map(([key, errors]) => `${key}: ${(errors as string[]).join(' ')}`).join(' ')
    throw new ApiError(fields || body.detail || 'Unable to save. Check your connection.', response.status, body.code ?? 'request_failed')
  }
  return { body, response }
}

function envelope(body: Note, response: Response): Envelope {
  const etag = response.headers.get('ETag')
  if (!etag || !/^"[^"\r\n]+"$/.test(etag)) throw new Error('A safe save revision was not delivered. Copy your text and reload in a Brotli-capable browser.')
  return { note: body, etag }
}

export async function listNotes(query: string, view: NoteView, folder: string | undefined, signal?: AbortSignal): Promise<Summary[]> {
  const params = new URLSearchParams({ view, q: query })
  if (folder !== undefined) params.set('folder', folder)
  const { body } = await request(`notes/?${params}`, 'GET', undefined, undefined, signal)
  return body.notes
}
export async function getNote(id: string, signal?: AbortSignal): Promise<Envelope> {
  const { body, response } = await request(`notes/${encodeURIComponent(id)}/`, 'GET', undefined, undefined, signal)
  return envelope(body, response)
}
export async function createNote(folder?: string): Promise<Envelope> {
  const { body, response } = await request('notes/', 'POST', folder ? { folder } : {})
  return envelope(body, response)
}
export async function saveNote(id: string, draft: Draft, etag: string, signal: AbortSignal): Promise<Envelope> {
  let content
  try { content = validateDocument(draft.content) }
  catch { throw new Error('The note exceeds the supported formatting or size limits (10,000 text characters / 64 KiB). Shorten it or copy your text before leaving.') }
  const { body, response } = await request(`notes/${encodeURIComponent(id)}/`, 'PATCH', { title: draft.title, content }, etag, signal)
  return envelope(body, response)
}

export async function changeNote(id: string, etag: string, action: 'trash' | 'restore' | 'delete' | { folder: string | null } | { is_favourite: boolean }): Promise<Envelope | null> {
  const path = `notes/${encodeURIComponent(id)}/`
  if (action === 'delete') {
    await request(path, 'DELETE', undefined, etag)
    return null
  }
  const { body, response } = typeof action === 'string'
    ? await request(`${path}${action}/`, 'POST', {}, etag)
    : await request(path, 'PATCH', action, etag)
  return envelope(body, response)
}

export async function listFolders(signal?: AbortSignal): Promise<Folder[]> {
  const { body } = await request('folders/', 'GET', undefined, undefined, signal)
  return body.folders
}

export async function saveFolder(name: string, id?: string): Promise<Folder> {
  const { body } = await request(id ? `folders/${encodeURIComponent(id)}/` : 'folders/', id ? 'PATCH' : 'POST', { name })
  return body
}

export async function deleteFolder(id: string): Promise<void> {
  await request(`folders/${encodeURIComponent(id)}/`, 'DELETE')
}
