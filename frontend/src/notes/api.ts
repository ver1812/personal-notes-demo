import { ApiError, mutationHeaders, resetCsrf } from '../api'
import { validateDocument } from '../editor/schema'
import type { Draft, Envelope, Note } from './draft'

export type Summary = Omit<Note, 'content'> & { preview: string }

async function request(path: string, method: string, data?: Partial<Draft>, etag?: string, signal?: AbortSignal) {
  const headers: Record<string, string> = method === 'GET' ? {} : await mutationHeaders()
  if (etag) headers['If-Match'] = etag
  const response = await fetch(`/api/notes/${path}`, { method, headers, signal, credentials: 'same-origin', cache: 'no-store', body: data === undefined ? undefined : JSON.stringify(data) })
  const body = await response.json()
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

export async function listNotes(query: string, signal?: AbortSignal): Promise<Summary[]> {
  const { body } = await request(`?${new URLSearchParams({ view: 'active', q: query })}`, 'GET', undefined, undefined, signal)
  return body.notes
}
export async function getNote(id: string, signal?: AbortSignal): Promise<Envelope> {
  const { body, response } = await request(`${encodeURIComponent(id)}/`, 'GET', undefined, undefined, signal)
  return envelope(body, response)
}
export async function createNote(): Promise<Envelope> {
  const { body, response } = await request('', 'POST', {})
  return envelope(body, response)
}
export async function saveNote(id: string, draft: Draft, etag: string, signal: AbortSignal): Promise<Envelope> {
  let content
  try { content = validateDocument(draft.content) }
  catch { throw new Error('The note exceeds the supported formatting or size limits (10,000 text characters / 64 KiB). Shorten it or copy your text before leaving.') }
  const { body, response } = await request(`${encodeURIComponent(id)}/`, 'PATCH', { title: draft.title, content }, etag, signal)
  return envelope(body, response)
}
