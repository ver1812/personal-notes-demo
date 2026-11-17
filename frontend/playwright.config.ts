import { defineConfig } from '@playwright/test'

export default defineConfig({
  testDir: './e2e',
  workers: 1,
  timeout: 60000,
  expect: { timeout: 10000 },
  use: { baseURL: process.env.NOTES_ORIGIN ?? 'http://127.0.0.1:8000', browserName: 'chromium', trace: 'off', screenshot: 'off' },
  reporter: [['list']],
  outputDir: '../artifacts/2b/browser',
})
