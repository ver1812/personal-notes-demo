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
  await expect(page.getByRole('textbox', { name: 'Note body' })).toBeHidden()
  await expect(page.locator('.note-summaries strong').filter({ hasText: 'A fictional trip' })).toBeVisible()
  await page.getByRole('button', { name: /A fictional trip/ }).click()
  await expect(page.getByRole('textbox', { name: 'Note body' })).toHaveText('Narrow view flushed text')
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true)
  await page.screenshot({ path: '../artifacts/2b/mobile.png', fullPage: true })
  await page.setViewportSize({ width: 1440, height: 900 })
  await page.screenshot({ path: '../artifacts/2b/desktop.png', fullPage: true })
})

test('session loss pauses saving and offers draft copying before sign-in', async () => {
  await page.route('**/api/notes/*/', async route => {
    if (route.request().method() === 'PATCH') await route.fulfill({ status: 401, contentType: 'application/json', body: JSON.stringify({ detail: 'Sign in to continue.', code: 'authentication_required' }) })
    else await route.continue()
  })
  await page.getByRole('textbox', { name: 'Note body' }).fill('Keep this text when the session ends')
  await expect(page.getByRole('heading', { name: 'Keep your draft' })).toBeVisible()
  await page.getByRole('button', { name: 'Copy my text' }).click()
  await expect(page.getByLabel('My draft text')).toHaveValue(/Keep this text when the session ends/)
  await expect(page.getByRole('button', { name: 'Sign in', exact: true })).toBeHidden()
  page.once('dialog', dialog => dialog.accept())
  await page.getByRole('button', { name: 'Discard draft and continue' }).click()
  await expect(page.getByRole('heading', { name: 'Welcome back' })).toBeVisible()
  await page.unroute('**/api/notes/*/')
})
