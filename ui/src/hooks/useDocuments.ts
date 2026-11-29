import { keepPreviousData, useQuery } from '@tanstack/react-query'
import { getDocuments } from '../api/endpoints'
import { queryKeys } from '../constants/queryKeys'
import type { SearchQuery } from './useSearch'

// Pass null when the page is not in browse mode; the hook then stays idle, like useSearch.
export function useDocuments(query: SearchQuery | null) {
  return useQuery({
    queryKey: queryKeys.documents(query?.site ?? '', query?.page ?? 0),
    queryFn: () => getDocuments(query!.site, query!.page),
    enabled: query !== null,
    placeholderData: keepPreviousData,
  })
}
