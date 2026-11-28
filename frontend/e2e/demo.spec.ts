import { expect, test, type BrowserContext, type Locator, type Page } from '@playwright/test'
import { expectExport } from './download'

const origin = process.env.NOTES_ORIGIN ?? 'http://127.0.0.1:8000'

async function openDemo(page: Page, keyboard = false) {
  let starts = 0
  page.on('request', request => {
    if (request.method() === 'POST' && new URL(request.url()).pathname === '/api/auth/demo/') starts++
  })
  await page.goto('/')
  await expect(page.getByText('Use fictional sample data only.')).toBeVisible()
  await expect(page.getByText(/expires in 24 hours/)).toBeVisible()
  const start = page.getByRole('button', { name: 'Try demo', exact: true })
  if (keyboard) await activate(page, start)
  else await start.evaluate(button => {
    const trigger = button as HTMLButtonElement
    trigger.click()
    trigger.click()
  })
  await expect(page.getByRole('heading', { name: 'All notes', exact: true })).toBeVisible()
  await expect(page.getByText('Temporary demo workspace.')).toBeVisible()
  await expect(page.locator('.notice time')).toHaveAttribute('datetime', /T/)
  await expect(page.locator('.note-summaries li')).toHaveCount(3)
  expect(starts).toBe(1)
}

async function endDemo(page: Page, context: BrowserContext) {
  page.once('dialog', dialog => dialog.accept())
  await page.getByRole('button', { name: 'End demo' }).click()
  await expect(page.getByRole('button', { name: 'Try demo' })).toBeVisible()
  expect((await (await context.request.get('/api/auth/session/')).json()).authenticated).toBe(false)
}

async function cleanUp(context: BrowserContext) {
  try {
    const session = await (await context.request.get('/api/auth/session/')).json()
    if (!session.authenticated || session.user.account_type !== 'guest') return
    const { csrf_token } = await (await context.request.get('/api/auth/csrf/')).json()
    const response = await context.request.post('/api/auth/demo/end/', {
      headers: { 'X-CSRFToken': csrf_token, Origin: origin },
      data: { username: session.user.username },
    })
    expect(response.ok(), 'disposable guest workspace cleanup').toBe(true)
  } finally {
    await context.close()
  }
}

async function tabTo(page: Page, target: Locator) {
  await expect(target).toBeVisible()
  for (let step = 0; step < 45; step++) {
    if (await target.evaluate(element => element === document.activeElement)) return
    await page.keyboard.press('Tab')
  }
  await expect(target).toBeFocused()
}

async function activate(page: Page, target: Locator) {
  await tabTo(page, target)
  await page.keyboard.press('Enter')
}

let first: BrowserContext
let a: Page
test.describe.configure({ mode: 'serial' })

test.beforeAll(async ({ browser }) => {
  first = await browser.newContext({ baseURL: origin, viewport: { width: 1440, height: 900 } })
  a = await first.newPage()
})
test.afterAll(async () => { if (first) await cleanUp(first) })

