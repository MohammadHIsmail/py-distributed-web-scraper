import { screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { mockGet, mockLoggedIn, mockLoggedOut, VIEWER } from './test/mockApi'
import { renderApp } from './test/renderApp'

describe('route guard', () => {
  it('sends a visitor without a session to the sign-in page', async () => {
    mockLoggedOut()
    renderApp('/')
    expect(await screen.findByRole('heading', { name: 'Sign in' })).toBeInTheDocument()
  })

  it('shows the dashboard to a signed-in user', async () => {
    mockLoggedIn(VIEWER)
    // The dashboard loads health and crawls on arrival; an unmocked request would fail the test.
    mockGet('/health', { status: 'ok', db: true, redis: true, queue_depth: 0, active_workers: 1 })
    mockGet('/crawls', [])
    renderApp('/')
    expect(await screen.findByRole('heading', { name: 'Dashboard' })).toBeInTheDocument()
  })
})
