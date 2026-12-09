import { defineConfig } from '@playwright/test'

export default defineConfig({
  // These tests drive the real running stack, not mocks; UI_URL says where it is.
  testDir: './e2e',
  use: { baseURL: process.env.UI_URL ?? 'http://localhost:8080' },
})
