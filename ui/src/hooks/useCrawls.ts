import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { getCrawl, getCrawls, startCrawl } from '../api/endpoints'
import type { CrawlMode } from '../constants/config'
import { POLL_INTERVAL_MS } from '../constants/config'
import { queryKeys } from '../constants/queryKeys'

// The crawl list refreshes by polling, so progress bars move without a page reload.
export function useCrawls() {
  return useQuery({
    queryKey: queryKeys.crawls,
    queryFn: getCrawls,
    refetchInterval: POLL_INTERVAL_MS,
  })
}

export function useCrawlDetail(id: string | undefined) {
  return useQuery({
    queryKey: queryKeys.crawl(id),
    queryFn: () => getCrawl(id!),
    // Do not fetch until the route has supplied an id.
    enabled: id !== undefined,
    refetchInterval: POLL_INTERVAL_MS,
  })
}

// After a crawl is started, refresh the list so the new crawl appears at once.
export function useStartCrawl() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: (input: { siteKey: string; mode: CrawlMode }) =>
      startCrawl(input.siteKey, input.mode),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: queryKeys.crawls }),
  })
}
