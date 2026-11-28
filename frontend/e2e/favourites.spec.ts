import { test, expect, type BrowserContext, type Locator, type Page } from '@playwright/test'
import { randomBytes } from 'node:crypto'

const username = `favecheck_${randomBytes(6).toString('hex')}`
const password = randomBytes(24).toString('base64url')
const origin = process.env.NOTES_ORIGIN ?? 'http://127.0.0.1:8000'
let context: BrowserContext
let page: Page

async function tabTo(target: Locator) {
  for (let step = 0; step < 12; step++) {
    if (await target.evaluate(element => element === document.activeElement)) return
    await page.keyboard.press('Tab')
  }
  await expect(target).toBeFocused()
}

test.describe.configure({ mode: 'serial' })
test.beforeAll(async ({ browser }) => {
  context = await browser.newContext({ baseURL: origin, viewport: { width: 1440, height: 900 } })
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
    const { authenticated } = await (await context.request.get('/api/auth/session/')).json()
    if (!authenticated) return
    const { csrf_token } = await (await context.request.get('/api/auth/csrf/')).json()
    const response = await context.request.delete('/api/auth/account/', {
      headers: { 'X-CSRFToken': csrf_token, Origin: origin },
      data: { username, current_password: password, confirm: true },
    })
    expect(response.ok(), 'disposable account cleanup').toBe(true)
  } finally { await context.close() }
})

test('keyboard favourites on desktop and narrow screens persist, filter and retain folder membership', async () => {
  const all = page.getByRole('link', { name: 'All notes', exact: true })
  const favourites = page.getByRole('link', { name: 'Favourites', exact: true })
  const folderNav = page.getByRole('link', { name: 'Folders', exact: true })
  const workspace = page.getByRole('combobox', { name: 'Workspace view' })
  const search = page.getByRole('searchbox', { name: 'Search notes' })
  const newNote = page.getByRole('button', { name: '+ New note', exact: true })
  const title = page.getByRole('textbox', { name: 'Note title' })
  const body = page.getByRole('textbox', { name: 'Note body' })
  const toggle = page.getByRole('button', { name: 'Favourite', exact: true })
  const listHeading = page.getByRole('heading', { name: 'Favourite notes', exact: true })
  const coastal = page.getByRole('button', { name: /^Coastal sketch / })
  const hillside = page.getByRole('button', { name: /^Hillside sketch / })
  const empty = page.getByRole('heading', { name: 'No favourites yet' })

  await all.focus()
  await page.keyboard.press('Tab')
  await expect(favourites).toBeFocused()
  await page.keyboard.press('Enter')
  await expect(empty).toBeVisible()
  await expect(newNote).toHaveCount(0)

  await folderNav.click()
  await page.getByRole('button', { name: 'New folder' }).click()
  await page.getByRole('textbox', { name: 'Folder name' }).fill('Travel sketches')
  await page.getByRole('button', { name: 'Create folder' }).click()
  await expect(page.getByRole('combobox', { name: 'Folder', exact: true }).locator('option:checked')).toHaveText('Travel sketches')
  await newNote.click()
  await expect(toggle).toHaveAttribute('aria-pressed', 'false')
  const writes: { favourite: boolean; etag: string | undefined }[] = []
  let release!: () => void
  const held = new Promise<void>(resolve => { release = resolve })
  await page.route('**/api/notes/*/', async route => {
    if (route.request().method() === 'PATCH') {
      const favourite = 'is_favourite' in route.request().postDataJSON()
      writes.push({ favourite, etag: route.request().headers()['if-match'] })
      if (favourite) await held
    }
    await route.continue()
  })
  try {
    await body.fill('Tidal marker for the fictional outing')
    await title.fill('Coastal sketch')
    await tabTo(toggle)
    await page.keyboard.press('Enter')
    await expect.poll(() => writes.length).toBe(2)
    await expect(page.getByText('Updating favourite…')).toBeVisible()
    await expect(toggle).toBeDisabled()
    await expect(toggle).toHaveAttribute('aria-pressed', 'false')
    const id = new URL(page.url()).searchParams.get('note')
    expect(writes).toEqual([{ favourite: false, etag: `"${id}:1"` }, { favourite: true, etag: `"${id}:2"` }])
  } finally { release() }
  await expect(toggle).toHaveAttribute('aria-pressed', 'true')
  await expect(toggle).toBeFocused()
  await page.unroute('**/api/notes/*/')
  await expect(coastal.locator('.favourite-indicator')).toBeVisible()

  await all.click()
  await expect(coastal.locator('.favourite-indicator')).toBeVisible()
  await newNote.click()
  await title.fill('Hillside sketch')
  await toggle.click()
  await expect(toggle).toHaveAttribute('aria-pressed', 'true')
  await favourites.click()
  await expect(coastal).toBeVisible()
  await expect(hillside).toBeVisible()
  await search.fill('tidal marker')
  await expect(coastal).toBeVisible()
  await expect(hillside).toHaveCount(0)
  await search.fill('HILLSIDE')
  await expect(hillside).toBeVisible()
  await expect(coastal).toHaveCount(0)
  await search.fill('unmatched search')
  await expect(page.getByRole('heading', { name: 'No matching notes' })).toBeVisible()
  await expect(empty).toHaveCount(0)
  await page.reload()
  await expect(page).toHaveURL(/\/workspace\/favourites$/)
  await expect(hillside).toBeVisible()
  await expect(coastal).toBeVisible()

  await page.setViewportSize({ width: 390, height: 844 })
  await workspace.selectOption('/workspace/notes')
  await workspace.selectOption('/workspace/favourites')
  await hillside.press('Enter')
  await expect(page.getByRole('button', { name: /Back to notes/ })).toBeFocused()
  await expect(coastal).toBeHidden()
  await expect(toggle).toHaveAttribute('aria-pressed', 'true')
  await tabTo(toggle)
  await page.keyboard.press('Space')
  await expect(page).toHaveURL(/\/workspace\/favourites$/)
  await expect(coastal).toBeFocused()
  await expect(hillside).toHaveCount(0)
  await page.keyboard.press('Enter')
  await expect(body).toHaveText('Tidal marker for the fictional outing')
  await page.reload()
  await expect(toggle).toHaveAttribute('aria-pressed', 'true')
  await expect(page.getByRole('combobox', { name: 'Move to folder' }).locator('option:checked')).toHaveText('Travel sketches')
  await toggle.press('Enter')
  await expect(listHeading).toBeFocused()
  await expect(empty).toBeVisible()

  await workspace.selectOption('/workspace/folders')
  await page.getByRole('combobox', { name: 'Folder', exact: true }).selectOption({ label: 'Travel sketches' })
  await coastal.click()
  await expect(toggle).toHaveAttribute('aria-pressed', 'false')
  await expect(body).toHaveText('Tidal marker for the fictional outing')
  await page.getByRole('button', { name: 'Move to Trash', exact: true }).click()
  await workspace.selectOption('/workspace/trash')
  await coastal.click()
  await expect(toggle).toHaveCount(0)
  await expect(page.getByRole('button', { name: 'Restore note' })).toBeVisible()
  await expect(page.getByRole('button', { name: 'Delete permanently' })).toBeVisible()
})

