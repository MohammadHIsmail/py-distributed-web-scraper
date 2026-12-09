import { screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'
import { mockGet, mockLoggedIn, VIEWER } from '../test/mockApi'
import { renderApp } from '../test/renderApp'

// Builds a content block; only headings get a level.
const block = (position: number, type: string, text: string, data = {}) => ({
  position,
  type,
  level: type === 'heading' ? 1 : null,
  text,
  data,
})

// Serves the document, its version list and old version 1, which the version tests click.
function mockDocument(status = 'active') {
  mockLoggedIn(VIEWER)
  mockGet('/documents/doc-1', {
    id: 'doc-1',
    site: 'homebrew',
    url: 'https://x.test/wget',
    status,
    page_id: 5,
    current: {
      version_number: 2,
      title: 'wget',
      crawled_at: 'later',
      fields: { license: 'GPL-3.0-or-later' },
      blocks: [
        block(0, 'heading', 'wget'),
        block(1, 'paragraph', 'New description'),
        block(2, 'table', '', { headers: ['Name', 'Type'], rows: [['openssl', 'required']] }),
      ],
    },
    links: [{ target_url: 'https://x.test/openssl', link_text: 'openssl' }],
  })
  mockGet('/documents/doc-1/versions', [
    { version_number: 2, crawled_at: 'later', content_hash: 'b' },
    { version_number: 1, crawled_at: 'earlier', content_hash: 'a' },
  ])
  mockGet('/documents/doc-1/versions/1', {
    version_number: 1,
    title: 'wget',
    crawled_at: 'earlier',
    fields: {},
    blocks: [block(0, 'heading', 'wget'), block(1, 'paragraph', 'Old description')],
  })
}

describe('DocumentPage', () => {
  it('shows the structured content, fields and links of the current version', async () => {
    mockDocument()
    renderApp('/documents/doc-1')
    expect(await screen.findByText('New description')).toBeInTheDocument()
    expect(screen.getByRole('cell', { name: 'openssl' })).toBeInTheDocument()
    expect(screen.getByText('GPL-3.0-or-later')).toBeInTheDocument()
  })

  it('shows an older version when it is chosen', async () => {
    mockDocument()
    renderApp('/documents/doc-1')
    await userEvent.setup().click(await screen.findByRole('button', { name: 'Version 1' }))
    expect(await screen.findByText('Old description')).toBeInTheDocument()
    expect(screen.queryByText('New description')).not.toBeInTheDocument()
  })

  it('marks a removed page', async () => {
    mockDocument('removed')
    renderApp('/documents/doc-1')
    expect(await screen.findByText('(removed)')).toBeInTheDocument()
  })
})
