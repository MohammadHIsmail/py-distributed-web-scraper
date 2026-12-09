import { API_BASE } from '../constants/config'

// A failed request. It carries the HTTP status, so screens can react to a 401 or a 404.
export class ApiError extends Error {
  readonly status: number

  constructor(status: number, message: string) {
    super(message)
    this.status = status
  }
}

// The only place that calls fetch, so cookies, headers and error handling live in one spot.
export async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  const response = await fetch(API_BASE + path, {
    // Sends the HTTP-only login cookie with every request.
    credentials: 'include',
    headers: { 'Content-Type': 'application/json' },
    ...init,
  })
  // FastAPI reports problems as { detail: ... }: show that message, or the status text when there is none.
  if (!response.ok) {
    const body = await response.json().catch(() => ({}))
    throw new ApiError(response.status, body.detail ?? response.statusText)
  }
  return response.json() as Promise<T>
}
