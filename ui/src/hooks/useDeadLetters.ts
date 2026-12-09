import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { getDeadLetters, retryDeadLetter } from '../api/endpoints'
import { POLL_INTERVAL_MS } from '../constants/config'
import { queryKeys } from '../constants/queryKeys'

export function useDeadLetters() {
  return useQuery({
    queryKey: queryKeys.deadLetters,
    queryFn: getDeadLetters,
    refetchInterval: POLL_INTERVAL_MS,
  })
}

// After a retry, refresh the list: the job leaves the open queue.
export function useRetryDeadLetter() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: retryDeadLetter,
    onSuccess: () => queryClient.invalidateQueries({ queryKey: queryKeys.deadLetters }),
  })
}
