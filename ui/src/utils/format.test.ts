import { describe, expect, it } from 'vitest'
import { formatDateTime } from './format'

describe('formatDateTime', () => {
  it('turns an ISO timestamp into a readable date and time', () => {
    const text = formatDateTime('2026-11-29T16:01:41.962156Z', 'en-US')
    // The exact hour depends on the viewer's time zone, so check the parts that do not.
    expect(text).toContain('2026')
    expect(text).toContain('Nov')
    expect(text).not.toContain('T16')
    expect(text).not.toContain('Z')
  })

  it('returns text that is not a date unchanged', () => {
    expect(formatDateTime('later')).toBe('later')
  })
})
