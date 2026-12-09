import { setupServer } from 'msw/node'

// One shared mock server; each test adds its own handlers with server.use.
export const server = setupServer()
