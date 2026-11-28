import { afterEach, describe, expect, it, vi } from 'vitest'
import { resetCsrf } from '../api'
import { EMPTY_DOCUMENT } from '../editor/schema'
import { createNote, getNote, saveNote } from './api'

const note = { id: 'a', title: 'Example', content: EMPTY_DOCUMENT, version: 1, updated_at: '', trashed_at: null, folder: null, is_favourite: false }
const response = (body: unknown, status = 200, headers: Record<string, string> = {}) => new Response(JSON.stringify(body), { status, headers: { 'Content-Type': 'application/json', ...headers } })
afterEach(() => { vi.unstubAllGlobals(); resetCsrf() })

describe('note transport and validation', () => {
  it('requires a delivered strong ETag and never strips a weak prefix', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(response(note, 200, { ETag: 'W/"a:1"' })))
    await expect(getNote('a')).rejects.toThrow('safe save revision')
  })
  it('creates with an explicit empty JSON object and CSRF token', async () => {
    const fetch = vi.fn().mockResolvedValueOnce(response({ csrf_token: 'disposable-token' })).mockResolvedValueOnce(response(note, 201, { ETag: '"a:1"' }))
    vi.stubGlobal('fetch', fetch)
    expect((await createNote()).etag).toBe('"a:1"')
    expect(fetch.mock.calls[1][1]).toMatchObject({ method: 'POST', body: '{}', headers: { 'X-CSRFToken': 'disposable-token' }, credentials: 'same-origin', cache: 'no-store' })
  })
  it('sends the exact revision without transforming it and clears stale CSRF after rejection', async () => {
    const fetch = vi.fn().mockResolvedValueOnce(response({ csrf_token: 'old-token' })).mockResolvedValueOnce(response({ code: 'csrf_failed', detail: 'Refresh your session.' }, 403))
      .mockResolvedValueOnce(response({ csrf_token: 'new-token' })).mockResolvedValueOnce(response({ ...note, version: 2 }, 200, { ETag: '"a:2"' }))
    vi.stubGlobal('fetch', fetch)
    const signal = new AbortController().signal
    await expect(saveNote('a', note, '"a:1"', signal)).rejects.toMatchObject({ status: 403 })
    expect((await saveNote('a', note, '"a:1"', signal)).etag).toBe('"a:2"')
    expect(fetch.mock.calls[3][1].headers).toMatchObject({ 'If-Match': '"a:1"', 'X-CSRFToken': 'new-token' })
  })
  it('rejects unsupported editor data before sending any request', async () => {
    const fetch = vi.fn(); vi.stubGlobal('fetch', fetch)
    await expect(saveNote('a', { ...note, content: { type: 'doc', content: [{ type: 'image' }] } }, '"a:1"', new AbortController().signal)).rejects.toThrow('supported formatting')
    expect(fetch).not.toHaveBeenCalled()
  })
})
