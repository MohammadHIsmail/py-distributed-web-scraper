import { Route, Routes } from 'react-router-dom'
import RequireAuth from './components/auth/RequireAuth'
import { ROUTES } from './constants/routes'
import DashboardPage from './pages/DashboardPage'
import LoginPage from './pages/LoginPage'
import SearchPage from './pages/SearchPage'

export default function App() {
  // Login is public; every route inside the RequireAuth wrapper needs a session.
  return (
    <Routes>
      <Route path={ROUTES.login} element={<LoginPage />} />
      <Route element={<RequireAuth />}>
        <Route path={ROUTES.dashboard} element={<DashboardPage />} />
        <Route path={ROUTES.search} element={<SearchPage />} />
      </Route>
    </Routes>
  )
}