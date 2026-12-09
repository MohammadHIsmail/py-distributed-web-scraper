import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'
import SearchForm from './SearchForm'

const sites = [{ key: 'homebrew', name: 'Homebrew', base_url: '', fetch_mode: 'http', rps: 1 }]

describe('SearchForm', () => {
  it('sends the trimmed query and the chosen site', async () => {
    const onSearch = vi.fn()
    render(<SearchForm sites={sites} onSearch={onSearch} />)
    const user = userEvent.setup()
    // The padding spaces check that the query is trimmed before it is sent.
    await user.type(screen.getByPlaceholderText('Keywords'), '  sort  ')
    await user.selectOptions(screen.getByRole('combobox'), 'homebrew')
    await user.click(screen.getByRole('button', { name: 'Search' }))
    expect(onSearch).toHaveBeenLastCalledWith({ q: 'sort', site: 'homebrew', page: 0 })
  })

  it('searches again when the site changes', async () => {
    const onSearch = vi.fn()
    render(<SearchForm sites={sites} onSearch={onSearch} />)
    const user = userEvent.setup()
    await user.type(screen.getByPlaceholderText('Keywords'), 'sort')
    await user.selectOptions(screen.getByRole('combobox'), 'homebrew')
    // No click on Search: changing the dropdown alone runs the search with the same keywords.
    expect(onSearch).toHaveBeenCalledTimes(1)
    expect(onSearch).toHaveBeenCalledWith({ q: 'sort', site: 'homebrew', page: 0 })
  })

  it('browses a site when it is chosen without keywords', async () => {
    const onSearch = vi.fn()
    render(<SearchForm sites={sites} onSearch={onSearch} />)
    await userEvent.setup().selectOptions(screen.getByRole('combobox'), 'homebrew')
    // An empty q with a site is browse mode; the page decides what to show.
    expect(onSearch).toHaveBeenCalledWith({ q: '', site: 'homebrew', page: 0 })
  })

  it('does not search for an empty query', async () => {
    const onSearch = vi.fn()
    render(<SearchForm sites={sites} onSearch={onSearch} />)
    await userEvent.setup().click(screen.getByRole('button', { name: 'Search' }))
    expect(onSearch).not.toHaveBeenCalled()
  })
})
