import { test, expect, type BrowserContext, type Page } from '@playwright/test'
import { randomBytes } from 'node:crypto'

// Disposable real accounts, no admin fixtures or throttle resets. Traces are disabled.
const username = `writecheck_${randomBytes(6).toString('hex')}`
const password = randomBytes(24).toString('base64url')
let context: BrowserContext
let page: Page
let noteUrl: string
let token: string

test.describe.configure({ mode: 'serial' })
test.beforeAll(async ({ browser }) => {
  context = await browser.newContext({ baseURL: process.env.NOTES_ORIGIN ?? 'http://127.0.0.1:8000', permissions: ['clipboard-read', 'clipboard-write'] })
  page = await context.newPage()
  await page.goto('/signup')
  await page.getByLabel('Username', { exact: true }).fill(username)
  await page.getByLabel('Password', { exact: true }).fill(password)
  await page.getByRole('button', { name: 'Create account', exact: true }).click()
  await expect(page.getByRole('heading', { name: 'All notes', exact: true })).toBeVisible()
})
test.afterAll(async () => {
  if (!context) return
  try {
    token = (await (await context.request.get('/api/auth/csrf/')).json()).csrf_token
    const response = await context.request.delete('/api/auth/account/', { headers: { 'X-CSRFToken': token, Origin: new URL(page.url()).origin }, data: { current_password: password, confirm: true } })
    expect(response.ok(), 'disposable account cleanup').toBe(true)
  } finally { await context.close() }
})

test('signup → formatted writing → reload → title/body search', async () => {
  await expect(page.getByRole('heading', { name: 'Room for your ideas' })).toBeVisible()
  await page.getByRole('button', { name: '+ New note', exact: true }).click()
  await page.getByLabel('Note title').fill('A fictional trip')
  const body = page.getByRole('textbox', { name: 'Note body' })
  await body.fill('Coastal writing marker')
  await body.press('ControlOrMeta+a')
  await page.getByRole('button', { name: 'Bold', exact: true }).click()
  await expect(body.locator('strong')).toHaveText('Coastal writing marker')
  await expect(page.getByTestId('save-status')).toHaveText('Saved')
  noteUrl = page.url()
  let openingWrites = 0
  page.on('request', request => { if (request.method() === 'PATCH') openingWrites++ })
  await page.reload()
  await expect(page.getByLabel('Note title')).toHaveValue('A fictional trip')
  await expect(page.getByRole('textbox', { name: 'Note body' }).locator('strong')).toHaveText('Coastal writing marker')
  // Observe a complete debounce interval: mounting/editability must not create writes.
  await page.waitForTimeout(1100)
  expect(openingWrites).toBe(0)
  await page.getByLabel('Search notes', { exact: true }).fill('writing marker')
  await expect(page.locator('.note-summaries strong')).toHaveText(['A fictional trip'])
  await page.getByLabel('Search notes', { exact: true }).fill('no-match-unique')
  await expect(page.getByRole('heading', { name: 'No matching notes' })).toBeVisible()
  await page.getByLabel('Search notes', { exact: true }).fill('')
})

test('Stay in editor cancels navigation even when the pending save later succeeds', async () => {
  let release!: () => void
  const held = new Promise<void>(resolve => { release = resolve })
  await page.route('**/api/notes/*/', async route => {
    if (route.request().method() === 'PATCH') await held
    await route.continue()
  })
  await page.getByRole('textbox', { name: 'Note body' }).fill('Stay here after delayed acknowledgement')
  await page.getByRole('link', { name: 'Settings', exact: true }).click()
  await expect(page.getByRole('alert', { name: 'Unsaved changes' })).toBeVisible()
  await page.getByRole('button', { name: 'Stay in editor' }).click()
  release()
  await expect(page.getByTestId('save-status')).toHaveText('Saved')
  await expect(page).toHaveURL(noteUrl)
  await expect(page.getByRole('textbox', { name: 'Note body' })).toHaveText('Stay here after delayed acknowledgement')
  await page.unroute('**/api/notes/*/')
})

test('failed save retains text and navigation waits for retry', async () => {
  await page.route('**/api/notes/*/', async route => {
    if (route.request().method() === 'PATCH') await route.abort('failed')
    else await route.continue()
  })
  await page.getByRole('textbox', { name: 'Note body' }).fill('Retained after a failed save')
  await expect(page.getByTestId('save-status')).toHaveText("Couldn't save")
  await page.screenshot({ path: '../artifacts/3c/failed-save.png', fullPage: true })
  await page.getByRole('link', { name: 'Settings', exact: true }).click()
  await expect(page.getByRole('alert', { name: 'Unsaved changes' })).toBeVisible()
  await expect(page.getByRole('textbox', { name: 'Note body' })).toHaveText('Retained after a failed save')
  await expect(page).toHaveURL(noteUrl)
  await page.unroute('**/api/notes/*/')
  await page.getByRole('button', { name: 'Retry save and leave' }).click()
  await expect(page.getByRole('heading', { name: 'Your account' })).toBeVisible()
  await page.goto(noteUrl)
  await expect(page.getByRole('textbox', { name: 'Note body' })).toHaveText('Retained after a failed save')
})

