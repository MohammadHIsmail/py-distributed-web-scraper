import { useQuery } from '@tanstack/react-query'
import { getSites } from '../api/endpoints'
import { queryKeys } from '../constants/queryKeys'

// Sites rarely change, so they are loaded once and not polled.
export function useSites() {
  return useQuery({ queryKey: queryKeys.sites, queryFn: getSites })
}
