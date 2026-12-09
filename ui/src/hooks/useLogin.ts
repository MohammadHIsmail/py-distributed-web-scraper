import { useMutation, useQueryClient } from '@tanstack/react-query'
import { useNavigate } from 'react-router-dom'
import { login } from '../api/endpoints'
import { queryKeys } from '../constants/queryKeys'
import { ROUTES } from '../constants/routes'

export function useLogin() {
  const queryClient = useQueryClient()
  const navigate = useNavigate()
  return useMutation({
    mutationFn: (credentials: { email: string; password: string }) =>
      login(credentials.email, credentials.password),
    // Refresh the 'me' query so the app sees the new session, then open the dashboard.
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: queryKeys.me })
      navigate(ROUTES.dashboard)
    },
  })
}
