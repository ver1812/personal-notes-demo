import type { JSONContent } from '@tiptap/core'
import { ApiError } from '../api'

export type Draft = { title: string; content: JSONContent }
export type Note = Draft & { id: string; version: number; updated_at: string; trashed_at: string | null; folder: string | null; is_favourite: boolean }
export type Envelope = { note: Note; etag: string }
export type Save = (id: string, draft: Draft, etag: string, signal: AbortSignal) => Promise<Envelope>
export type SaveStatus = 'saved' | 'unsaved' | 'saving' | 'error' | 'conflict' | 'expired'
type State = { note: Note | null; draft: Draft | null; status: SaveStatus; message: string; revision: number; acknowledged: number; etag: string }

/** Owns only the open draft. Fetch/cache responses never own editor text. */
export class DraftController {
  owner: string | null = null
  private state: State = { note: null, draft: null, status: 'saved', message: '', revision: 0, acknowledged: 0, etag: '' }
  private listeners = new Set<() => void>()
  private timer: ReturnType<typeof setTimeout> | undefined
  private pending: Promise<boolean> | undefined
  private generation = 0
  private abort: AbortController | undefined
  private actionGeneration: number | undefined
  constructor(private readonly save: Save, private readonly saved: (note: Note) => void = () => {}) {}
  subscribe = (listener: () => void) => { this.listeners.add(listener); return () => { this.listeners.delete(listener) } }
  getSnapshot = () => this.state
  get dirty() { return this.state.draft !== null && this.state.revision !== this.state.acknowledged }
  private publish(patch: Partial<State>) { this.state = { ...this.state, ...patch }; this.listeners.forEach(listener => listener()) }
  private cancelTimer() { clearTimeout(this.timer); this.timer = undefined }
  open({ note, etag }: Envelope) {
    this.clear()
    this.publish({ note, etag, draft: { title: note.title, content: note.content } })
  }
  /** Refetches must never replace the active draft, including a dirty draft. */
  receive(value: Envelope, reopening = false) {
    if (!this.dirty && (reopening || this.state.note?.id !== value.note.id)) this.open(value)
  }
  edit(draft: Draft) {
    if (!this.state.note || this.state.note.trashed_at || this.state.status === 'expired' || this.actionGeneration === this.generation) return
    const stopped = ['error', 'conflict'].includes(this.state.status)
    this.publish({ draft, revision: this.state.revision + 1, status: stopped ? this.state.status : this.pending ? 'saving' : 'unsaved' })
    this.cancelTimer()
    if (!stopped && !this.pending) this.timer = setTimeout(() => { void this.flush() }, 800)
  }
  expire() {
    this.cancelTimer(); this.abort?.abort(); this.generation++; this.pending = undefined
    this.publish({ status: 'expired', message: 'Your session changed or ended. Copy your draft before continuing.' })
  }
  clear() {
    this.cancelTimer(); this.abort?.abort(); this.generation++; this.pending = undefined
    this.publish({ note: null, draft: null, status: 'saved', message: '', revision: 0, acknowledged: 0, etag: '' })
  }
  async flush(): Promise<boolean> {
    this.cancelTimer()
    if (['conflict', 'expired'].includes(this.state.status)) return false
    if (this.pending) {
      if (!await this.pending) return false
      return this.flush()
    }
    if (!this.dirty) return true
    const { note, draft, revision, etag } = this.state
    const generation = this.generation
    this.abort = new AbortController()
    this.publish({ status: 'saving', message: '' })
    const operation = this.save(note!.id, structuredClone(draft!), etag, this.abort.signal).then(result => {
      if (generation !== this.generation) return false
      // The acknowledgement advances metadata only. It cannot replace newer typing.
      this.publish({ note: result.note, etag: result.etag, acknowledged: revision, status: this.state.revision === revision ? 'saved' : 'unsaved' })
      this.saved(result.note)
      return true
    }).catch((error: unknown) => {
      if (generation !== this.generation) return false
      const status = error instanceof ApiError ? error.status : 0
      this.publish({ status: status === 412 ? 'conflict' : status === 401 ? 'expired' : 'error',
        message: status === 412 ? 'This note changed in another tab. Your draft is safe here.' : error instanceof Error ? error.message : 'Check your connection and try again.' })
      return false
    })
    this.pending = operation
    const success = await operation
    if (generation !== this.generation) return false
    this.pending = undefined
    if (success && this.dirty) return this.flush()
    return success
  }

  async change(id: string, action: (etag: string) => Promise<Envelope | null>): Promise<Envelope | null | undefined> {
    const generation = this.generation
    if (this.state.note?.id !== id || this.actionGeneration === generation) return
    this.actionGeneration = generation
    try {
      if (!await this.flush() || generation !== this.generation) return
      const result = await action(this.state.etag)
      if (generation !== this.generation) return result
      if (result) this.publish({ note: result.note, etag: result.etag })
      else this.clear()
      return result
    } catch (error) {
      if (generation !== this.generation) return
      if (error instanceof ApiError && error.status === 412) {
        this.publish({ status: 'conflict', message: 'This note changed in another tab. Your draft is safe here.' })
        return
      }
      if (error instanceof ApiError && error.status === 401) {
        this.expire()
        return
      }
      throw error
    } finally {
      if (this.actionGeneration === generation) this.actionGeneration = undefined
    }
  }
}

export function copyText(draft: Draft): string {
  const text = (node: JSONContent): string => node.type === 'text' ? node.text ?? '' : node.type === 'hardBreak' ? '\n' :
    (node.content ?? []).map(text).join('') + (['paragraph', 'heading', 'listItem'].includes(node.type ?? '') ? '\n' : '')
  const body = text(draft.content).trimEnd()
  return body ? `${draft.title}\n\n${body}` : draft.title
}
