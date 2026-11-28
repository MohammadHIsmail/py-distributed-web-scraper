import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

// https://vite.dev/config/
export default defineConfig({
  plugins: [react()],
  // In development /api is forwarded to the API on port 8000 and the /api prefix is removed,
  // which is what nginx does in production.
  server: { proxy: { '/api': { target: 'http://localhost:8000', rewrite: (p) => p.replace(/^[/]api/, '') } } },
})
