import { screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { http, HttpResponse } from 'msw'
import { describe, expect, it, vi } from 'vitest'
import { mockGet, mockLoggedIn, url, VIEWER } from '../test/mockApi'
import { renderApp } from '../test/renderApp'
import { server } from '../test/server'

vi.mock('../components/graph/GraphView', () => ({ default: () => <div>graph drawing</div> }))

const fact = {
  number: 1,
  kind: 'fact',
  edge_id: 10,
  url: 'https://x.test/wget',
  urls: ['https://x.test/wget'],
  text: 'wget (homebrew) depends on openssl (homebrew). Evidence on the page: "requires openssl"',
}
const done = {
  id: 'g1',
  status: 'done',
  mode: 'graph',
  question: 'q',
  answered: true,
  answer: 'x[1]',
  removed: 0,
  claims: [
    {
      text: 'wget needs openssl.',
      citations: [{ number: 1, url: fact.url, snippet: 'requires openssl', chunk_id: 'edge:10' }],
    },
  ],
  sources: [fact],
  model: 'fake-chat',
  latency_ms: 10,
  subgraph: {
    nodes: [{ id: 1, type: 'Package', name: 'wget', depth: 0 }],
    edges: [],
    truncated: false,
  },
}

describe('Ask page in GraphRAG mode', () => {
  it('sends mode=graph, shows the fact as a source and draws the graph used', async () => {
    let body: { mode?: string } = {}
    server.use(
      http.post(url('/ask'), async ({ request }) => {
        body = (await request.json()) as { mode?: string }
        return HttpResponse.json(done)
      }),
    )
    mockLoggedIn(VIEWER)
    mockGet('/sites', [])
    renderApp('/ask')
    const user = userEvent.setup()
    await user.selectOptions(await screen.findByLabelText('Mode'), 'graph')
    await user.type(screen.getByLabelText('Question'), 'what does wget need?')
    await user.click(screen.getByRole('button', { name: 'Ask' }))
    expect(await screen.findByText(/wget needs openssl/)).toBeInTheDocument()
    expect(body.mode).toBe('graph')
    expect(screen.getByText('graph fact')).toBeInTheDocument()
    expect(screen.getByText('graph drawing')).toBeInTheDocument()
  })
  it('shows a community report point as a source with its own badge', async () => {
    const report = {
      number: 1,
      kind: 'report',
      community_id: 7,
      title: 'Networking tools',
      url: 'https://x.test/wget',
      urls: ['https://x.test/wget'],
      text: 'Networking tools (12 nodes): curl and wget fetch files',
    }
    server.use(
      http.post(url('/ask'), () =>
        HttpResponse.json({
          ...done,
          scope: 'global',
          sources: [report],
          claims: [
            {
              text: 'curl and wget fetch files.',
              citations: [{ number: 1, url: report.url, snippet: 'curl and wget fetch files' }],
            },
          ],
        }),
      ),
    )
    mockLoggedIn(VIEWER)
    mockGet('/sites', [])
    renderApp('/ask')
    const user = userEvent.setup()
    await user.selectOptions(await screen.findByLabelText('Mode'), 'graph')
    await user.type(screen.getByLabelText('Question'), 'what are the main kinds of tools?')
    await user.click(screen.getByRole('button', { name: 'Ask' }))
    expect(await screen.findByText('community report')).toBeInTheDocument()
  })
  it('shows the first words of a chunk that was retrieved but not cited', async () => {
    const chunk = {
      number: 2,
      chunk_id: 'c1',
      url: 'https://x.test/wget',
      site_key: 'homebrew',
      heading_path: ['Homebrew Formulae', 'wget'],
      document_version: 2,
      text: 'Depends on: openssl@4, libidn2, gettext and more text after that',
      score: 0.5,
      keyword_rank: 1,
      vector_rank: 2,
    }
    server.use(http.post(url('/ask'), () => HttpResponse.json({ ...done, sources: [fact, chunk] })))
    mockLoggedIn(VIEWER)
    mockGet('/sites', [])
    renderApp('/ask')
    const user = userEvent.setup()
    await user.selectOptions(await screen.findByLabelText('Mode'), 'graph')
    await user.type(screen.getByLabelText('Question'), 'what does wget need?')
    await user.click(screen.getByRole('button', { name: 'Ask' }))
    expect(await screen.findByText(/Depends on: openssl@4, libidn2/)).toBeInTheDocument()
  })
})
