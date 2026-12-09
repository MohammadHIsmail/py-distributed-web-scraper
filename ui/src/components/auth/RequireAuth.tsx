import { Navigate, Outlet } from 'react-router-dom'
import { ROUTES } from '../../constants/routes'
import { useMe } from '../../hooks/useMe'

export default function RequireAuth() {
  const me = useMe()
  // Wait for the session check before deciding, or a logged-in user would flash to the login page.
  if (me.isLoading) return <p>Loading...</p>
  // No valid session: go to login. 'replace' keeps the Back button from looping back here.
  if (me.isError) return <Navigate to={ROUTES.login} replace />
  return <Outlet />
}
