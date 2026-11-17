import { readFileSync } from 'node:fs'
import { test } from 'node:test'
import assert from 'node:assert/strict'
import { JSDOM } from 'jsdom'
import { DOMParser, DOMSerializer } from '@tiptap/pm/model'
import { editorSchema, editorOptions, EMPTY_DOCUMENT, validateDocument, isAllowedHref } from './schema.ts'
const fixtures = JSON.parse(readFileSync(new URL('../../../shared/editor-fixtures.json', import.meta.url)))
const dom = new JSDOM('<!doctype html><html><body></body></html>')
const document = dom.window.document
function parse(html) {
  const container = document.createElement('div'); container.innerHTML = html
  return DOMParser.fromSchema(editorSchema).parse(container)
}
function html(node) {
  const container = document.createElement('div')
  container.append(DOMSerializer.fromSchema(editorSchema).serializeFragment(node.content, { document }))
  return container.innerHTML
}
test('default and CSP-safe options', () => {
  assert.deepEqual(EMPTY_DOCUMENT, fixtures.empty_document)
  assert.equal(editorOptions.injectCSS, false)
  assert.deepEqual(Object.keys(editorSchema.nodes).sort(), ['bulletList','doc','hardBreak','heading','listItem','orderedList','paragraph','text'].sort())
})
for (const fixture of fixtures.valid) test(`round trip: ${fixture.name}`, () => {
  const canonical = validateDocument(fixture.document)
  const node = editorSchema.nodeFromJSON(canonical); node.check()
  assert.deepEqual(validateDocument(node.toJSON()), canonical)
  assert.deepEqual(validateDocument(parse(html(node)).toJSON()), canonical)
})
for (const fixture of fixtures.invalid) test(`reject: ${fixture.name}`, () => {
  assert.throws(() => validateDocument(fixture.document))
})
test('paste strips embeds, attributes, unsupported formatting and unsafe links', () => {
  const node = parse('<p style="color:red" onclick="alert(1)"><u>Plain</u><a href="javascript:alert(1)">unsafe</a><a href="https://example.com" target="_self" rel="opener" class="x" style="color:red">safe</a><img src="x"><iframe src="https://example.com"></iframe><script>alert(1)</script></p><ol type="I" style="color:red" start="-2"><li>Item</li></ol>')
  validateDocument(node.toJSON())
  const output = html(node)
  assert.doesNotMatch(output, /style=|onclick=|<u|<img|<iframe|<script|javascript:|class=|type=/)
  assert.match(output, /<a href="https:\/\/example.com" target="_blank" rel="noopener noreferrer nofollow">safe<\/a>/)
  const link = node.toJSON().content[0].content.find(item => item.marks)?.marks[0]
  assert.deepEqual(JSON.parse(JSON.stringify(link)), { type: 'link', attrs: { href: 'https://example.com' } })
})
test('limits and URL edge cases', () => {
  for (const href of ['https://u@example.com', 'https://example.com/\n', 'https://example.com/\u007f']) assert.equal(isAllowedHref(href), false)
  assert.throws(() => validateDocument({type:'doc',content:[{type:'paragraph',content:[{type:'text',text:'x'.repeat(10001)}]}]}))
  assert.throws(() => validateDocument({type:'doc',content:Array.from({length:2000},()=>({type:'paragraph'}))}))
})
test('strict attributes, depth, Unicode and encoding limits', () => {
  for (const node of [
    {type:'paragraph',attrs:{}},
    {type:'paragraph',content:[{type:'hardBreak',marks:[{type:'bold'}]}]},
    {type:'paragraph',content:[{type:'text',text:'x',attrs:{}}]},
    {type:'paragraph',content:[{type:'text',text:'x',marks:[{type:'bold',attrs:{}}]}]},
    {type:'paragraph',content:[{type:'text',text:'\ud800'}]},
  ]) assert.throws(() => validateDocument({type:'doc',content:[node]}))
  validateDocument({type:'doc',content:[{type:'paragraph',content:[{type:'text',text:'😀'.repeat(10000)}]}]})
  let nested = {type:'paragraph'}
  for (let i=0; i<11; i++) nested = {type:'bulletList',content:[{type:'listItem',content:[{type:'paragraph'},nested]}]}
  assert.throws(() => validateDocument({type:'doc',content:[nested]}))
  assert.throws(() => validateDocument({type:'doc',content:[{type:'paragraph',content:[{type:'text',text:'"'.repeat(10000),marks:[{type:'link',attrs:{href:'https://example.com/'+ 'x'.repeat(50000)}}]}]}]}))
})