test('two tabs conflict at 25-note quota; copy and confirmed reload preserve the winner', async () => {
  token = (await (await context.request.get('/api/auth/csrf/')).json()).csrf_token
  const origin = new URL(page.url()).origin
  for (let index = 0; index < 24; index++) {
    const response = await context.request.post('/api/notes/', { headers: { 'X-CSRFToken': token, Origin: origin }, data: { title: `Fictional quota note ${index}` } })
    expect(response.status()).toBe(201)
  }
  const full = await context.request.post('/api/notes/', { headers: { 'X-CSRFToken': token, Origin: origin }, data: {} })
  expect(full.status()).toBe(409)
  const other = await context.newPage()
  await other.goto(noteUrl)
  await expect(other.getByRole('textbox', { name: 'Note body' })).toBeVisible()
  // Delay a background refetch so this tab demonstrably retains its old revision.
  await other.route('**/api/notes/*/', async route => {
    if (route.request().method() === 'GET') await route.abort('failed')
    else await route.continue()
  })
  await page.getByRole('textbox', { name: 'Note body' }).fill('First tab accepted winner')
  await expect(page.getByTestId('save-status')).not.toHaveText('Saved')
  await expect(page.getByTestId('save-status')).toHaveText('Saved')
  await other.getByRole('textbox', { name: 'Note body' }).fill('Second tab retained draft')
  await expect(other.getByTestId('save-status')).toHaveText('Save conflict')
  await expect(other.getByRole('textbox', { name: 'Note body' })).toHaveText('Second tab retained draft')
  await other.getByRole('button', { name: 'Copy my text' }).click()
  await expect(other.getByLabel('My draft text')).toHaveValue(/Second tab retained draft/)
  await other.unroute('**/api/notes/*/')
  other.once('dialog', dialog => dialog.dismiss())
  await other.getByRole('button', { name: 'Reload saved version' }).click()
  await expect(other.getByRole('textbox', { name: 'Note body' })).toHaveText('Second tab retained draft')
  other.once('dialog', dialog => dialog.accept())
  await other.getByRole('button', { name: 'Reload saved version' }).click()
  await expect(other.getByRole('textbox', { name: 'Note body' })).toHaveText('First tab accepted winner')
  await expect(other.getByTestId('save-status')).toHaveText('Saved')
  await other.close()
})

test('narrow view opens one pane, Back flushes pending edits, and has no horizontal overflow', async () => {
  await page.setViewportSize({ width: 390, height: 844 })
  await page.getByRole('textbox', { name: 'Note body' }).fill('Narrow view flushed text')
  await page.getByRole('button', { name: 'Back to notes' }).click()
  await expect(page.getByRole('button', { name: '+ New note' })).toBeVisible()
  await expect(page.getByRole('heading', { name: 'Your notes' })).toBeFocused()
  await expect(page.getByRole('textbox', { name: 'Note body' })).toBeHidden()
  await expect(page.locator('.note-summaries strong').filter({ hasText: 'A fictional trip' })).toBeVisible()
  await page.getByRole('button', { name: /A fictional trip/ }).click()
  await expect(page.getByRole('textbox', { name: 'Note body' })).toHaveText('Narrow view flushed text')
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true)
  await page.screenshot({ path: '../artifacts/2b/mobile.png', fullPage: true })
  await page.setViewportSize({ width: 1440, height: 900 })
  await page.screenshot({ path: '../artifacts/2b/desktop.png', fullPage: true })
})

