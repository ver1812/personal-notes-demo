import { expect, type Page, type Request } from '@playwright/test'
import { readFile } from 'node:fs/promises'

export const exportButton = (page: Page) => page.getByRole('button', { name: 'Export as text', exact: true })
export const saveStatus = (page: Page) => page.getByTestId('save-status')

export async function expectExport(page: Page, filename: string, text: string, status: string) {
  await expect(saveStatus(page)).toHaveText(status)
  const requests: string[] = []
  const capture = (request: Request) => {
    if (new URL(request.url()).pathname.startsWith('/api/')) requests.push(request.url())
  }
  page.on('request', capture)
  try {
    const [download] = await Promise.all([page.waitForEvent('download'), exportButton(page).press('Enter')])
    expect(download.suggestedFilename()).toBe(filename)
    expect(await readFile(await download.path())).toEqual(Buffer.from(text, 'utf8'))
    await expect(saveStatus(page)).toHaveText(status)
    expect(requests).toEqual([])
  } finally {
    page.off('request', capture)
  }
}
