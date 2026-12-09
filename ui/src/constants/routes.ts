// Every path in one place, so a link and its route can never drift apart.
export const ROUTES = {
  login: '/login',
  dashboard: '/',
  search: '/search',
  ask: '/ask',
  graph: '/graph',
  document: (id: string) => '/documents/' + id,
} as const

// The same route written as a pattern, with :id for React Router to fill in.
export const DOCUMENT_ROUTE_PATTERN = '/documents/:id'
