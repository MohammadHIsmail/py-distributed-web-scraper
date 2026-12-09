import { Route, Routes } from 'react-router-dom'
import RequireAuth from './components/auth/RequireAuth'
import { DOCUMENT_ROUTE_PATTERN, ROUTES } from './constants/routes'
import AskPage from './pages/AskPage'
import DashboardPage from './pages/DashboardPage'
import DocumentPage from './pages/DocumentPage'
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
        <Route path={ROUTES.ask} element={<AskPage />} />
        <Route path={DOCUMENT_ROUTE_PATTERN} element={<DocumentPage />} />
      </Route>
    </Routes>
  )
}
