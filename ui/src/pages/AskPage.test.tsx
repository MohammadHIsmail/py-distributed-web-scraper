import { screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { http, HttpResponse } from 'msw'
import { describe, expect, it } from 'vitest'
import { mockGet, mockLoggedIn, url, VIEWER } from '../test/mockApi'
import { renderApp } from '../test/renderApp'
import { server } from '../test/server'

const source = {
  number: 1,
  chunk_id: 5,
  url: 'https://x.test/wget',
  site_key: 'homebrew',
  heading_path: ['wget', 'License'],
  document_version: 2,
  text: 'wget > License\nGPL-3.0-or-later',
  score: 0.03,
  keyword_rank: 1,
  vector_rank: 2,
  document_id: 'd1',
}
const done = {
  id: 'r1',
  status: 'done',
  mode: 'rag',
  question: 'q',
  answered: true,
  answer: 'x[1]',
  removed: 0,
  claims: [
    {
      text: 'wget uses the GPL.',
      citations: [{ number: 1, url: source.url, snippet: 'GPL-3.0-or-later', chunk_id: 5 }],
    },
  ],
  sources: [source],
  model: 'fake-chat',
  latency_ms: 10,
}

async function ask(text: string) {
  mockLoggedIn(VIEWER)
  mockGet('/sites', [])
  renderApp('/ask')
  const user = userEvent.setup()
  await user.type(await screen.findByLabelText('Question'), text)
  await user.click(screen.getByRole('button', { name: 'Ask' }))
}

describe('AskPage', () => {
  it('shows the answer with a numbered citation, the source URL and the quoted words', async () => {
    server.use(http.post(url('/ask'), () => HttpResponse.json(done)))
    await ask('what license does wget use?')
    expect(await screen.findByText(/wget uses the GPL/)).toBeInTheDocument()
    expect(screen.getByRole('link', { name: '[1]' })).toHaveAttribute('href', '#source-1')
    expect(screen.getByRole('link', { name: 'https://x.test/wget' })).toBeInTheDocument()
    expect(screen.getByText('GPL-3.0-or-later')).toBeInTheDocument()
    expect(screen.getByText(/version 2/)).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'stored copy' })).toHaveAttribute(
      'href',
      '/documents/d1',
    )
  })

  it('shows a refusal without citations', async () => {
    const refusal = {
      ...done,
      answered: false,
      answer: 'The crawled pages do not contain enough information.',
      claims: [],
    }
    server.use(http.post(url('/ask'), () => HttpResponse.json(refusal)))
    await ask('what is the weather?')
    expect(await screen.findByRole('status')).toHaveTextContent('do not contain enough information')
    expect(screen.queryByText('Sources')).not.toBeInTheDocument()
  })

  it('shows an error from the API', async () => {
    server.use(
      http.post(url('/ask'), () =>
        HttpResponse.json({ detail: 'RAG is not enabled' }, { status: 503 }),
      ),
    )
    await ask('anything at all')
    expect(await screen.findByRole('alert')).toHaveTextContent('RAG is not enabled')
  })
})
