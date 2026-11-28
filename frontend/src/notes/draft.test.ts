import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { ApiError } from '../api'
import { copyText, DraftController, type Draft, type Envelope, type Save } from './draft'

const doc = (text = '') => ({ type: 'doc', content: [{ type: 'paragraph', ...(text ? { content: [{ type: 'text', text }] } : {}) }] })
const draft = (title: string): Draft => ({ title, content: doc(title) })
const result = (title = 'original', version = 1, id = 'a'): Envelope => ({ note: { ...draft(title), id, version, updated_at: '2026-11-17T00:00:00Z', trashed_at: null, folder: null, is_favourite: false }, etag: `"${id}:${version}"` })
function deferred<T>() { let resolve!: (value: T) => void; let reject!: (error: Error) => void; const promise = new Promise<T>((yes, no) => { resolve = yes; reject = no }); return { promise, resolve, reject } }
function setup(save: Save = vi.fn().mockResolvedValue(result('edited', 2))) { const controller = new DraftController(save); controller.owner = 'alice'; controller.open(result()); return controller }

beforeEach(() => vi.useFakeTimers())
afterEach(() => vi.useRealTimers())

describe('draft ownership and autosave', () => {
  it('debounces rapid edits for 800 ms and sends only the latest snapshot', async () => {
    const save = vi.fn().mockResolvedValue(result('third', 2)); const controller = setup(save)
    controller.edit(draft('first')); await vi.advanceTimersByTimeAsync(400)
    controller.edit(draft('second')); controller.edit(draft('third'))
    await vi.advanceTimersByTimeAsync(799); expect(save).not.toHaveBeenCalled()
    await vi.advanceTimersByTimeAsync(1)
    expect(save).toHaveBeenCalledExactlyOnceWith('a', draft('third'), '"a:1"', expect.any(AbortSignal))
    expect(controller.getSnapshot().status).toBe('saved'); expect(controller.dirty).toBe(false)
  })
  it('keeps newer typing during a delayed acknowledgement and coalesces one follow-up', async () => {
    const first = deferred<Envelope>(); const second = deferred<Envelope>()
    const save = vi.fn().mockReturnValueOnce(first.promise).mockReturnValueOnce(second.promise)
    const controller = setup(save); controller.edit(draft('first')); const flushing = controller.flush()
    controller.edit(draft('second')); controller.edit(draft('third')); await vi.advanceTimersByTimeAsync(2000)
    expect(save).toHaveBeenCalledTimes(1)
    first.resolve(result('first', 2)); await vi.advanceTimersByTimeAsync(0)
    expect(controller.getSnapshot().draft?.title).toBe('third')
    expect(save).toHaveBeenCalledTimes(2); expect(save.mock.calls[1][2]).toBe('"a:2"')
    second.resolve(result('third', 3)); expect(await flushing).toBe(true)
    expect(controller.getSnapshot().draft?.title).toBe('third'); expect(controller.getSnapshot().etag).toBe('"a:3"')
  })
  it('deduplicates navigation flushes while a save is in flight', async () => {
    const response = deferred<Envelope>(); const save = vi.fn().mockReturnValue(response.promise)
    const controller = setup(save); controller.edit(draft('edited'))
    const one = controller.flush(); const two = controller.flush()
    expect(save).toHaveBeenCalledTimes(1); response.resolve(result('edited', 2))
    expect(await one).toBe(true); expect(await two).toBe(true)
  })
  it('retains the draft on network failure, blocks navigation and retries without retyping', async () => {
    const save = vi.fn().mockRejectedValueOnce(new Error('Offline')).mockResolvedValueOnce(result('retained', 2))
    const controller = setup(save); controller.edit(draft('retained'))
    expect(await controller.flush()).toBe(false); expect(controller.getSnapshot().status).toBe('error')
    expect(controller.getSnapshot().draft?.title).toBe('retained')
    await vi.advanceTimersByTimeAsync(5000); expect(save).toHaveBeenCalledTimes(1)
    expect(await controller.flush()).toBe(true); expect(controller.dirty).toBe(false)
  })
  it('does not resume failed saves merely because more text is typed', async () => {
    const save = vi.fn().mockRejectedValue(new Error('Offline')); const controller = setup(save)
    controller.edit(draft('first')); await controller.flush(); controller.edit(draft('second'))
    await vi.advanceTimersByTimeAsync(5000); expect(save).toHaveBeenCalledTimes(1); expect(controller.getSnapshot().status).toBe('error')
  })
  it('stops automatic retries on conflict and leaves text available to copy at full quota', async () => {
    const save = vi.fn().mockRejectedValue(new ApiError('Conflict', 412, 'precondition_failed')); const controller = setup(save)
    controller.edit(draft('my unsaved work')); expect(await controller.flush()).toBe(false)
    controller.edit(draft('still mine')); await vi.advanceTimersByTimeAsync(5000)
    expect(await controller.flush()).toBe(false); expect(save).toHaveBeenCalledTimes(1)
    expect(copyText(controller.getSnapshot().draft!)).toContain('still mine')
    controller.open(result('other tab won', 25)); expect(controller.getSnapshot().draft?.title).toBe('other tab won'); expect(controller.dirty).toBe(false)
  })
  it('ignores background refetches for the active note and a different note while dirty', () => {
    const controller = setup(); controller.edit(draft('dirty'))
    controller.receive(result('background', 9)); controller.receive(result('wrong note', 9, 'b'))
    expect(controller.getSnapshot().draft?.title).toBe('dirty'); expect(controller.getSnapshot().note?.id).toBe('a')
  })
  it('ignores a late old-note acknowledgement after explicit discard and opening another note', async () => {
    const late = deferred<Envelope>(); const controller = setup(vi.fn().mockReturnValue(late.promise))
    controller.edit(draft('old')); const pending = controller.flush(); controller.open(result('new', 1, 'b'))
    late.resolve(result('old', 2)); expect(await pending).toBe(false)
    expect(controller.getSnapshot().note?.id).toBe('b'); expect(controller.getSnapshot().draft?.title).toBe('new')
  })
  it('keeps a draft on expiry and never sends it after account change', async () => {
    const save = vi.fn().mockRejectedValue(new ApiError('Sign in', 401, 'authentication_required')); const controller = setup(save)
    controller.edit(draft('private')); expect(await controller.flush()).toBe(false)
    expect(controller.getSnapshot().status).toBe('expired'); expect(copyText(controller.getSnapshot().draft!)).toContain('private')
    controller.owner = 'bob'; controller.edit(draft('new account')); expect(await controller.flush()).toBe(false)
    expect(save).toHaveBeenCalledTimes(1)
    controller.clear(); controller.open(result('bob note', 1, 'b')); expect(controller.dirty).toBe(false)
  })
  it('cancels the timer and discards stale in-flight replies on session change', async () => {
    const late = deferred<Envelope>(); const save = vi.fn().mockReturnValue(late.promise); const controller = setup(save)
    controller.edit(draft('private')); const pending = controller.flush(); controller.expire()
    late.resolve(result('private', 2)); expect(await pending).toBe(false)
    expect(controller.getSnapshot().status).toBe('expired'); expect(controller.dirty).toBe(true)
    await vi.advanceTimersByTimeAsync(5000); expect(save).toHaveBeenCalledTimes(1)
  })
  it('flushes before the debounce deadline when navigating', async () => {
    const save = vi.fn().mockResolvedValue(result('navigate', 2)); const controller = setup(save)
    controller.edit(draft('navigate')); expect(await controller.flush()).toBe(true)
    expect(save).toHaveBeenCalledTimes(1); await vi.advanceTimersByTimeAsync(1000); expect(save).toHaveBeenCalledTimes(1)
  })
  it('flushes before a note action and uses the revision acknowledged by the save', async () => {
    const save = setup()
    save.edit(draft('edited'))
    const moved = result('edited', 3)
    moved.note.folder = 'travel'
    const action = vi.fn().mockResolvedValue(moved)
    expect(await save.change('a', action)).toBe(moved)
    expect(action).toHaveBeenCalledExactlyOnceWith('"a:2"')
    expect(save.getSnapshot().etag).toBe('"a:3"')
    expect(save.getSnapshot().draft?.title).toBe('edited')
  })
  it('does not send a note action after failed autosave and retains the draft', async () => {
    const controller = setup(vi.fn().mockRejectedValue(new Error('Offline')))
    controller.edit(draft('retain before Trash'))
    const action = vi.fn()
    expect(await controller.change('a', action)).toBeUndefined()
    expect(action).not.toHaveBeenCalled()
    expect(controller.getSnapshot().draft?.title).toBe('retain before Trash')
  })
  it('keeps the open text on a stale lifecycle action even when there is no pending save', async () => {
    const controller = setup()
    const action = vi.fn().mockRejectedValue(new ApiError('Conflict', 412, 'precondition_failed'))
    expect(await controller.change('a', action)).toBeUndefined()
    expect(controller.getSnapshot().status).toBe('conflict')
    expect(controller.getSnapshot().draft?.title).toBe('original')
  })
})
