import { Route, Routes } from 'react-router-dom'
import { ROUTES } from './constants/routes'
import LoginPage from './pages/LoginPage'

export default function App() {
  // Login is public; every route inside the RequireAuth wrapper needs a session.
  return (
    <Routes>
      <Route path={ROUTES.login} element={<LoginPage />} />
    </Routes>
  )
}