test('folder move and Trash flush edits, and restoring after folder deletion preserves formatting', async () => {
  await page.getByRole('link', { name: 'Folders', exact: true }).click()
  await page.getByRole('button', { name: 'New folder' }).click()
  await page.getByLabel('Folder name').fill('Travel plans')
  await page.getByRole('button', { name: 'Create folder' }).click()
  await expect(page.getByRole('combobox', { name: 'Folder', exact: true }).locator('option:checked')).toHaveText('Travel plans')
  await page.getByRole('button', { name: 'Rename folder' }).click()
  await page.getByLabel('Folder name').fill('Travel archive')
  await page.getByRole('button', { name: 'Save name' }).click()
  await expect(page.getByRole('combobox', { name: 'Folder', exact: true }).locator('option:checked')).toHaveText('Travel archive')
  await page.goto(noteUrl)
  const body = page.getByRole('textbox', { name: 'Note body' })
  await body.fill('Saved before moving folders')
  await page.getByRole('combobox', { name: 'Move to folder', exact: true }).selectOption({ label: 'Travel archive' })
  await page.getByRole('button', { name: 'Move note', exact: true }).click()
  await expect(page.getByRole('combobox', { name: 'Move to folder', exact: true })).toBeEnabled()
  await expect(page.getByRole('button', { name: 'Move note', exact: true })).toBeDisabled()
  await expect(page.getByRole('combobox', { name: 'Move to folder', exact: true }).locator('option:checked')).toHaveText('Travel archive')
  await page.reload()
  await expect(body).toHaveText('Saved before moving folders')
  await expect(page.getByRole('combobox', { name: 'Move to folder', exact: true }).locator('option:checked')).toHaveText('Travel archive')
  const other = await context.newPage()
  await other.goto(noteUrl)
  await expect(other.getByLabel('Note title')).toHaveValue('A fictional trip')
  await other.getByRole('link', { name: 'All notes', exact: true }).click()
  await body.fill('Original northern lantern')
  await body.press('ControlOrMeta+a')
  const bold = page.getByRole('button', { name: 'Bold', exact: true })
  if (await bold.getAttribute('aria-pressed') !== 'true') await bold.click()
  await expect(body.locator('strong')).toHaveText('Original northern lantern')

  await page.route('**/api/notes/*/', route => route.request().method() === 'PATCH' ? route.abort('failed') : route.continue())
  await page.getByRole('button', { name: 'Move to Trash' }).click()
  await expect(page.getByTestId('save-status')).toHaveText("Couldn't save")
  await expect(body.locator('strong')).toHaveText('Original northern lantern')
  await page.unroute('**/api/notes/*/')
  await page.getByRole('button', { name: 'Move to Trash' }).click()
  await expect(page.getByRole('button', { name: /A fictional trip/ })).toHaveCount(0)
  await other.getByRole('link', { name: 'Trash', exact: true }).click()
  await other.getByRole('button', { name: /A fictional trip/ }).click()
  await expect(other.getByRole('textbox', { name: 'Note body' })).toHaveAttribute('contenteditable', 'false')
  await other.close()
  await page.getByRole('link', { name: 'Folders', exact: true }).click()
  await page.getByRole('combobox', { name: 'Folder', exact: true }).selectOption({ label: 'Travel archive' })
  page.once('dialog', dialog => dialog.accept())
  await page.getByRole('button', { name: 'Delete folder' }).click()
  await expect(page.getByRole('combobox', { name: 'Folder', exact: true }).locator('option:checked')).toHaveText('No folder')
  await page.getByRole('link', { name: 'Trash', exact: true }).click()
  await page.getByRole('button', { name: /A fictional trip/ }).click()
  await expect(body).toHaveAttribute('contenteditable', 'false')
  await expect(body.locator('strong')).toHaveText('Original northern lantern')
  await expect(page.getByRole('heading', { name: 'A fictional trip', exact: true })).toBeVisible()
  await expect(page.getByRole('textbox', { name: 'Note title' })).toHaveCount(0)
  await expect(page.getByRole('button', { name: 'Bold', exact: true })).toHaveCount(0)
  await page.screenshot({ path: '../artifacts/3a/desktop.png', fullPage: true })
  const detailPath = '/api/notes/' + new URL(noteUrl).searchParams.get('note') + '/'
  let releaseRead!: () => void
  let readCaptured!: () => void
  const holdRead = new Promise<void>(resolve => { releaseRead = resolve })
  const captured = new Promise<void>(resolve => { readCaptured = resolve })
  let intercept = true
  await page.route('**' + detailPath, async route => {
    if (!intercept || route.request().method() !== 'GET') return route.continue()
    intercept = false
    const response = await route.fetch()
    readCaptured()
    await holdRead
    await route.fulfill({ response }).catch(() => { /* Restore can cancel this superseded read. */ })
  })
  try {
    await page.evaluate(() => window.dispatchEvent(new Event('visibilitychange')))
    await captured
    await page.getByRole('button', { name: 'Restore note' }).click()
    await expect(page).toHaveURL(/workspace\/folders\?folder=none/)
  } finally {
    releaseRead()
    await page.unroute('**' + detailPath)
  }
  await expect(page.getByRole('combobox', { name: 'Move to folder', exact: true }).locator('option:checked')).toHaveText('No folder')
  await page.reload()
  await page.getByLabel('Search notes', { exact: true }).fill('northern lantern')
  await expect(page.locator('.note-summaries strong')).toHaveText(['A fictional trip'])
  await expect(body.locator('strong')).toHaveText('Original northern lantern')
})

