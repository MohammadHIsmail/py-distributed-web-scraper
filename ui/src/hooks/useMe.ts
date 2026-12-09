import { useQuery } from '@tanstack/react-query'
import { getMe } from '../api/endpoints'
import { queryKeys } from '../constants/queryKeys'

// Asks who is logged in. A 401 is an answer, not an error worth retrying, so retry is off;
// guarded pages use this to redirect to the login page.
export function useMe() {
  return useQuery({ queryKey: queryKeys.me, queryFn: getMe, retry: false })
}
