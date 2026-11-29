import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'
import Pagination from './Pagination'

describe('Pagination', () => {
  it('shows nothing when there is only one page', () => {
    const { container } = render(<Pagination page={0} hasNext={false} onPage={vi.fn()} />)
    expect(container).toBeEmptyDOMElement()
  })

  it('disables Previous on the first page and asks for the next one', async () => {
    const onPage = vi.fn()
    render(<Pagination page={0} hasNext onPage={onPage} />)
    expect(screen.getByRole('button', { name: 'Previous' })).toBeDisabled()
    expect(screen.getByText('Page 1')).toBeInTheDocument()
    await userEvent.setup().click(screen.getByRole('button', { name: 'Next' }))
    expect(onPage).toHaveBeenCalledWith(1)
  })

  it('disables Next on the last page and asks for the previous one', async () => {
    const onPage = vi.fn()
    render(<Pagination page={2} hasNext={false} onPage={onPage} />)
    expect(screen.getByRole('button', { name: 'Next' })).toBeDisabled()
    await userEvent.setup().click(screen.getByRole('button', { name: 'Previous' }))
    expect(onPage).toHaveBeenCalledWith(1)
  })
})
