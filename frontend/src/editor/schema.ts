import { getSchema, type JSONContent } from '@tiptap/core'
import Document from '@tiptap/extension-document'
import Paragraph from '@tiptap/extension-paragraph'
import Text from '@tiptap/extension-text'
import HardBreak from '@tiptap/extension-hard-break'
import Heading from '@tiptap/extension-heading'
import { OrderedList, BulletList, ListItem } from '@tiptap/extension-list'
import Bold from '@tiptap/extension-bold'
import Italic from '@tiptap/extension-italic'
import Link from '@tiptap/extension-link'

export const EMPTY_DOCUMENT = { type: 'doc', content: [{ type: 'paragraph' }] }

export function isAllowedHref(href: unknown): href is string {
  if (typeof href !== 'string' || !/^https?:\/\//i.test(href) || /[\s\p{C}\\]/u.test(href)) return false
  try {
    const url = new URL(href)
    const authority = /^https?:\/\/([^/?#]*)/i.exec(href)?.[1] ?? ''
    if (!authority || /[%@]/.test(authority)) return false
    const host = url.hostname
    if (!host || host.length > 253 || host.includes('%')) return false
    const originalHost = authority.split(':')[0].replace(/\.$/, '')
    if (/^\d+\.\d+\.\d+\.\d+$/.test(host) && originalHost !== host) return false
    if (!host.startsWith('[') && !host.replace(/\.$/, '').split('.').every(label => /^[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?$/i.test(label))) return false
    return ['http:', 'https:'].includes(url.protocol) && !url.username && !url.password
  } catch { return false }
}

const SafeLink = Link.extend({
  // Link's normal target/rel/class/title attributes must never enter stored JSON.
  addAttributes() {
    return { href: { default: null, parseHTML: element => element.getAttribute('href') } }
  },
  renderHTML({ HTMLAttributes }) {
    if (!isAllowedHref(HTMLAttributes.href)) return ['span', {}, 0]
    return ['a', { href: HTMLAttributes.href, target: '_blank', rel: 'noopener noreferrer nofollow' }, 0]
  },
}).configure({
  openOnClick: false, autolink: false, linkOnPaste: false,
  protocols: ['http', 'https'], isAllowedUri: isAllowedHref,
})

const SafeOrderedList = OrderedList.extend({
  addAttributes() {
    return { start: {
      default: 1,
      parseHTML: element => {
        const value = element.getAttribute('start') ?? '1'
        const start = Number(value)
        return /^\d+$/.test(value) && Number.isInteger(start) && start >= 1 && start <= 2147483647 ? start : 1
      },
    } }
  },
})

export const editorExtensions = [
  Document, Paragraph, Text, HardBreak.extend({ marks: '' }).configure({ keepMarks: false }), Heading.configure({ levels: [2, 3] }),
  SafeOrderedList, BulletList, ListItem, Bold, Italic, SafeLink,
]
// 2B can pass these options to Tiptap without injecting inline CSS under the CSP.
export const editorOptions = { extensions: editorExtensions, injectCSS: false, enableContentCheck: true }
export const editorSchema = getSchema(editorExtensions)


const blocks = ['paragraph', 'heading', 'bulletList', 'orderedList']
const inline = ['text', 'hardBreak']
function fail(): never { throw new Error('Invalid editor document') }
function record(value: unknown): Record<string, unknown> {
  if (!value || typeof value !== 'object' || Array.isArray(value)) fail()
  return value as Record<string, unknown>
}
function keys(value: Record<string, unknown>, allowed: string[]) {
  if (Object.keys(value).some(key => !allowed.includes(key))) fail()
}
/** Strict JSON boundary; ProseMirror alone silently ignores unknown attributes. */
export function validateDocument(value: unknown): JSONContent {
  if (new TextEncoder().encode(JSON.stringify(value)).length > 65536) fail()
  let count = 0, chars = 0
  const parts: string[] = []
  function visit(value: unknown, depth: number): JSONContent {
    if (++count > 2000 || depth > 20) fail()
    const node = record(value)
    keys(node, ['type', 'content', 'attrs', 'text', 'marks'])
    const type = node.type
    if (typeof type !== 'string' || !['doc', ...blocks, ...inline, 'listItem'].includes(type)) fail()
    if ('text' in node && type !== 'text') fail()
    if ('marks' in node && type !== 'text') fail()
    const result: JSONContent = { type }
    if ('attrs' in node) {
      if (type !== 'heading' && type !== 'orderedList') fail()
      const attrs = record(node.attrs)
      keys(attrs, type === 'heading' ? ['level'] : type === 'orderedList' ? ['start'] : [])
      if (type === 'heading' && ![2, 3].includes(attrs.level as number)) fail()
      if (type === 'orderedList' && 'start' in attrs && (!Number.isInteger(attrs.start) || Number(attrs.start) < 1 || Number(attrs.start) > 2147483647)) fail()
    }
    if (type === 'heading') {
      if (!('attrs' in node)) fail()
      result.attrs = { level: record(node.attrs).level }
    }
    if (type === 'orderedList') result.attrs = { start: 'attrs' in node ? record(node.attrs).start ?? 1 : 1 }
    if (type === 'text') {
      if (typeof node.text !== 'string' || !node.text || /[\u0000\uD800-\uDFFF]/u.test(node.text)) fail()
      chars += Array.from(node.text).length
      result.text = node.text
      parts.push(node.text)
      if ('content' in node) fail()
      if ('marks' in node) {
        if (!Array.isArray(node.marks)) fail()
        const seen = new Set()
        result.marks = node.marks.map(value => {
          const mark = record(value)
          keys(mark, ['type', 'attrs'])
          if (!['bold', 'italic', 'link'].includes(mark.type as string) || seen.has(mark.type)) fail()
          seen.add(mark.type)
          if (mark.type === 'link') {
            const attrs = record(mark.attrs)
            keys(attrs, ['href'])
            if (!isAllowedHref(attrs.href)) fail()
            return { type: 'link', attrs: { href: attrs.href } }
          }
          if ('attrs' in mark) fail()
          return { type: mark.type as string }
        }).sort((a, b) => a.type.localeCompare(b.type))
        if (!result.marks.length) delete result.marks
      }
    } else if (type === 'hardBreak') {
      parts.push('\n')
      if ('content' in node) fail()
    } else {
      const content = node.content === undefined ? [] : node.content
      if (!Array.isArray(content)) fail()
      const children = content.map(child => visit(child, depth + 1))
      const allowed = type === 'doc' || type === 'listItem' ? blocks : ['bulletList', 'orderedList'].includes(type) ? ['listItem'] : inline
      if (children.some(child => !allowed.includes(child.type!))) fail()
      if ((type === 'doc' || type === 'listItem' || type.endsWith('List')) && !children.length) fail()
      if (type === 'listItem' && children[0]?.type !== 'paragraph') fail()
      if (children.length) result.content = children
      if (type === 'paragraph' || type === 'heading') parts.push('\n')
    }
    return result
  }
  if (record(value).type !== 'doc') fail()
  const canonical = visit(value, 1)
  if (Array.from(parts.join('').replace(/\n+$/, '')).length > 10000 || chars > 10000 || new TextEncoder().encode(JSON.stringify(canonical)).length > 65536) fail()
  editorSchema.nodeFromJSON(canonical).check()
  return canonical
}
