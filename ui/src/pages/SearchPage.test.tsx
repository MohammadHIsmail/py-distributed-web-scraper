import { screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { http, HttpResponse } from 'msw'
import { describe, expect, it, vi } from 'vitest'
import { mockGet, mockLoggedIn, url, VIEWER } from '../test/mockApi'
import { renderApp } from '../test/renderApp'
import { server } from '../test/server'

// The ⟦ ⟧ characters are the highlight markers the API puts around matched words.
const hit = {
  id: 'doc-1',
  site_key: 'homebrew',
  url: 'https://x.test/wget',
  title: 'Sorting Lists',
  snippet: 'Use the ⟦sort⟧ method',
}

describe('SearchPage', () => {
  it('shows highlighted results that link to the document', async () => {
    mockLoggedIn(VIEWER)
    mockGet('/sites', [
      { key: 'homebrew', name: 'Homebrew', base_url: '', fetch_mode: 'http', rps: 1 },
    ])
    server.use(
      http.get(url('/search'), ({ request }) => {
        const q = new URL(request.url).searchParams.get('q')
        return HttpResponse.json(q === 'sort' ? [hit] : [])
      }),
    )
    const { container } = renderApp('/search')
    const user = userEvent.setup()
    await user.type(await screen.findByPlaceholderText('Keywords'), 'sort')
    await user.click(screen.getByRole('button', { name: 'Search' }))
    const link = await screen.findByRole('link', { name: 'Sorting Lists' })
    expect(link).toHaveAttribute('href', '/documents/doc-1')
    expect(container.querySelector('mark')).toHaveTextContent('sort')
  })

  it('says so when nothing matches', async () => {
    mockLoggedIn(VIEWER)
    mockGet('/sites', [])
    server.use(http.get(url('/search'), () => HttpResponse.json([])))
    renderApp('/search')
    const user = userEvent.setup()
    await user.type(await screen.findByPlaceholderText('Keywords'), 'nothing')
    await user.click(screen.getByRole('button', { name: 'Search' }))
    expect(await screen.findByText('No results.')).toBeInTheDocument()
  })

  it('searches again when the site changes, without pressing Search', async () => {
    mockLoggedIn(VIEWER)
    mockGet('/sites', [
      { key: 'homebrew', name: 'Homebrew', base_url: '', fetch_mode: 'http', rps: 1 },
    ])
    const sitesSeen: (string | null)[] = []
    server.use(
      http.get(url('/search'), ({ request }) => {
        // Record the site parameter of every request so the test can check the second one.
        sitesSeen.push(new URL(request.url).searchParams.get('site'))
        return HttpResponse.json([])
      }),
    )
    renderApp('/search')
    const user = userEvent.setup()
    await user.type(await screen.findByPlaceholderText('Keywords'), 'sort')
    await user.click(screen.getByRole('button', { name: 'Search' }))
    await screen.findByRole('option', { name: 'Homebrew' })
    await user.selectOptions(screen.getByRole('combobox'), 'homebrew')
    await screen.findByText('No results.')
    expect(sitesSeen).toEqual([null, 'homebrew'])
  })

  it('shows a next page only when the API returned more than one page', async () => {
    mockLoggedIn(VIEWER)
    mockGet('/sites', [])
    // 11 hits: PAGE_SIZE (10) shown plus the one extra row that means 'there is more'.
    const many = Array.from({ length: 11 }, (_, i) => ({
      ...hit,
      id: 'doc-' + i,
      title: 'Result ' + i,
    }))
    server.use(
      http.get(url('/search'), ({ request }) => {
        const offset = new URL(request.url).searchParams.get('offset')
        return HttpResponse.json(offset === '0' ? many : [])
      }),
    )
    renderApp('/search')
    const user = userEvent.setup()
    await user.type(await screen.findByPlaceholderText('Keywords'), 'sort')
    await user.click(screen.getByRole('button', { name: 'Search' }))
    expect(await screen.findByText('Result 9')).toBeInTheDocument()
    expect(screen.queryByText('Result 10')).not.toBeInTheDocument()
    await user.click(screen.getByRole('button', { name: 'Next' }))
    expect(await screen.findByText('No results.')).toBeInTheDocument()
  })

  it('lists a site without keywords', async () => {
    mockLoggedIn(VIEWER)
    mockGet('/sites', [
      { key: 'homebrew', name: 'Homebrew', base_url: '', fetch_mode: 'http', rps: 1 },
    ])
    const search = vi.fn()
    server.use(
      http.get(url('/search'), () => {
        search()
        return HttpResponse.json([])
      }),
      http.get(url('/documents'), ({ request }) => {
        const site = new URL(request.url).searchParams.get('site')
        return HttpResponse.json({
          items:
            site === 'homebrew'
              ? [
                  {
                    id: 'doc-9',
                    site_key: 'homebrew',
                    url: 'https://x.test/jq',
                    status: 'active',
                    title: 'jq',
                  },
                ]
              : [],
          total: 1,
          limit: 10,
          offset: 0,
        })
      }),
    )
    renderApp('/search')
    const user = userEvent.setup()
    // The dropdown exists before the sites arrive, so wait until the option is there.
    await screen.findByRole('option', { name: 'Homebrew' })
    await user.selectOptions(screen.getByRole('combobox'), 'homebrew')
    const link = await screen.findByRole('link', { name: 'jq' })
    expect(link).toHaveAttribute('href', '/documents/doc-9')
    // Browse mode must not call the search route with an empty keyword.
    expect(search).not.toHaveBeenCalled()
  })

  it('lists the removed documents of a site when "Show removed pages" is ticked', async () => {
    mockLoggedIn(VIEWER)
    mockGet('/sites', [
      { key: 'homebrew', name: 'Homebrew', base_url: '', fetch_mode: 'http', rps: 1 },
    ])
    server.use(
      http.get(url('/documents'), ({ request }) => {
        const status = new URL(request.url).searchParams.get('status')
        const item = {
          id: 'doc-1',
          site_key: 'homebrew',
          url: 'https://x.test/old',
          status,
          title: status === 'removed' ? 'Old page' : 'Live page',
        }
        return HttpResponse.json({ items: [item], total: 1, limit: 10, offset: 0 })
      }),
    )
    renderApp('/search')
    const user = userEvent.setup()
    await screen.findByRole('option', { name: 'Homebrew' })
    await user.selectOptions(screen.getByRole('combobox'), 'homebrew')
    expect(await screen.findByRole('link', { name: 'Live page' })).toBeInTheDocument()
    await user.click(screen.getByRole('checkbox', { name: 'Show removed pages' }))
    expect(await screen.findByRole('link', { name: 'Old page' })).toBeInTheDocument()
    expect(screen.getByText('removed')).toBeInTheDocument()
  })
})
