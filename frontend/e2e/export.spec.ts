import { expect, test } from '@playwright/test'
import { randomBytes } from 'node:crypto'
import { expectExport, exportButton, saveStatus } from './download'

test('registered workspace exports the selected saved note and read-only Trash note', async ({ page, context }) => {
  const username = `exportcheck_${randomBytes(6).toString('hex')}`
  const password = randomBytes(24).toString('base64url')
  await page.goto('/signup')
  await page.getByLabel('Username', { exact: true }).fill(username)
  await page.getByLabel('Password', { exact: true }).fill(password)
  await page.getByRole('button', { name: 'Create account', exact: true }).click()
  await expect(page.getByRole('heading', { name: 'All notes', exact: true })).toBeVisible()
  try {
    const create = page.getByRole('button', { name: '+ New note', exact: true })
    const title = page.getByRole('textbox', { name: 'Note title' })
    const body = page.getByRole('textbox', { name: 'Note body' })
    const first = page.getByRole('button', { name: /^NUL\.archive/ })
    await create.click()
    await title.fill('NUL.archive')
    await expect(saveStatus(page)).toHaveText('Saved')
    await expectExport(page, '_NUL.archive.txt', 'NUL.archive', 'Saved')

    await create.click()
    await expect(title).toHaveValue('Untitled note')
    await title.fill('Second note')
    await body.fill('Only the second note contains this line.')
    await expect(saveStatus(page)).toHaveText('Saved')
    await expectExport(page, 'Second note.txt', 'Second note\n\nOnly the second note contains this line.', 'Saved')
    await first.click()
    await expect(title).toHaveValue('NUL.archive')
    await expectExport(page, '_NUL.archive.txt', 'NUL.archive', 'Saved')

    await page.getByRole('button', { name: 'Move to Trash', exact: true }).click()
    await expect(first).toHaveCount(0)
    await page.getByRole('link', { name: 'Trash', exact: true }).click()
    await first.click()
    await expect(body).toHaveAttribute('contenteditable', 'false')
    await expectExport(page, '_NUL.archive.txt', 'NUL.archive', 'In Trash')

    await page.evaluate(() => {
      URL.createObjectURL = () => { throw new Error('Download unavailable') }
    })
    await exportButton(page).click()
    await expect(page.getByRole('alert')).toHaveText("Couldn't start the text download. Try again.")
    await expect(saveStatus(page)).toHaveText('In Trash')
  } finally {
    const { csrf_token } = await (await context.request.get('/api/auth/csrf/')).json()
    const response = await context.request.delete('/api/auth/account/', {
      headers: { 'X-CSRFToken': csrf_token, Origin: new URL(page.url()).origin },
      data: { current_password: password, confirm: true },
    })
    expect(response.ok(), 'disposable account cleanup').toBe(true)
  }
})
