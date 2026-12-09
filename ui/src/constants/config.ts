// the browser calls /api on its own origin; tests point it at a full address (Section 20)
export const API_BASE: string = import.meta.env.VITE_API_BASE ?? '/api'
// How often the dashboard refreshes crawls, health and the dead-letter queue (milliseconds).
export const POLL_INTERVAL_MS = 3000

// How many results one page shows.
export const PAGE_SIZE = 10

// the API marks search hits with these two characters instead of HTML tags
export const HIGHLIGHT_START = '\u27e6'
export const HIGHLIGHT_END = '\u27e7'

// 'as const' makes this a fixed list, so CrawlMode below is exactly 'full' | 'incremental'.
export const CRAWL_MODES = ['full', 'incremental'] as const
export type CrawlMode = (typeof CRAWL_MODES)[number]