test('quota links to Trash, and confirmed permanent deletion frees one note slot', async () => {
  await page.goto('/workspace/notes')
  await page.getByRole('button', { name: '+ New note', exact: true }).click()
  await expect(page.getByRole('link', { name: 'Go to Trash' })).toBeVisible()
  await page.screenshot({ path: '../artifacts/3c/quota.png', fullPage: true })
  await page.getByRole('link', { name: 'Go to Trash' }).click()
  await expect(page.getByRole('heading', { name: 'Trash is empty' })).toBeVisible()
  await page.getByRole('link', { name: 'All notes', exact: true }).click()
  await page.getByRole('button', { name: /Fictional quota note 0/ }).click()
  await page.getByRole('button', { name: 'Move to Trash' }).click()
  await page.getByRole('link', { name: 'Trash', exact: true }).click()
  await page.getByRole('button', { name: /Fictional quota note 0/ }).click()
  await page.setViewportSize({ width: 390, height: 844 })
  await expect(page.getByRole('button', { name: 'Restore note' })).toBeVisible()
  await page.screenshot({ path: '../artifacts/3a/mobile.png', fullPage: true })
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true)
  const remove = page.getByRole('button', { name: 'Delete permanently' })
  page.once('dialog', dialog => dialog.dismiss())
  await remove.click()
  await expect(remove).toBeVisible()
  page.once('dialog', dialog => dialog.accept())
  await remove.click()
  await expect(page.getByRole('heading', { name: 'Trash is empty' })).toBeVisible()
  await page.getByLabel('Workspace view').selectOption('/workspace/notes')
  await page.getByRole('button', { name: '+ New note', exact: true }).click()
  await expect(page.getByLabel('Note title')).toHaveValue('Untitled note')
  await page.setViewportSize({ width: 1440, height: 900 })
  await page.goto(noteUrl)
})

test('account settings submit the displayed identity and clear rejected credentials', async () => {
  await page.getByRole('link', { name: 'Settings', exact: true }).click()
  await expect(page.getByRole('heading', { name: 'Your account' })).toBeVisible()
  const changed = 'Your account changed. Reload your settings and try again.'
  const observed: unknown[] = []
  for (const path of ['change-password', 'account']) {
    await page.route(`**/api/auth/${path}/`, route => {
      observed.push(route.request().postDataJSON().username)
      return route.fulfill({ status: 409, json: { code: 'account_changed', detail: changed } })
    })
  }
  const changeForm = page.getByRole('heading', { name: 'Change password', exact: true }).locator('..')
  await changeForm.getByLabel('Current password').fill(password)
  await changeForm.getByLabel('New password').fill('Another fictional passphrase just for this test.')
  await changeForm.getByRole('button').click()
  await expect(page.getByRole('alert')).toHaveText(changed)
  await expect(changeForm.getByLabel('Current password')).toHaveValue('')
  const deleteForm = page.getByRole('heading', { name: 'Delete account', exact: true }).locator('..')
  await deleteForm.getByLabel('Current password').fill(password)
  await deleteForm.getByRole('checkbox').check()
  await deleteForm.getByRole('button').click()
  await expect(page.getByRole('alert')).toHaveText(changed)
  await expect(deleteForm.getByRole('checkbox')).not.toBeChecked()
  expect(observed).toEqual([username, username])
  await page.unroute('**/api/auth/change-password/')
  await page.unroute('**/api/auth/account/')
  await page.goto(noteUrl)
})

test('session loss pauses saving and offers draft copying before sign-in', async () => {
  await page.route('**/api/notes/*/', async route => {
    if (route.request().method() === 'PATCH') await route.fulfill({ status: 401, contentType: 'application/json', body: JSON.stringify({ detail: 'Sign in to continue.', code: 'authentication_required' }) })
    else await route.continue()
  })
  await page.getByRole('textbox', { name: 'Note body' }).fill('Keep this text when the session ends')
  await expect(page.getByRole('heading', { name: 'Keep your draft' })).toBeVisible()
  await expect(page.getByRole('button', { name: 'Export as text' })).toHaveCount(0)
  await page.getByRole('button', { name: 'Copy my text' }).click()
  await expect(page.getByLabel('My draft text')).toHaveValue(/Keep this text when the session ends/)
  await expect(page.getByRole('button', { name: 'Sign in', exact: true })).toBeHidden()
  page.once('dialog', dialog => dialog.accept())
  await page.getByRole('button', { name: 'Discard draft and continue' }).click()
  await expect(page.getByRole('heading', { name: 'Welcome back' })).toBeVisible()
  await page.unroute('**/api/notes/*/')
})
