import { expect, test } from '@playwright/test'

// Defaults match the seeded viewer account; override with environment variables elsewhere.
const viewer = {
  email: process.env.VIEWER_EMAIL ?? 'viewer@example.com',
  password: process.env.VIEWER_PASSWORD ?? 'change-me-viewer',
}

test('a viewer signs in, sees the dashboard without admin controls, and searches', async ({
  page,
}) => {
  await page.goto('/')
  await page.getByLabel('Email').fill(viewer.email)
  await page.getByLabel('Password').fill(viewer.password)
  await page.getByRole('button', { name: 'Sign in' }).click()
  await expect(page.getByRole('heading', { name: 'Dashboard' })).toBeVisible()
  // A viewer must not see admin controls.
  await expect(page.getByText('Start a crawl')).toHaveCount(0)
  await page.getByRole('link', { name: 'Search' }).click()
  await page.getByPlaceholder('Keywords').fill('description')
  await page.getByRole('button', { name: 'Search' }).click()
  await expect(page.locator('mark').first()).toBeVisible()
})
