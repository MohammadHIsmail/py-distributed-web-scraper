import { useMutation, useQueryClient } from '@tanstack/react-query'
import { useNavigate } from 'react-router-dom'
import { logout } from '../api/endpoints'
import { ROUTES } from '../constants/routes'

export function useLogout() {
  const queryClient = useQueryClient()
  const navigate = useNavigate()
  return useMutation({
    mutationFn: logout,
    // Drop every cached result, so the next person cannot see the previous person's data.
    onSuccess: () => {
      queryClient.clear()
      navigate(ROUTES.login)
    },
  })
}
