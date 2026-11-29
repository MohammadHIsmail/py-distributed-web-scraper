import { useQuery } from '@tanstack/react-query'
import { searchDocuments } from '../api/endpoints'
import { queryKeys } from '../constants/queryKeys'

// page starts at 0 and is reset to 0 whenever the keywords or the site change.
export type SearchQuery = { q: string; site: string; page: number }

export function useSearch(query: SearchQuery | null) {
  return useQuery({
    queryKey: queryKeys.search(query?.q ?? '', query?.site ?? ''),
    queryFn: () => searchDocuments(query!.q, query!.site),
    // No request until the user has submitted a search.
    enabled: query !== null,
  })
}