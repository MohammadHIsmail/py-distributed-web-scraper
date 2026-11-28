// Cache keys for React Query. A key lists everything the data depends on (id, query, site),
// so a change in any of them fetches fresh data.
export const queryKeys = {
  me: ['me'] as const,
  health: ['health'] as const,
  sites: ['sites'] as const,
  crawls: ['crawls'] as const,
  crawl: (id: string | undefined) => ['crawl', id] as const,
  deadLetters: ['dlq'] as const,
  search: (q: string, site: string) => ['search', q, site] as const,
  document: (id: string | undefined) => ['document', id] as const,
  versions: (id: string | undefined) => ['versions', id] as const,
  version: (id: string | undefined, number: number | null) => ['version', id, number] as const,
  rawPage: (pageId: number | undefined) => ['raw', pageId] as const,
}