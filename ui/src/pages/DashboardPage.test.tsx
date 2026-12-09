import { screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { http, HttpResponse } from 'msw'
import { describe, expect, it } from 'vitest'
import { ADMIN, mockGet, mockLoggedIn, url, VIEWER } from '../test/mockApi'
import { renderApp } from '../test/renderApp'
import { server } from '../test/server'

const crawl = {
  id: 'c1',
  site_key: 'homebrew',
  mode: 'full',
  status: 'running',
  total: 10,
  finished: 4,
}

// Every request the dashboard makes on load; an unmocked one fails the test.
function mockDashboard() {
  mockGet('/health', { status: 'ok', db: true, redis: true, queue_depth: 3, active_workers: 2 })
  mockGet('/crawls', [crawl])
  mockGet('/crawls/c1', {
    ...crawl,
    counts: {},
    errors: [
      {
        url: 'https://x.test/y',
        status: 'pending',
        attempts: 2,
        last_error: 'HTTP 503',
        updated_at: 'now',
      },
    ],
  })
  mockGet('/sites', [
    { key: 'homebrew', name: 'Homebrew', base_url: '', fetch_mode: 'http', rps: 1 },
  ])
}

describe('DashboardPage', () => {
  it('shows a viewer the live status but no admin controls', async () => {
    mockLoggedIn(VIEWER)
    mockDashboard()
    renderApp('/')
    expect(await screen.findByText(/Queue length: 3/)).toBeInTheDocument()
    expect(screen.getByText(/Active workers: 2/)).toBeInTheDocument()
    expect(await screen.findByText(/HTTP 503/)).toBeInTheDocument()
    expect(screen.queryByText('Start a crawl')).not.toBeInTheDocument()
    expect(screen.queryByText('Dead-letter queue')).not.toBeInTheDocument()
  })

  it('shows an admin the start form and the dead-letter queue, and retries a job', async () => {
    mockLoggedIn(ADMIN)
    mockDashboard()
    mockGet('/dlq', [
      {
        id: 7,
        crawl_id: 'c1',
        site_key: 'homebrew',
        url: 'https://x.test/z',
        attempts: 4,
        last_error: 'timeout',
        failed_at: 'now',
        status: 'open',
      },
    ])
    let retried = false
    server.use(
      http.post(url('/dlq/7/retry'), () => {
        retried = true
        return HttpResponse.json({ ok: true })
      }),
    )
    renderApp('/')
    expect(await screen.findByText('Start a crawl')).toBeInTheDocument()
    await userEvent.setup().click(await screen.findByRole('button', { name: 'Retry' }))
    await waitFor(() => expect(retried).toBe(true))
  })
})
