import { render } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import Snippet from './Snippet'

describe('Snippet', () => {
  it('highlights the marked words', () => {
    const { container } = render(<Snippet text={'Use the ⟦sort⟧ method'} />)
    expect(container.querySelector('mark')).toHaveTextContent('sort')
  })

  // The security property: scraped text that contains HTML must appear as text, not become elements.
  it('never turns scraped text into markup', () => {
    const { container } = render(<Snippet text={'<script>alert(1)</script> ⟦x⟧'} />)
    expect(container.querySelector('script')).toBeNull()
    expect(container).toHaveTextContent('<script>alert(1)</script>')
  })
})
