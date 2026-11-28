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
    <main>
      <h1>Sign in</h1>
      <form onSubmit={submit}>
        <label>Email <input type='email' value={email} onChange={(e) => setEmail(e.target.value)} required /></label>
        <label>Password <input type='password' value={password} onChange={(e) => setPassword(e.target.value)} required /></label>
        <button type='submit' disabled={login.isPending}>Sign in</button>
      </form>
      {login.isError && <p role='alert'>{login.error.message}</p>}
    </main>
  )
}