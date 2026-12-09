import { screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { http, HttpResponse } from 'msw'
import { describe, expect, it, vi } from 'vitest'
import { mockLoggedIn, url, VIEWER } from '../test/mockApi'
import { renderApp } from '../test/renderApp'
import { server } from '../test/server'

// Cytoscape needs a real canvas. The stub shows each edge as a button, which is all the page needs.
vi.mock('../components/graph/GraphView', () => ({
  default: ({
    subgraph,
    onSelectEdge,
  }: {
    subgraph: { edges: { id: number; type: string }[] }
    onSelectEdge?: (id: number) => void
  }) => (
    <div>
      {subgraph.edges.map((e) => (
        <button key={e.id} onClick={() => onSelectEdge?.(e.id)}>
          edge {e.type}
        </button>
      ))}
    </div>
  ),
}))

const graph = {
  nodes: [
    { id: 1, type: 'Package', name: 'wget', depth: 0 },
    { id: 2, type: 'Package', name: 'openssl', depth: 1 },
  ],
  edges: [{ id: 10, type: 'DEPENDS_ON', src: 1, dst: 2, props: {} }],
  truncated: false,
}

describe('GraphPage', () => {
  it('finds a node, shows its neighborhood and the evidence of an edge', async () => {
    mockLoggedIn(VIEWER)
    server.use(
      http.get(url('/graph/nodes'), () =>
        HttpResponse.json({
          nodes: [{ id: 1, type: 'Package', key: 'homebrew:wget', name: 'wget', degree: 2 }],
        }),
      ),
      http.get(url('/graph/nodes/1/neighbors'), () => HttpResponse.json(graph)),
      http.get(url('/graph/edges/10/evidence'), () =>
        HttpResponse.json({
          evidence: [
            {
              url: 'https://x.test/wget',
              span: 'requires openssl',
              document_version: 2,
              chunk_id: 5,
            },
          ],
        }),
      ),
    )
    renderApp('/graph')
    const user = userEvent.setup()
    await user.type(await screen.findByLabelText('Search nodes'), 'wget')
    await user.click(screen.getByRole('button', { name: 'Find' }))
    await user.click(await screen.findByRole('button', { name: 'wget' }))
    await user.click(await screen.findByRole('button', { name: 'edge DEPENDS_ON' }))
    expect(await screen.findByRole('link', { name: 'https://x.test/wget' })).toBeInTheDocument()
    expect(screen.getByText('requires openssl')).toBeInTheDocument()
  })

  it('shows the API error when the graph is off', async () => {
    mockLoggedIn(VIEWER)
    server.use(
      http.get(url('/graph/nodes'), () =>
        HttpResponse.json({ detail: 'The graph is not enabled' }, { status: 503 }),
      ),
    )
    renderApp('/graph')
    const user = userEvent.setup()
    await user.type(await screen.findByLabelText('Search nodes'), 'wget')
    await user.click(screen.getByRole('button', { name: 'Find' }))
    expect(await screen.findByRole('alert')).toHaveTextContent('not enabled')
  })
})