test('keyboard demo rehearsal on desktop and mobile', async () => {
  test.setTimeout(90000)
  await openDemo(a, true)
  const button = (name: string | RegExp) => a.getByRole('button', { name, exact: typeof name === 'string' })
  const back = button(/Back to notes/)
  const title = a.getByRole('textbox', { name: 'Note title' })
  const body = a.getByRole('textbox', { name: 'Note body' })
  const search = a.getByRole('searchbox', { name: 'Search notes' })
  const workspace = a.getByRole('combobox', { name: 'Workspace view' })
  const sampleTitle = 'Rehearsal notes for a weekend along the coast with a backup plan for the afternoon rain and a list of ideas for the next visit'
  const sampleText = 'Shoreline rehearsal: bring a notebook and a flask.'

  await activate(a, a.getByRole('link', { name: 'Skip to workspace' }))
  await expect(a.getByRole('main')).toBeFocused()
  await activate(a, a.getByRole('link', { name: 'Folders', exact: true }))
  await activate(a, button('New folder'))
  const folderName = a.getByRole('textbox', { name: 'Folder name' })
  await expect(folderName).toBeFocused()
  await a.keyboard.press('Escape')
  await expect(button('New folder')).toBeFocused()
  await a.keyboard.press('Enter')
  await a.keyboard.insertText('Rainy day ideas')
  await a.keyboard.press('Enter')
  await expect(a.getByRole('combobox', { name: 'Folder', exact: true }).locator('option:checked')).toHaveText('Rainy day ideas')
  await expect(a.getByRole('heading', { name: 'No notes in this folder' })).toBeVisible()
  await a.screenshot({ path: '../artifacts/3c/empty-folder.png', fullPage: true })

  await activate(a, a.getByRole('link', { name: 'All notes', exact: true }))
  let releaseCreate!: () => void
  const heldCreate = new Promise<void>(resolve => { releaseCreate = resolve })
  await a.route('**/api/notes/', async route => {
    if (route.request().method() === 'POST') await heldCreate
    await route.continue()
  })
  try {
    await activate(a, button('+ New note'))
    await tabTo(a, search)
  } finally {
    releaseCreate()
  }
  await expect(title).toBeVisible()
  await a.evaluate(() => new Promise(resolve => requestAnimationFrame(() => resolve(null))))
  await expect(search).toBeFocused()
  await a.unroute('**/api/notes/')
  await activate(a, back)
  await activate(a, button(/Untitled note/))
  await expect(back).toBeFocused()
  await a.keyboard.press('Tab')
  await expect(title).toBeFocused()
  await a.keyboard.press('ControlOrMeta+a')
  await a.keyboard.insertText(sampleTitle)
  await activate(a, button('Bold'))
  await expect(body).toBeFocused()
  await a.keyboard.insertText(sampleText)
  await expect(body.locator('strong')).toHaveText(sampleText)
  await activate(a, button('Link'))
  await expect(a.getByRole('textbox', { name: 'Link URL' })).toBeFocused()
  await a.keyboard.press('Escape')
  await expect(button('Link')).toBeFocused()
  await expect(a.getByTestId('save-status')).toHaveText('Saved')
  const move = a.getByRole('combobox', { name: 'Move to folder' })
  await tabTo(a, move)
  await a.keyboard.press('ArrowDown')
  await expect(move.locator('option:checked')).toHaveText('Ideas')
  const url = a.url()
  const noteId = new URL(url).searchParams.get('note')
  const unfiled = await first.request.get('/api/notes/' + noteId + '/')
  expect((await unfiled.json()).folder).toBeNull()
  await activate(a, button('Move note'))
  await expect(move).toBeEnabled()
  await expect(button('Move note')).toBeDisabled()
  await expect(button('Move note')).toBeFocused()
  await a.reload()
  await expect(body.locator('strong')).toHaveText(sampleText)
  await expect(move.locator('option:checked')).toHaveText('Ideas')
  await a.screenshot({ path: '../artifacts/3c/desktop.png', fullPage: true })
  await activate(a, back)
  await expect(a.getByRole('heading', { name: 'Your notes' })).toBeFocused()
  await tabTo(a, search)
  await a.keyboard.insertText('Shoreline rehearsal')
  await expect(a.locator('.note-summaries strong')).toHaveText([sampleTitle])
  await expect(a.getByRole('status').filter({ hasText: /^1 note$/ })).toBeVisible()

  await a.setViewportSize({ width: 390, height: 844 })
  await a.screenshot({ path: '../artifacts/3c/mobile.png', fullPage: true })
  expect(await a.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true)
  const note = button(/Rehearsal notes for a weekend/)
  await activate(a, note)
  await expect(back).toBeFocused()
  await activate(a, button('Move to Trash'))
  await expect(a.getByRole('heading', { name: 'Your notes' })).toBeFocused()
  await tabTo(a, workspace)
  await a.keyboard.press('End')
  await expect(a.getByRole('heading', { name: 'Trash', exact: true })).toBeVisible()
  await activate(a, note)
  await expect(body).toHaveAttribute('aria-readonly', 'true')
  await expect(a.getByRole('heading', { name: sampleTitle, exact: true })).toBeVisible()
  await a.screenshot({ path: '../artifacts/3c/trash.png', fullPage: true })
  await activate(a, button('Restore note'))
  await expect(back).toBeFocused()
  await expect(body.locator('strong')).toHaveText(sampleText)

  await activate(a, button('Move to Trash'))
  await tabTo(a, workspace)
  await a.keyboard.press('End')
  await expect(a.getByRole('heading', { name: 'Trash', exact: true })).toBeVisible()
  await activate(a, note)
  const remove = button('Delete permanently')
  a.once('dialog', dialog => dialog.dismiss())
  await activate(a, remove)
  await expect(remove).toBeFocused()
  a.once('dialog', dialog => dialog.accept())
  await a.keyboard.press('Enter')
  await expect(a.getByRole('heading', { name: 'Trashed notes' })).toBeFocused()
  await expect(note).toHaveCount(0)

  const finish = button('End demo')
  await tabTo(a, finish)
  a.once('dialog', dialog => process.env.NOTES_REHEARSAL_ONLY === '1' ? dialog.accept() : dialog.dismiss())
  await a.keyboard.press('Enter')
  if (process.env.NOTES_REHEARSAL_ONLY === '1') {
    await expect(button('Try demo')).toBeVisible()
    expect((await (await first.request.get('/api/auth/session/')).json()).authenticated).toBe(false)
  } else {
    await expect(finish).toBeFocused()
    await a.setViewportSize({ width: 1440, height: 900 })
  }
})

