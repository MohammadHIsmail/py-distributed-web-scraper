import { NavLink } from 'react-router-dom'
import { ROUTES } from '../../constants/routes'
import { useLogout } from '../../hooks/useLogout'
import { useMe } from '../../hooks/useMe'

export default function AppNav() {
  // Same query RequireAuth already ran, so this reads the cache and sends no extra request.
  const me = useMe().data
  const logout = useLogout()
  return (
    <nav className='app-nav'>
      <span className='brand'>Scraper console</span>
      <div className='nav-links'>
        {/* NavLink adds the 'active' class to the link of the page that is open. */}
        <NavLink to={ROUTES.dashboard}>Dashboard</NavLink>
        <NavLink to={ROUTES.search}>Search</NavLink>
        <NavLink to={ROUTES.ask}>Ask</NavLink>
        <NavLink to={ROUTES.graph}>Graph</NavLink>
      </div>
      <span className='nav-user'>
        {me?.email} ({me?.role})
      </span>
      <button className='secondary small' onClick={() => logout.mutate()}>
        Sign out
      </button>
    </nav>
  )
}
