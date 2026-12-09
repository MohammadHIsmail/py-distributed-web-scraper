import type { SubmitEvent } from 'react'
import { useState } from 'react'
import { useLogin } from '../hooks/useLogin'

export default function LoginPage() {
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const login = useLogin()
  function submit(event: SubmitEvent<HTMLFormElement>) {
    // Stop the full page reload; the hook sends the credentials with fetch.
    event.preventDefault()
    login.mutate({ email, password })
  }
  return (
    <main className='auth'>
      <h1>Sign in</h1>
      <p className='hint'>Scraper console</p>
      <form onSubmit={submit} className='auth-card'>
        <label>
          Email
          <input
            name='email'
            id='login-email'
            type='email'
            autoComplete='username'
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            required
          />
        </label>
        <label>
          Password
          <input
            type='password'
            name='password'
            id='login-password'
            autoComplete='current-password'
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            required
          />
        </label>
        <button type='submit' disabled={login.isPending}>
          Sign in
        </button>
      </form>
      {login.isError && <p role='alert'>{login.error.message}</p>}
    </main>
  )
}