test('guest workspaces are isolated across reload, tab close and explicit end', async ({ browser }) => {
  test.setTimeout(90000)
  const second = await browser.newContext({ baseURL: origin, viewport: { width: 390, height: 844 } })
  try {
    const b = await second.newPage()
    const prior = await (await first.request.get('/api/auth/session/')).json()
    if (prior.authenticated) await a.goto('/workspace/notes')
    else await openDemo(a)
    await openDemo(b)
    const aSession = await (await first.request.get('/api/auth/session/')).json()
    const bSession = await (await second.request.get('/api/auth/session/')).json()
    expect(aSession.user.username).not.toBe(bSession.user.username)
    await expect(a.getByRole('link', { name: 'Settings', exact: true })).toHaveCount(0)
    await a.goto('/workspace/settings')
    await expect(a).toHaveURL(/\/workspace\/notes$/)
    await expect(a.getByRole('heading', { name: 'Your account' })).toHaveCount(0)

    await a.getByRole('button', { name: /Coastal walk/ }).click()
    const body = a.getByRole('textbox', { name: 'Note body' })
    await body.fill('Fictional text visible only in the first demo')
    await expect(a.getByTestId('save-status')).not.toHaveText('Saved')
    await expect(a.getByTestId('save-status')).toHaveText('Saved')
    const noteUrl = a.url()
    const id = new URL(noteUrl).searchParams.get('note')
    expect((await second.request.get('/api/notes/' + id + '/')).status()).toBe(404)
    await a.reload()
    await expect(body).toHaveText('Fictional text visible only in the first demo')
    await a.close()
    a = await first.newPage()
    await a.goto(noteUrl)
    await expect(a.getByRole('textbox', { name: 'Note body' })).toHaveText('Fictional text visible only in the first demo')
    await a.screenshot({ path: '../artifacts/3b/desktop.png', fullPage: true })
    await b.screenshot({ path: '../artifacts/3b/mobile.png', fullPage: true })

    a.once('dialog', dialog => dialog.dismiss())
    await a.getByRole('button', { name: 'End demo' }).click()
    await expect(a.getByRole('button', { name: 'End demo' })).toBeVisible()
    const notePath = '**/api/notes/' + id + '/'
    await a.route(notePath, route => route.request().method() === 'PATCH' ? route.abort('failed') : route.continue())
    const draftTitle = '  Café/海: 🐚.  '
    await a.getByRole('textbox', { name: 'Note title' }).fill(draftTitle)
    const draftBody = a.getByRole('textbox', { name: 'Note body' })
    await draftBody.press('ControlOrMeta+a')
    await draftBody.evaluate(editor => {
      const data = new DataTransfer()
      data.setData('text/html', '<p><strong>Tide at dawn 🐚</strong></p><p>海の近く</p>')
      editor.dispatchEvent(new ClipboardEvent('paste', { bubbles: true, cancelable: true, clipboardData: data }))
    })
    await expect(draftBody.locator('p')).toHaveText(['Tide at dawn 🐚', '海の近く'])
    a.once('dialog', dialog => dialog.accept())
    await a.getByRole('button', { name: 'End demo' }).click()
    const leavePrompt = a.getByRole('alert', { name: 'Unsaved changes' })
    await expect(leavePrompt).toBeVisible()
    await expectExport(a, 'Café_海_ 🐚.txt', draftTitle + '\n\nTide at dawn 🐚\n海の近く', "Couldn't save")
    await expect(draftBody.locator('strong').first()).toHaveText('Tide at dawn 🐚')
    await a.unroute(notePath)
    await a.getByRole('button', { name: 'Retry save', exact: true }).click()
    await expect(a.getByTestId('save-status')).toHaveText('Saved')
    let releaseEnd!: () => void
    const heldEnd = new Promise<void>(resolve => { releaseEnd = resolve })
    await a.route('**/api/auth/demo/end/', async route => {
      await heldEnd
      await route.continue()
    })
    const ending = endDemo(a, first)
    try {
      await expect(leavePrompt).toBeHidden()
    } finally {
      releaseEnd()
    }
    await ending
    await b.reload()
    await b.getByRole('button', { name: /Coastal walk/ }).click()
    await expect(b.getByRole('textbox', { name: 'Note body' })).toHaveText(/Pack a picnic/)
    expect((await (await second.request.get('/api/auth/session/')).json()).user.username).toBe(bSession.user.username)
    await endDemo(b, second)
  } finally {
    await cleanUp(second)
  }
})
