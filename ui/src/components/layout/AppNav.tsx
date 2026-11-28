import { Link } from 'react-router-dom'
import { ROUTES } from '../../constants/routes'
import { useLogout } from '../../hooks/useLogout'
import { useMe } from '../../hooks/useMe'

export default function AppNav() {
  // Same query RequireAuth already ran, so this reads the cache and sends no extra request.
  const me = useMe().data
  const logout = useLogout()
  return (
    <nav>
      <Link to={ROUTES.dashboard}>Dashboard</Link> | <Link to={ROUTES.search}>Search</Link> | {me?.email} ({me?.role}){' '}
      <button onClick={() => logout.mutate()}>Sign out</button>
    </nav>
  )
}