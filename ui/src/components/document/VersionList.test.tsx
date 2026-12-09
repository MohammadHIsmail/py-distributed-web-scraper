import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'
import VersionList from './VersionList'

const versions = [
  { version_number: 2, crawled_at: 'later', content_hash: 'b' },
  { version_number: 1, crawled_at: 'earlier', content_hash: 'a' },
]

describe('VersionList', () => {
  it('reports the chosen version and disables the selected one', async () => {
    const onSelect = vi.fn()
    render(<VersionList versions={versions} selected={2} onSelect={onSelect} />)
    // The version that is already open cannot be clicked again.
    expect(screen.getByRole('button', { name: 'Version 2' })).toBeDisabled()
    await userEvent.setup().click(screen.getByRole('button', { name: 'Version 1' }))
    expect(onSelect).toHaveBeenCalledWith(1)
  })
})
