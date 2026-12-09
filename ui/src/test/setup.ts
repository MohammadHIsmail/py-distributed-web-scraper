import '@testing-library/jest-dom/vitest'
import { cleanup } from '@testing-library/react'
import { afterAll, afterEach, beforeAll } from 'vitest'
import { server } from './server'

// 'error' fails any test that makes a request without a mock, instead of silently hitting the network.
beforeAll(() => server.listen({ onUnhandledFrame: 'error' }))
// Unmount components and drop per-test handlers, so one test cannot affect the next.
afterEach(() => {
  cleanup()
  server.resetHandlers()
})
afterAll(() => server.close())
