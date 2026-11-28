import { screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
// import { http, HttpResponse } from 'msw'
import { describe, expect, it } from 'vitest'
// import { mockGet, mockLoggedOut, mockPost, url, VIEWER } from '../test/mockApi'
import { mockLoggedOut, mockPost } from '../test/mockApi'
import { renderApp } from '../test/renderApp'
// import { server } from '../test/server'

// Shared by both tests; findByLabelText waits for the page to finish rendering.
async function signIn(password: string) {
  const user = userEvent.setup()
  await user.type(await screen.findByLabelText(/email/i), 'viewer@example.com')
  await user.type(screen.getByLabelText(/password/i), password)
  await user.click(screen.getByRole('button', { name: /sign in/i }))
}

describe('LoginPage', () => {
  it('shows the server message when the login fails', async () => {
    mockLoggedOut()
    mockPost('/auth/login', { detail: 'Invalid email or password' }, 401)
    renderApp('/login')
    await signIn('wrong')
    expect(await screen.findByRole('alert')).toHaveTextContent('Invalid email or password')
  })
///implemented after the dashboard is introduced
//   it('opens the dashboard after a successful login', async () => {
//     let signedIn = false  // the mock session starts logged out and flips when the login call arrives
//     server.use(
//       http.get(url('/auth/me'), () =>
//         signedIn ? HttpResponse.json(VIEWER) : HttpResponse.json({ detail: 'Not authenticated' }, { status: 401 }),
//       ),
//       http.post(url('/auth/login'), () => {
//         signedIn = true
//         return HttpResponse.json(VIEWER)
//       }),
//     )
//     mockGet('/health', { status: 'ok', db: true, redis: true, queue_depth: 0, active_workers: 1 })
//     mockGet('/crawls', [])
//     renderApp('/login')
//     await signIn('right')
//     expect(await screen.findByRole('heading', { name: 'Dashboard' })).toBeInTheDocument()
//   })
})