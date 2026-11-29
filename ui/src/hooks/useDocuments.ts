import { keepPreviousData, useQuery } from '@tanstack/react-query'
import { getDocuments } from '../api/endpoints'
import { queryKeys } from '../constants/queryKeys'
import type { SearchQuery } from './useSearch'

// Pass null when the page is not in browse mode; the hook then stays idle, like useSearch.
// removed switches the list from the site's active documents to the ones its pages no longer exist for.
export function useDocuments(query: SearchQuery | null, removed = false) {
  const status = removed ? 'removed' : 'active'
  return useQuery({
    queryKey: queryKeys.documents(query?.site ?? '', query?.page ?? 0, status),
    queryFn: () => getDocuments(query!.site, query!.page, status),
    enabled: query !== null,
    placeholderData: keepPreviousData,
  })
}
