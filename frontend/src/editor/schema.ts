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
function nodeType(node: Record<string, unknown>): string {
  const type = node.type
  if (typeof type !== 'string' || !['doc', ...blocks, ...inline, 'listItem'].includes(type)) fail()
  if ('text' in node && type !== 'text') fail()
  if ('marks' in node && type !== 'text') fail()
  return type
}

function attributes(node: Record<string, unknown>, type: string): JSONContent['attrs'] {
  if (!('attrs' in node)) {
    if (type === 'heading') fail()
    if (type === 'orderedList') return { start: 1 }
    return undefined
  }
  if (type !== 'heading' && type !== 'orderedList') fail()
  const attrs = record(node.attrs)
  if (type === 'heading') {
    keys(attrs, ['level'])
    if (![2, 3].includes(attrs.level as number)) fail()
    return { level: attrs.level }
  }
  keys(attrs, ['start'])
  if ('start' in attrs && (!Number.isInteger(attrs.start) || Number(attrs.start) < 1 || Number(attrs.start) > 2147483647)) fail()
  return { start: attrs.start ?? 1 }
}

function canonicalMark(value: unknown, seen: Set<unknown>): { type: string, attrs?: Record<string, unknown> } {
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
}

function canonicalMarks(value: unknown): JSONContent['marks'] {
  if (!Array.isArray(value)) fail()
  const seen = new Set<unknown>()
  const marks = value.map(mark => canonicalMark(mark, seen)).sort((a, b) => a.type.localeCompare(b.type))
  return marks.length ? marks : undefined
}

function allowedChildren(type: string): string[] {
  if (type === 'doc' || type === 'listItem') return blocks
  if (type === 'bulletList' || type === 'orderedList') return ['listItem']
  return inline
}

function checkChildren(type: string, children: JSONContent[]) {
  const allowed = allowedChildren(type)
  if (children.some(child => !allowed.includes(child.type!))) fail()
  if ((type === 'doc' || type === 'listItem' || type.endsWith('List')) && !children.length) fail()
  if (type === 'listItem' && children[0]?.type !== 'paragraph') fail()
}

function withoutTrailingNewlines(value: string): string {
  let end = value.length
  while (end > 0 && value.codePointAt(end - 1) === 10) end--
  return value.slice(0, end)
}

function encodedSize(value: unknown): number {
  return new TextEncoder().encode(JSON.stringify(value)).length
}

class DocumentValidator {
  count = 0
  chars = 0
  parts: string[] = []

  visit(value: unknown, depth: number): JSONContent {
    if (++this.count > 2000 || depth > 20) fail()
    const node = record(value)
    keys(node, ['type', 'content', 'attrs', 'text', 'marks'])
    const type = nodeType(node)
    const result: JSONContent = { type }
    const attrs = attributes(node, type)
    if (attrs !== undefined) result.attrs = attrs
    if (type === 'text') return this.text(node, result)
    if (type === 'hardBreak') {
      this.parts.push('\n')
      if ('content' in node) fail()
      return result
    }
    return this.block(node, result, depth)
  }

  text(node: Record<string, unknown>, result: JSONContent): JSONContent {
    const text = node.text
    if (typeof text !== 'string' || !text || text.includes(String.fromCodePoint(0)) || /[\uD800-\uDFFF]/u.test(text)) fail()
    this.chars += Array.from(text).length
    result.text = text
    this.parts.push(text)
    if ('content' in node) fail()
    if ('marks' in node) {
      const marks = canonicalMarks(node.marks)
      if (marks !== undefined) result.marks = marks
    }
    return result
  }

  block(node: Record<string, unknown>, result: JSONContent, depth: number): JSONContent {
    const content = node.content === undefined ? [] : node.content
    if (!Array.isArray(content)) fail()
    const children = content.map(child => this.visit(child, depth + 1))
    checkChildren(result.type!, children)
    if (children.length) result.content = children
    if (result.type === 'paragraph' || result.type === 'heading') this.parts.push('\n')
    return result
  }

  checkLimits(canonical: JSONContent) {
    const plainText = withoutTrailingNewlines(this.parts.join(''))
    if (Array.from(plainText).length > 10000 || this.chars > 10000 || encodedSize(canonical) > 65536) fail()
  }
}

/** Strict JSON boundary; ProseMirror alone silently ignores unknown attributes. */
export function validateDocument(value: unknown): JSONContent {
  if (encodedSize(value) > 65536) fail()
  if (record(value).type !== 'doc') fail()
  const validator = new DocumentValidator()
  const canonical = validator.visit(value, 1)
  validator.checkLimits(canonical)
  editorSchema.nodeFromJSON(canonical).check()
  return canonical
}
