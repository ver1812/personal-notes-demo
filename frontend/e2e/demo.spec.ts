import { expect, test, type BrowserContext, type Page } from '@playwright/test'

const origin = process.env.NOTES_ORIGIN ?? 'http://127.0.0.1:8000'

async function openDemo(page: Page) {
  let starts = 0
  page.on('request', request => {
    if (request.method() === 'POST' && new URL(request.url()).pathname === '/api/auth/demo/') starts++
  })
  await page.goto('/')
  await expect(page.getByText('Use fictional sample data only.')).toBeVisible()
  await expect(page.getByText(/expires in 24 hours/)).toBeVisible()
  await page.getByRole('button', { name: 'Try demo', exact: true }).evaluate(button => {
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

test('guest workspaces are isolated across reload, tab close and explicit end', async ({ browser }) => {
  test.setTimeout(90000)
  const first = await browser.newContext({ baseURL: origin, viewport: { width: 1440, height: 900 } })
  const second = await browser.newContext({ baseURL: origin, viewport: { width: 390, height: 844 } })
  try {
    let a = await first.newPage()
    const b = await second.newPage()
    await openDemo(a)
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
    await a.getByRole('textbox', { name: 'Note body' }).fill('Keep this text until the demo can end')
    a.once('dialog', dialog => dialog.accept())
    await a.getByRole('button', { name: 'End demo' }).click()
    const leavePrompt = a.getByRole('alert', { name: 'Unsaved changes' })
    await expect(leavePrompt).toBeVisible()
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
    await Promise.all([cleanUp(first), cleanUp(second)])
  }
})
