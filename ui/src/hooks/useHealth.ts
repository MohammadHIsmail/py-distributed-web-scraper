import { useQuery } from '@tanstack/react-query'
import { getHealth } from '../api/endpoints'
import { POLL_INTERVAL_MS } from '../constants/config'
import { queryKeys } from '../constants/queryKeys'

// Polls the health endpoint, so the dashboard status stays live.
export function useHealth() {
  return useQuery({
    queryKey: queryKeys.health,
    queryFn: getHealth,
    refetchInterval: POLL_INTERVAL_MS,
  })
}
