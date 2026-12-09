// Cache keys for React Query. A key lists everything the data depends on (id, query, site),
// so a change in any of them fetches fresh data.
export const queryKeys = {
  me: ['me'] as const,
  health: ['health'] as const,
  sites: ['sites'] as const,
  crawls: ['crawls'] as const,
  crawl: (id: string | undefined) => ['crawl', id] as const,
  deadLetters: ['dlq'] as const,
  // The page is part of the key, so every page is cached separately.
  search: (q: string, site: string, page: number) => ['search', q, site, page] as const,
  documents: (site: string, page: number, status: string) =>
    ['documents', site, page, status] as const,
  document: (id: string | undefined) => ['document', id] as const,
  versions: (id: string | undefined) => ['versions', id] as const,
  version: (id: string | undefined, number: number | null) => ['version', id, number] as const,
  rawPage: (pageId: number | undefined) => ['raw', pageId] as const,
}
