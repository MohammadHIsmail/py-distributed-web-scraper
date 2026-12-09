import { render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import type { Block } from '../../api/types'
import BlockView from './BlockView'

// A minimal valid block; each test overrides only the fields it cares about.
const base: Block = { position: 0, type: 'paragraph', level: null, text: '', data: {} }

describe('BlockView', () => {
  it('renders a heading with its level', () => {
    render(<BlockView block={{ ...base, type: 'heading', level: 3, text: 'Title' }} />)
    expect(screen.getByRole('heading', { level: 3, name: 'Title' })).toBeInTheDocument()
  })

  it('renders an ordered list', () => {
    render(
      <BlockView
        block={{ ...base, type: 'list', data: { ordered: true, items: ['one', 'two'] } }}
      />,
    )
    expect(screen.getByRole('list').tagName).toBe('OL')
    expect(screen.getAllByRole('listitem')).toHaveLength(2)
  })

  it('renders a table with headers and rows', () => {
    const data = { headers: ['Name', 'Default'], rows: [['reverse', 'False']] }
    render(<BlockView block={{ ...base, type: 'table', data }} />)
    expect(screen.getByRole('columnheader', { name: 'Name' })).toBeInTheDocument()
    expect(screen.getByRole('cell', { name: 'False' })).toBeInTheDocument()
  })

  it('renders code as preformatted text', () => {
    render(<BlockView block={{ ...base, type: 'code', text: 'print(1)' }} />)
    expect(screen.getByText('print(1)').tagName).toBe('PRE')
  })
})
