import type { JsonBodyType } from 'msw'
import { http, HttpResponse } from 'msw'
import type { Me } from '../api/types'
import { server } from './server'

// Must match VITE_API_BASE in vite.config.ts.
export const url = (path: string) => 'http://localhost/api' + path

export const ADMIN: Me = { email: 'admin@example.com', role: 'admin' }
export const VIEWER: Me = { email: 'viewer@example.com', role: 'viewer' }

export function mockGet(path: string, body: JsonBodyType, status = 200) {
  server.use(http.get(url(path), () => HttpResponse.json(body, { status })))
}

export function mockPost(path: string, body: JsonBodyType, status = 200) {
  server.use(http.post(url(path), () => HttpResponse.json(body, { status })))
}

// Shortcuts for the two states nearly every page test starts from.
export const mockLoggedIn = (me: Me) => mockGet('/auth/me', me as unknown as JsonBodyType)
export const mockLoggedOut = () => mockGet('/auth/me', { detail: 'Not authenticated' }, 401)
