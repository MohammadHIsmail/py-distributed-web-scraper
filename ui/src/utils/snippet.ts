import { HIGHLIGHT_END, HIGHLIGHT_START } from '../constants/config'

export type SnippetPart = { text: string; highlighted: boolean }

// Cuts a search snippet into plain and highlighted parts at the marker characters, so the UI can wrap
// matches in <mark> without ever inserting HTML that came from scraped text.
export function splitSnippet(snippet: string): SnippetPart[] {
  const parts: SnippetPart[] = []
  let rest = snippet
  for (;;) {
    const start = rest.indexOf(HIGHLIGHT_START)
    const end = start === -1 ? -1 : rest.indexOf(HIGHLIGHT_END, start)
    if (start === -1 || end === -1) break
    if (start > 0) parts.push({ text: rest.slice(0, start), highlighted: false })
    parts.push({ text: rest.slice(start + 1, end), highlighted: true })
    rest = rest.slice(end + 1)
  }
  if (rest) parts.push({ text: rest, highlighted: false })
  return parts
}
