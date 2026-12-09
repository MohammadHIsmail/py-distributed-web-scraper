import { describe, expect, it } from 'vitest'
import { splitSnippet } from './snippet'

describe('splitSnippet', () => {
  it('returns plain text unchanged', () => {
    expect(splitSnippet('hello')).toEqual([{ text: 'hello', highlighted: false }])
  })

  it('marks the highlighted words', () => {
    expect(splitSnippet('a \u27e6b\u27e7 c')).toEqual([
      { text: 'a ', highlighted: false },
      { text: 'b', highlighted: true },
      { text: ' c', highlighted: false },
    ])
  })

  // A broken or partial marker must never lose any text.
  it('ignores an unclosed marker', () => {
    expect(splitSnippet('a \u27e6b')).toEqual([{ text: 'a \u27e6b', highlighted: false }])
  })
})