test('failed save and favourite writes preserve the draft and confirmed state', async () => {
  await page.setViewportSize({ width: 1440, height: 900 })
  await page.getByRole('link', { name: 'All notes', exact: true }).click()
  await page.getByRole('button', { name: '+ New note', exact: true }).click()
  const body = page.getByRole('textbox', { name: 'Note body' })
  const toggle = page.getByRole('button', { name: 'Favourite', exact: true })
  const status = page.getByTestId('save-status')
  const draft = 'Keep this fictional draft after a failed favourite action'
  const writes: string[] = []
  let reject: 'save' | 'favourite' | 'stale' = 'save'
  await page.route('**/api/notes/*/', async route => {
    if (route.request().method() !== 'PATCH') return route.continue()
    const favourite = 'is_favourite' in route.request().postDataJSON()
    writes.push(favourite ? 'favourite' : 'save')
    if (!favourite && reject === 'save') return route.abort('failed')
    if (favourite && reject === 'favourite') return route.fulfill({ status: 503, json: { detail: 'Try again later.' } })
    if (favourite && reject === 'stale') return route.fulfill({ status: 412, json: { code: 'precondition_failed' } })
    return route.continue()
  })
  try {
    await body.fill(draft)
    await toggle.click()
    await expect(status).toHaveText("Couldn't save")
    await expect(toggle).toBeEnabled()
    await expect(toggle).toHaveAttribute('aria-pressed', 'false')
    await expect(body).toHaveText(draft)
    expect(writes).toEqual(['save'])

    reject = 'favourite'
    await toggle.click()
    await expect(page.getByRole('alert')).toContainText("Couldn't update favourite. Try again later.")
    await expect(status).toHaveText('Saved')
    await expect(toggle).toHaveAttribute('aria-pressed', 'false')
    await expect(body).toHaveText(draft)
    expect(writes).toEqual(['save', 'save', 'favourite'])

    reject = 'stale'
    await toggle.click()
    await expect(status).toHaveText('Save conflict')
    await expect(toggle).toHaveAttribute('aria-pressed', 'false')
    await expect(body).toHaveText(draft)
    await expect(page.getByRole('button', { name: 'Reload saved version' })).toBeVisible()
    expect(writes).toEqual(['save', 'save', 'favourite', 'favourite'])
  } finally { await page.unroute('**/api/notes/*/') }
})
